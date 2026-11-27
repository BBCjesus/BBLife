import calendar
import json
import re
from uuid import uuid4
from datetime import date, datetime, time, timedelta
from urllib.parse import urlencode
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.utils.http import url_has_allowed_host_and_scheme
from django.db.models import Case, Count, F, IntegerField, Max, Q, Value, When
from django.db import IntegrityError, transaction
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from .forms import TaskForm, ProjectForm, HabitForm, HabitCreateForm, DailyReviewForm, WeeklyReviewForm, WeeklyFocusTaskForm, DomainForm, TimeBlockForm, CalendarEventForm, MealEntryForm, CustomExerciseTypeForm, ExerciseCategoryForm, ExerciseLogForm, FinanceBalanceForm, FinanceDebtForm, FinanceIncomeForm, FinanceExpenseForm, FinanceNetWorthForm
from .models import FatLossPlan, Task, Project, Habit, HabitLog, DailyReview, WeeklyReview, WeeklyFocusTask, Domain, TimeBlock, WeeklyFreeDay, UserSetting, BlackboardNote, CalendarEvent, MealEntry, CustomExerciseType, ExerciseCategory, ExerciseLog, FinanceBalanceSnapshot, FinanceDebt, FinanceIncome, FinanceMonthlyExpense, FinanceNetWorth, SmokingRoomState
from .rich_text import review_rich_html, rich_text_to_plain, sanitize_rich_text
from .review_calendar import review_calendar
from .ui import DASHBOARD_ITEMS, NAV_ITEMS, normalize_order, normalize_selection, visible_ids

REMINDER_DAY_CHOICES = tuple((days, "到期当天" if days == 0 else f"提前 {days} 天") for days in range(31))
DASHBOARD_WIDTH_DEFAULTS = {"blackboard": "full"}

def normalize_dashboard_widths(value):
    try:
        saved = json.loads(value) if value else {}
    except (TypeError, ValueError):
        saved = {}
    valid = {item[0] for item in DASHBOARD_ITEMS}
    result = {key: width for key, width in saved.items() if key in valid and width in {"half", "full"}} if isinstance(saved, dict) else {}
    return {**DASHBOARD_WIDTH_DEFAULTS, **result}

def _safe_blackboard_content(content):
    content = content.strip()
    if not re.search(r"<(?:p|div|br|strong|b|em|i|u|s|ul|ol|li|h[1-6]|blockquote|pre|code|hr|a|table|thead|tbody|tr|th|td)(?:\s|>)", content, re.I):
        return content
    return sanitize_rich_text(content)

def login_view(request):
    if request.user.is_authenticated: return redirect("today")
    error = ""
    if request.method == "POST":
        user = authenticate(request, username=request.POST.get("username", ""), password=request.POST.get("password", ""))
        if user is not None:
            login(request, user)
            next_url = request.POST.get("next") or request.GET.get("next")
            if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
                return redirect(next_url)
            return redirect("today")
        error = "用户名或密码不正确。"
    return render(request, "registration/login.html", {"error": error})

@login_required
def logout_view(request):
    if request.method != "POST": return HttpResponseForbidden("请通过表单提交退出请求。")
    logout(request)
    return redirect("login")

def _week_start(day): return day - timedelta(days=day.weekday())
def _day_label(day): return ["周一", "周二", "周三", "周四", "周五", "周六", "周日"][day.weekday()]

def _ordered_time_blocks(user):
    period_order = Case(
        When(period=TimeBlock.Period.MORNING, then=Value(0)),
        When(period=TimeBlock.Period.NOON, then=Value(1)),
        When(period=TimeBlock.Period.EVENING, then=Value(2)),
        default=Value(3),
        output_field=IntegerField(),
    )
    return TimeBlock.objects.filter(user=user).order_by(period_order, "start", "id")

def _roll_overdue_tasks(user, today):
    overdue = Task.objects.filter(
        user=user,
        start_time__date__lt=today,
        status=Task.Status.DOING,
    ).exclude(start_time__isnull=True)
    for task in overdue.only("id", "start_time", "end_time"):
        local_start = timezone.localtime(task.start_time)
        day_shift = today - local_start.date()
        task.start_time = timezone.make_aware(datetime.combine(today, local_start.time().replace(tzinfo=None)), timezone.get_current_timezone())
        update_fields = ["start_time"]
        if task.end_time:
            local_end = timezone.localtime(task.end_time)
            shifted_end_day = local_end.date() + day_shift
            task.end_time = timezone.make_aware(datetime.combine(shifted_end_day, local_end.time().replace(tzinfo=None)), timezone.get_current_timezone())
            update_fields.append("end_time")
        task.save(update_fields=update_fields)

def _carry_weekly_focus_tasks(user, week_start):
    pending_leaves = WeeklyFocusTask.objects.filter(
        user=user,
        status=WeeklyFocusTask.Status.DOING,
        weekly_review__week_start__lt=week_start,
        carried_copies__isnull=True,
    ).select_related("weekly_review")
    target_review = WeeklyReview.objects.filter(user=user, week_start=week_start).first()
    for task in pending_leaves:
        if target_review is None:
            target_review, _ = WeeklyReview.objects.get_or_create(user=user, week_start=week_start)
        WeeklyFocusTask.objects.get_or_create(
            user=user,
            weekly_review=target_review,
            carried_from=task,
            defaults={"name": task.name, "project": task.project, "start_time": task.start_time, "end_time": task.end_time, "arrangement": task.arrangement, "priority": task.priority},
        )

def _delete_weekly_focus_chain(task):
    root = task
    while root.carried_from_id:
        root = root.carried_from
    root.delete()

@login_required
def today(request):
    current = timezone.localdate()
    _roll_overdue_tasks(request.user, current)
    start = _week_start(current)
    _carry_weekly_focus_tasks(request.user, start)
    tasks = Task.objects.filter(user=request.user, start_time__date=current).exclude(status__in=[Task.Status.CANCELLED, Task.Status.PAUSED]).select_related("project", "weekly_plan__project")
    habits = list(Habit.objects.filter(user=request.user, active=True))
    week_days = [start + timedelta(days=offset) for offset in range(7)]
    weekly_habit_logs = {
        (log.habit_id, log.date): log
        for log in HabitLog.objects.filter(user=request.user, date__range=(start, start + timedelta(days=6)))
    }
    habit_logs = {habit.id: weekly_habit_logs.get((habit.id, current)) for habit in habits}
    habit_rows = [{
        "habit": habit,
        "today_log": habit_logs[habit.id],
        "days": [{
            "date": day,
            "label": _day_label(day),
            "log": weekly_habit_logs.get((habit.id, day)),
            "is_future": day > current,
        } for day in week_days],
    } for habit in habits]
    review = DailyReview.objects.filter(user=request.user, date=current).first()
    free_day = WeeklyFreeDay.objects.filter(user=request.user, date=current).first()
    is_free_day = free_day is not None
    blocks = [] if is_free_day else _ordered_time_blocks(request.user)
    try:
        setting = request.user.life_setting
    except UserSetting.DoesNotExist:
        setting = None
    dashboard_order = normalize_order(setting.dashboard_order if setting else "", DASHBOARD_ITEMS)
    dashboard_visible = visible_ids(setting.dashboard_visible if setting else "all", DASHBOARD_ITEMS)
    if setting and "fat_loss" not in setting.dashboard_order.split(",") and "fat_loss" not in dashboard_visible:
        dashboard_visible.append("fat_loss")
    fat_loss_plan = FatLossPlan.objects.filter(user=request.user).first()
    fat_loss_summary = None
    if fat_loss_plan:
        plan_end = fat_loss_plan.start_date + timedelta(days=99)
        fat_loss_summary = {"plan": fat_loss_plan, "end": plan_end,
            "day": max(0, min(100, (current - fat_loss_plan.start_date).days + 1)),
            "remaining": max(0, (plan_end - current).days),
            "progress": max(0, min(100, (current - fat_loss_plan.start_date).days + 1))}
    dashboard_widths = normalize_dashboard_widths(setting.dashboard_widths if setting else "")
    ongoing_projects = Project.objects.filter(user=request.user, status=Project.Status.DOING).annotate(
        priority_rank=Case(
            When(priority=Project.Priority.TOP, then=Value(0)),
            When(priority=Project.Priority.HIGH, then=Value(1)),
            When(priority=Project.Priority.NORMAL, then=Value(2)),
            When(priority=Project.Priority.LOW, then=Value(3)),
            default=Value(4),
            output_field=IntegerField(),
        ),
        task_count=Count("tasks", distinct=True),
        done_task_count=Count("tasks", filter=Q(tasks__status=Task.Status.DONE), distinct=True),
        weekly_plan_count=Count("weekly_plans", distinct=True),
    ).order_by("priority_rank", "-created_at")[:4]
    active_tasks = Task.objects.filter(user=request.user, status=Task.Status.DOING)
    upcoming_tasks = list(active_tasks.filter(start_time__date__gt=current).order_by("start_time", "-priority", "created_at")[:5])
    upcoming_tasks.extend(active_tasks.filter(start_time__isnull=True).order_by("-created_at", "-pk")[:5])
    end = start + timedelta(days=6)
    week_review = WeeklyReview.objects.filter(user=request.user, week_start=start).first()
    week_tasks = list(week_review.focus_tasks.filter(status__in=[WeeklyFocusTask.Status.DOING, WeeklyFocusTask.Status.DONE]).select_related("project").prefetch_related("tasks").annotate(
        priority_rank=Case(
            When(priority=WeeklyFocusTask.Priority.TOP, then=Value(0)),
            When(priority=WeeklyFocusTask.Priority.HIGH, then=Value(1)),
            When(priority=WeeklyFocusTask.Priority.NORMAL, then=Value(2)),
            When(priority=WeeklyFocusTask.Priority.LOW, then=Value(3)),
            default=Value(4),
            output_field=IntegerField(),
        )
    ).order_by("priority_rank", "start_time", "created_at")) if week_review else []
    week_done_count = sum(task.status == WeeklyFocusTask.Status.DONE for task in week_tasks)
    blackboard = BlackboardNote.objects.filter(user=request.user).first()
    user_setting, _ = UserSetting.objects.get_or_create(user=request.user)
    reminder_days = user_setting.reminder_days if user_setting.reminder_days in dict(REMINDER_DAY_CHOICES) else 7
    _ensure_calendar_occurrences(request.user, current, current + timedelta(days=reminder_days))
    reminder_events = CalendarEvent.objects.filter(user=request.user, status=CalendarEvent.Status.DOING, event_date__lte=current + timedelta(days=reminder_days)).order_by("event_date", "start_time", "created_at")
    reminder_count = reminder_events.count()
    upcoming_reminders = []
    for event in reminder_events[:8]:
        days_until = (event.event_date - current).days
        due_label = f"逾期 {abs(days_until)} 天" if days_until < 0 else "今天到期" if days_until == 0 else "明天到期" if days_until == 1 else f"{days_until} 天后到期"
        upcoming_reminders.append({"event": event, "due_label": due_label})
    return render(request, "core/today.html", {"fat_loss_summary": fat_loss_summary, "today": current, "tasks": tasks, "habits": habits, "habit_logs": habit_logs, "habit_rows": habit_rows, "habit_done_count": sum(log.completed for log in habit_logs.values() if log), "review": review, "blocks": blocks, "is_free_day": is_free_day, "free_day_note": free_day.note if free_day else "", "blackboard": blackboard, "blackboard_editor_content": _safe_blackboard_content(blackboard.content) if blackboard else "", "upcoming_reminders": upcoming_reminders, "reminder_count": reminder_count, "reminder_days": reminder_days, "done_count": tasks.filter(status=Task.Status.DONE).count(), "task_count": tasks.count(), "top_tasks": tasks.filter(priority=Task.Priority.TOP), "week_start": start, "week_end": end, "week_review": week_review, "week_tasks": week_tasks[:5], "week_done_count": week_done_count, "week_task_count": len(week_tasks), "dashboard_order": dashboard_order, "dashboard_visible": dashboard_visible, "dashboard_widths_json": json.dumps(dashboard_widths), "ongoing_projects": ongoing_projects, "upcoming_tasks": upcoming_tasks})

@login_required
def blackboard_note_save(request):
    if request.method != "POST":
        return HttpResponseForbidden("请通过表单提交黑板内容。")
    action = request.POST.get("action", "save")
    ajax = request.headers.get("x-requested-with") == "XMLHttpRequest"
    if action == "delete":
        BlackboardNote.objects.filter(user=request.user).delete()
        messages.success(request, "黑板内容已删除，不保留历史记录。")
    else:
        content = _safe_blackboard_content(request.POST.get("content", ""))
        note = BlackboardNote.objects.filter(user=request.user).first()
        if content:
            if note is None:
                note = BlackboardNote(user=request.user)
            note.content = content
            note.save()
            if not ajax:
                messages.success(request, "黑板内容已保存。")
        elif note:
            note.delete()
            if not ajax:
                messages.success(request, "黑板内容已清空，不保留历史记录。")
        if ajax:
            return JsonResponse({"ok": True, "has_content": bool(content)})
    return redirect(f"{reverse('today')}#blackboard")

@login_required
def week_plan(request):
    try: offset = int(request.GET.get("offset", 0))
    except ValueError: offset = 0
    start = _week_start(timezone.localdate()) + timedelta(weeks=offset)
    end = start + timedelta(days=6)
    if offset == 0:
        _roll_overdue_tasks(request.user, timezone.localdate())
    review, _ = WeeklyReview.objects.get_or_create(user=request.user, week_start=start)
    if offset == 0:
        _carry_weekly_focus_tasks(request.user, start)
    legacy_focus_data = request.POST.copy() if request.POST.get("action") == "focus_task_add" else None
    if legacy_focus_data is not None:
        legacy_focus_data.setdefault("priority", WeeklyFocusTask.Priority.NORMAL)
    focus_task_form = WeeklyFocusTaskForm(legacy_focus_data, week_start=start, user=request.user)
    if request.method == "POST" and request.POST.get("action") == "focus_task_add" and focus_task_form.is_valid():
        item = focus_task_form.save(commit=False); item.user = request.user; item.weekly_review = review; item.save()
        messages.success(request, "本周重点任务已添加。")
        return redirect(f"{reverse_week_url(offset)}#weekly-focus")
    if request.method == "POST" and request.POST.get("action") in {"focus_task_toggle", "focus_task_delete"}:
        item = get_object_or_404(WeeklyFocusTask, pk=request.POST.get("focus_task_id"), user=request.user, weekly_review=review)
        if request.POST.get("action") == "focus_task_toggle":
            item.status = WeeklyFocusTask.Status.DOING if item.status == WeeklyFocusTask.Status.DONE else WeeklyFocusTask.Status.DONE
            item.completed_at = timezone.now() if item.status == WeeklyFocusTask.Status.DONE else None
            item.save(update_fields=["status", "completed_at"])
            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                focus_tasks = review.focus_tasks.filter(user=request.user)
                active_focus_tasks = focus_tasks.exclude(status__in=[WeeklyFocusTask.Status.CANCELLED, WeeklyFocusTask.Status.PAUSED])
                return JsonResponse({"ok": True, "completed": item.status == WeeklyFocusTask.Status.DONE, "done_count": active_focus_tasks.filter(status=WeeklyFocusTask.Status.DONE).count(), "task_count": active_focus_tasks.count()})
            messages.success(request, "重点任务状态已更新。")
        else:
            _delete_weekly_focus_chain(item); messages.success(request, "重点任务已删除。")
        return redirect(f"{reverse_week_url(offset)}#weekly-focus")
    days = []
    for i in range(7):
        day = start + timedelta(days=i)
        day_tasks = Task.objects.filter(user=request.user, start_time__date=day).exclude(status__in=[Task.Status.CANCELLED, Task.Status.PAUSED]).select_related("project", "weekly_plan__project")
        days.append({"date": day, "label": _day_label(day), "tasks": day_tasks, "done": day_tasks.filter(status=Task.Status.DONE).count(), "count": day_tasks.count()})
    focus_tasks = review.focus_tasks.filter(user=request.user, status__in=[WeeklyFocusTask.Status.DOING, WeeklyFocusTask.Status.DONE]).select_related("project").prefetch_related("tasks").annotate(
        priority_rank=Case(
            When(priority=WeeklyFocusTask.Priority.TOP, then=Value(0)),
            When(priority=WeeklyFocusTask.Priority.HIGH, then=Value(1)),
            When(priority=WeeklyFocusTask.Priority.NORMAL, then=Value(2)),
            When(priority=WeeklyFocusTask.Priority.LOW, then=Value(3)),
            default=Value(4),
            output_field=IntegerField(),
        )
    ).order_by("priority_rank", "start_time", "created_at")
    focus_task_count = focus_tasks.count(); focus_done_count = focus_tasks.filter(status=WeeklyFocusTask.Status.DONE).count()
    today = timezone.localdate()
    current_week = _week_start(today)
    plan_status = request.GET.get("plan_status", "all")
    plan_status_values = {value for value, _label in WeeklyFocusTask.Status.choices}
    if plan_status not in {"all", *plan_status_values}: plan_status = "all"
    plan_priority = request.GET.get("plan_priority", "all")
    plan_priority_values = {value for value, _label in WeeklyFocusTask.Priority.choices}
    if plan_priority not in {"all", *plan_priority_values}: plan_priority = "all"
    plan_period = request.GET.get("plan_period", "all")
    if plan_period not in {"all", "past", "current", "future"}: plan_period = "all"
    plan_project = None
    if request.GET.get("plan_project"):
        plan_project = get_object_or_404(Project, pk=request.GET["plan_project"] if request.GET["plan_project"].isdecimal() else 0, user=request.user)
    query_focus_tasks = WeeklyFocusTask.objects.filter(user=request.user, weekly_review__user=request.user).select_related("project", "weekly_review")
    if plan_project:
        query_focus_tasks = query_focus_tasks.filter(project=plan_project)
    if plan_status != "all": query_focus_tasks = query_focus_tasks.filter(status=plan_status)
    if plan_priority != "all": query_focus_tasks = query_focus_tasks.filter(priority=plan_priority)
    if plan_period == "past": query_focus_tasks = query_focus_tasks.filter(weekly_review__week_start__lt=current_week)
    elif plan_period == "current": query_focus_tasks = query_focus_tasks.filter(weekly_review__week_start=current_week)
    elif plan_period == "future": query_focus_tasks = query_focus_tasks.filter(weekly_review__week_start__gt=current_week)
    query_focus_count = query_focus_tasks.count()
    query_focus_tasks = query_focus_tasks.order_by("-weekly_review__week_start", "-created_at")[:200]

    task_status_filter = request.GET.get("task_status", "all")
    task_status_values = {value for value, _label in Task.Status.choices}
    if task_status_filter not in {"all", *task_status_values}: task_status_filter = "all"
    task_priority_filter = request.GET.get("task_priority", "all")
    task_priority_values = {value for value, _label in Task.Priority.choices}
    if task_priority_filter not in {"all", *task_priority_values}: task_priority_filter = "all"
    task_period_filter = request.GET.get("task_period", "all")
    if task_period_filter not in {"all", "past", "current", "future", "undated"}: task_period_filter = "all"
    query_tasks = Task.objects.filter(user=request.user).select_related("project", "weekly_plan")
    if task_status_filter != "all": query_tasks = query_tasks.filter(status=task_status_filter)
    if task_priority_filter != "all": query_tasks = query_tasks.filter(priority=task_priority_filter)
    if task_period_filter == "past": query_tasks = query_tasks.filter(start_time__date__lt=today)
    elif task_period_filter == "current": query_tasks = query_tasks.filter(start_time__date=today)
    elif task_period_filter == "future": query_tasks = query_tasks.filter(start_time__date__gt=today)
    elif task_period_filter == "undated": query_tasks = query_tasks.filter(start_time__isnull=True)
    query_task_count = query_tasks.count()
    query_tasks = query_tasks.order_by("-start_time", "-created_at")[:200]
    return render(request, "core/week.html", {
        "days": days, "start": start, "end": end, "offset": offset, "review": review,
        "review_completed": any(getattr(review, field).strip() for field in (
            "wins", "delayed_tasks", "overtime_tasks", "project_progress", "habit_summary", "next_week", "reflection",
        )),
        "focus_task_form": focus_task_form, "focus_tasks": focus_tasks,
        "focus_task_count": focus_task_count, "focus_done_count": focus_done_count,
        "done_count": Task.objects.filter(user=request.user, start_time__date__range=(start, end), status=Task.Status.DONE).count(),
        "task_count": Task.objects.filter(user=request.user, start_time__date__range=(start, end)).exclude(status__in=(Task.Status.CANCELLED, Task.Status.PAUSED)).count(),
        "plan_project": plan_project,
        "query_focus_tasks": query_focus_tasks, "query_focus_count": query_focus_count, "plan_status_filter": plan_status, "plan_priority_filter": plan_priority, "plan_period_filter": plan_period,
        "plan_status_choices": WeeklyFocusTask.Status.choices,
        "plan_priority_choices": WeeklyFocusTask.Priority.choices,
        "query_tasks": query_tasks, "query_task_count": query_task_count, "task_status_filter": task_status_filter, "task_priority_filter": task_priority_filter, "task_period_filter": task_period_filter,
        "task_status_choices": Task.Status.choices,
        "task_priority_choices": Task.Priority.choices,
    })

def reverse_week_url(offset):
    from django.urls import reverse
    return reverse("week") + f"?offset={offset}"

def _week_offset(week_start):
    return (week_start - _week_start(timezone.localdate())).days // 7

@login_required
def weekly_focus_create(request):
    try: offset = int(request.GET.get("offset", 0))
    except ValueError: offset = 0
    start = _week_start(timezone.localdate()) + timedelta(weeks=offset)
    form = WeeklyFocusTaskForm(request.POST or None, week_start=start, user=request.user, infer_week_from_start=True)
    if request.method == "POST" and form.is_valid():
        start = form.week_start
        review, _ = WeeklyReview.objects.get_or_create(user=request.user, week_start=start)
        item = form.save(commit=False)
        item.user = request.user
        item.weekly_review = review
        item.save()
        messages.success(request, "周计划已创建。")
        return redirect(f"{reverse_week_url(_week_offset(start))}#weekly-focus")
    return render(request, "core/form_page.html", {"form": form, "title": "新建周计划", "back_url": "week", "back_href": reverse_week_url(offset), "submit_label": "创建周计划"})

@login_required
def weekly_focus_edit(request, pk):
    item = get_object_or_404(WeeklyFocusTask, pk=pk, user=request.user, weekly_review__user=request.user)
    start = item.weekly_review.week_start
    offset = _week_offset(start)
    form = WeeklyFocusTaskForm(request.POST or None, instance=item, week_start=start, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "周计划已更新。")
        return redirect(f"{reverse_week_url(offset)}#weekly-focus")
    return render(request, "core/form_page.html", {"form": form, "title": "编辑周计划", "back_url": "week", "back_href": reverse_week_url(offset), "submit_label": "保存周计划"})

@login_required
def weekly_focus_delete(request, pk):
    item = get_object_or_404(WeeklyFocusTask, pk=pk, user=request.user, weekly_review__user=request.user)
    offset = _week_offset(item.weekly_review.week_start)
    if request.method == "POST":
        _delete_weekly_focus_chain(item)
        messages.success(request, "周计划已删除。")
    return redirect(f"{reverse_week_url(offset)}#weekly-focus")

@login_required
def weekly_focus_toggle(request, pk):
    if request.method != "POST":
        return HttpResponseForbidden("请通过表单提交状态更新。")
    item = get_object_or_404(WeeklyFocusTask, pk=pk, user=request.user, weekly_review__user=request.user)
    item.status = WeeklyFocusTask.Status.DOING if item.status == WeeklyFocusTask.Status.DONE else WeeklyFocusTask.Status.DONE
    item.completed_at = timezone.now() if item.status == WeeklyFocusTask.Status.DONE else None
    item.save(update_fields=["status", "completed_at"])
    focus_tasks = item.weekly_review.focus_tasks.filter(user=request.user)
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        active_focus_tasks = focus_tasks.exclude(status__in=[WeeklyFocusTask.Status.CANCELLED, WeeklyFocusTask.Status.PAUSED])
        return JsonResponse({"ok": True, "completed": item.status == WeeklyFocusTask.Status.DONE, "done_count": active_focus_tasks.filter(status=WeeklyFocusTask.Status.DONE).count(), "task_count": active_focus_tasks.count()})
    return redirect("today")

@login_required
def time_planning(request):
    today = timezone.localdate()
    month = _parse_calendar_month(request.POST.get("month") if request.method == "POST" else request.GET.get("month"), today)
    try:
        selected_week = _week_start(date.fromisoformat(request.POST.get("free_week") if request.method == "POST" and request.POST.get("action") == "free_day" else request.GET.get("free_week", today.isoformat())))
    except (TypeError, ValueError):
        selected_week = _week_start(today)
    if request.method == "POST" and request.POST.get("action") == "free_day":
        chosen = request.POST.get("free_day", "")
        note = request.POST.get("free_day_note", "").strip()
        if len(note) > 200:
            return HttpResponseForbidden("自由日备注不能超过 200 字。")
        week_dates = [(selected_week + timedelta(days=day)).isoformat() for day in range(7)]
        if chosen not in ["", *week_dates]:
            return HttpResponseForbidden("请选择本周内的一天。")
        if chosen:
            WeeklyFreeDay.objects.update_or_create(user=request.user, week_start=selected_week, defaults={"date": date.fromisoformat(chosen), "note": note})
        else:
            WeeklyFreeDay.objects.filter(user=request.user, week_start=selected_week).delete()
        return redirect(f"{reverse('time_planning')}?free_week={selected_week.isoformat()}#free-day")
    if request.method == "POST" and "reminder_days" in request.POST:
        try:
            reminder_days = int(request.POST.get("reminder_days", "7"))
        except (TypeError, ValueError):
            reminder_days = -1
        if reminder_days not in dict(REMINDER_DAY_CHOICES):
            return HttpResponseForbidden("无效的提醒天数。")
        setting, _ = UserSetting.objects.get_or_create(user=request.user)
        setting.reminder_days = reminder_days
        setting.save(update_fields=["reminder_days"])
        return redirect(_calendar_month_url(month))
    form = TimeBlockForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        block = form.save(commit=False)
        block.user = request.user
        block.save()
        messages.success(request, "每日固定时间安排已添加。")
        return redirect("time_planning")
    setting, _ = UserSetting.objects.get_or_create(user=request.user)
    reminder_days = setting.reminder_days if setting.reminder_days in dict(REMINDER_DAY_CHOICES) else 7
    free_day = WeeklyFreeDay.objects.filter(user=request.user, week_start=selected_week).first()
    event_status = request.GET.get("event_status", "all")
    event_status_values = {value for value, _label in CalendarEvent.Status.choices}
    if event_status not in {"all", *event_status_values}: event_status = "all"
    event_priority = request.GET.get("event_priority", "all")
    event_priority_values = {value for value, _label in Task.Priority.choices}
    if event_priority not in {"all", *event_priority_values}: event_priority = "all"
    event_period = request.GET.get("event_period", "all")
    if event_period not in {"all", "past", "current", "future"}: event_period = "all"
    query_events = CalendarEvent.objects.filter(user=request.user)
    if event_status != "all": query_events = query_events.filter(status=event_status)
    if event_priority != "all": query_events = query_events.filter(priority=event_priority)
    if event_period == "past": query_events = query_events.filter(event_date__lt=today)
    elif event_period == "current": query_events = query_events.filter(event_date=today)
    elif event_period == "future": query_events = query_events.filter(event_date__gt=today)
    query_events = query_events.order_by("event_date", "start_time", "created_at")[:200]
    month_end = (month.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    grid = calendar.Calendar(firstweekday=0).monthdatescalendar(month.year, month.month)
    grid_start, grid_end = grid[0][0], grid[-1][-1]
    _ensure_calendar_occurrences(request.user, grid_start, grid_end)
    events_by_date = {}
    for event in CalendarEvent.objects.filter(user=request.user, event_date__range=(grid_start, grid_end)).order_by("event_date", "start_time", "created_at"):
        events_by_date.setdefault(event.event_date, []).append(event)
    calendar_weeks = [[{"date": day, "in_month": day.month == month.month, "is_today": day == today, "events": events_by_date.get(day, [])} for day in week] for week in grid]
    previous_month = (month - timedelta(days=1)).replace(day=1)
    next_month = (month_end + timedelta(days=1)).replace(day=1)
    return render(request, "core/time_planning.html", {
        "form": form,
        "items": _ordered_time_blocks(request.user),
        "free_week_start": selected_week,
        "free_week_end": selected_week + timedelta(days=6),
        "previous_free_week": selected_week - timedelta(days=7),
        "next_free_week": selected_week + timedelta(days=7),
        "free_week_days": [{"date": selected_week + timedelta(days=day), "label": _day_label(selected_week + timedelta(days=day))} for day in range(7)],
        "selected_free_day": free_day.date if free_day else None,
        "selected_free_day_note": free_day.note if free_day else "",
        "month": month,
        "month_title": f"{month.year}年{month.month}月",
        "calendar_weeks": calendar_weeks,
        "weekdays": ["周一", "周二", "周三", "周四", "周五", "周六", "周日"],
        "previous_month": previous_month,
        "next_month": next_month,
        "today": today,
        "reminder_days": reminder_days,
        "reminder_day_choices": REMINDER_DAY_CHOICES,
        "query_events": query_events,
        "event_status_filter": event_status,
        "event_status_choices": CalendarEvent.Status.choices,
        "event_priority_filter": event_priority,
        "event_priority_choices": Task.Priority.choices,
        "event_period_filter": event_period,
    })

def _parse_calendar_month(value, fallback):
    try:
        return datetime.strptime(value, "%Y-%m").date().replace(day=1)
    except (TypeError, ValueError):
        return fallback.replace(day=1)

def _calendar_month_url(month):
    return f"{reverse('time_planning')}?month={month:%Y-%m}#calendar"

def _prepare_calendar_recurrence(event, previous_recurrence=None, previous_date=None):
    if event.recurrence == CalendarEvent.Recurrence.NONE:
        event.series_id = None
        event.recurrence_day = None
    else:
        if not event.series_id or (previous_recurrence and previous_recurrence != event.recurrence):
            event.series_id = uuid4()
        if event.recurrence == CalendarEvent.Recurrence.MONTHLY:
            if previous_date != event.event_date or not event.recurrence_day:
                event.recurrence_day = event.event_date.day
        else:
            event.recurrence_day = None

def _schedule_next_calendar_event(event):
    if event.recurrence == CalendarEvent.Recurrence.NONE or event.status != CalendarEvent.Status.DONE:
        return
    if not event.series_id:
        event.series_id = uuid4()
        event.save(update_fields=["series_id"])
    cutoff = max(event.event_date, timezone.localdate())
    next_date = event.event_date
    if event.recurrence == CalendarEvent.Recurrence.WEEKLY:
        while next_date <= cutoff:
            next_date += timedelta(days=7)
    else:
        anchor_day = event.recurrence_day or event.event_date.day
        while next_date <= cutoff:
            month_number = next_date.year * 12 + next_date.month
            year, month = divmod(month_number, 12)
            month += 1
            next_date = date(year, month, min(anchor_day, calendar.monthrange(year, month)[1]))
    CalendarEvent.objects.get_or_create(user=event.user, series_id=event.series_id, event_date=next_date, defaults={
        "title": event.title, "start_time": event.start_time, "priority": event.priority,
        "notes": event.notes, "recurrence": event.recurrence, "recurrence_day": event.recurrence_day,
    })

def _ensure_calendar_occurrences(user, start, end):
    series = {}
    for event in CalendarEvent.objects.filter(user=user, series_id__isnull=False).exclude(recurrence=CalendarEvent.Recurrence.NONE).order_by("series_id", "event_date", "pk"):
        series.setdefault(event.series_id, event)
    for seed in series.values():
        if seed.recurrence == CalendarEvent.Recurrence.WEEKLY:
            cursor = seed.event_date + timedelta(days=max(0, (start - seed.event_date).days // 7) * 7)
            if cursor < start:
                cursor += timedelta(days=7)
            advance = lambda day: day + timedelta(days=7)
        else:
            anchor = seed.recurrence_day or seed.event_date.day
            month_index = max(seed.event_date.year * 12 + seed.event_date.month - 1, start.year * 12 + start.month - 1)
            def month_date(index):
                year, month_zero = divmod(index, 12)
                return date(year, month_zero + 1, min(anchor, calendar.monthrange(year, month_zero + 1)[1]))
            cursor = month_date(month_index)
            if cursor < start or cursor < seed.event_date:
                month_index += 1
                cursor = month_date(month_index)
            advance = lambda day: month_date(day.year * 12 + day.month)
        while cursor <= end:
            CalendarEvent.objects.get_or_create(user=user, series_id=seed.series_id, event_date=cursor, defaults={
                "title": seed.title, "start_time": seed.start_time, "priority": seed.priority,
                "notes": seed.notes, "recurrence": seed.recurrence, "recurrence_day": seed.recurrence_day,
            })
            cursor = advance(cursor)

@login_required
def calendar_event_create(request):
    today = timezone.localdate()
    initial_date = today
    if request.method != "POST" and request.GET.get("date"):
        try: initial_date = date.fromisoformat(request.GET["date"])
        except ValueError: pass
    month = _parse_calendar_month(request.GET.get("month"), initial_date)
    form = CalendarEventForm(request.POST or None, initial={"event_date": initial_date})
    if request.method == "POST" and form.is_valid():
        event = form.save(commit=False)
        event.user = request.user
        _prepare_calendar_recurrence(event)
        event.save()
        _schedule_next_calendar_event(event)
        messages.success(request, "日历事件已创建。")
        return redirect(_calendar_month_url(event.event_date.replace(day=1)))
    return render(request, "core/form_page.html", {"form": form, "title": "新增日历事件", "back_url": "time_planning", "back_href": _calendar_month_url(month), "submit_label": "保存事件"})

@login_required
def calendar_event_edit(request, pk):
    event = get_object_or_404(CalendarEvent, pk=pk, user=request.user)
    month = event.event_date.replace(day=1)
    previous_recurrence, previous_date = event.recurrence, event.event_date
    form = CalendarEventForm(request.POST or None, instance=event)
    if request.method == "POST" and form.is_valid():
        event = form.save(commit=False)
        _prepare_calendar_recurrence(event, previous_recurrence, previous_date)
        event.save()
        _schedule_next_calendar_event(event)
        messages.success(request, "日历事件已更新。")
        return redirect(_calendar_month_url(event.event_date.replace(day=1)))
    return render(request, "core/form_page.html", {"form": form, "title": "编辑日历事件", "back_url": "time_planning", "back_href": _calendar_month_url(month), "submit_label": "保存修改", "delete_url": reverse("calendar_event_delete", args=[event.pk]), "delete_confirm": "删除这一期及后续重复提醒？" if event.series_id and event.recurrence != CalendarEvent.Recurrence.NONE else "删除这条事件提醒？"})

@login_required
def calendar_event_delete(request, pk):
    event = get_object_or_404(CalendarEvent, pk=pk, user=request.user)
    month = event.event_date.replace(day=1)
    if request.method == "POST":
        if event.series_id and event.recurrence != CalendarEvent.Recurrence.NONE:
            CalendarEvent.objects.filter(user=request.user, series_id=event.series_id, event_date__gte=event.event_date).delete()
            CalendarEvent.objects.filter(user=request.user, series_id=event.series_id, event_date__lt=event.event_date).update(
                recurrence=CalendarEvent.Recurrence.NONE, series_id=None, recurrence_day=None,
            )
            messages.success(request, "这一期及后续重复提醒已删除。")
        else:
            event.delete()
            messages.success(request, "日历事件已删除。")
    return redirect(_calendar_month_url(month))

@login_required
def calendar_event_toggle(request, pk):
    if request.method != "POST":
        return HttpResponseForbidden("请通过表单提交事件状态。")
    event = get_object_or_404(CalendarEvent, pk=pk, user=request.user)
    event.status = CalendarEvent.Status.DOING if event.status == CalendarEvent.Status.DONE else CalendarEvent.Status.DONE
    event.save(update_fields=["status", "updated_at"])
    _schedule_next_calendar_event(event)
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"ok": True, "completed": event.status == CalendarEvent.Status.DONE})
    return redirect(_calendar_month_url(event.event_date.replace(day=1)))

@login_required
def time_block_delete(request, pk):
    block = get_object_or_404(TimeBlock, pk=pk, user=request.user)
    if request.method == "POST":
        block.delete(); messages.success(request, "时间安排已删除。")
    return redirect("time_planning")

@login_required
def time_block_quick_edit(request, pk):
    if request.method != "POST":
        return HttpResponseForbidden("请通过表单提交时间安排文本。")
    block = get_object_or_404(TimeBlock, pk=pk, user=request.user)
    title = request.POST.get("title", "").strip()
    if not title:
        return JsonResponse({"ok": False, "error": "内容不能为空。"}, status=400)
    if len(title) > 160:
        return JsonResponse({"ok": False, "error": "内容不能超过 160 个字符。"}, status=400)
    block.title = title
    fields = ["title"]
    if "notes" in request.POST:
        block.notes = request.POST["notes"]
        fields.append("notes")
    block.save(update_fields=fields)
    return JsonResponse({"ok": True, "title": block.title, "notes": block.notes})

@login_required
def time_block_edit(request, pk):
    block = get_object_or_404(TimeBlock, pk=pk, user=request.user)
    form = TimeBlockForm(request.POST or None, instance=block)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False); obj.user = request.user; obj.save(); messages.success(request, "时间安排已更新。"); return redirect("time_planning")
    return render(request, "core/form_page.html", {"form": form, "title": "编辑固定时间安排", "back_url": "time_planning", "submit_label": "保存安排"})

@login_required
def life_center(request):
    return render(request, "core/life_center.html")

@login_required
def bb_smoking(request):
    return render(request, "core/bb_smoking.html")

def _valid_smoking_state(value):
    if not isinstance(value, dict) or value.get("version") != 1:
        return False
    plan = value.get("plan")
    finance = value.get("finance")
    if not isinstance(plan, dict) or not isinstance(finance, dict):
        return False
    for key in ("wake", "sleep"):
        clock = plan.get(key)
        if not isinstance(clock, str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", clock):
            return False
    limit = plan.get("limit")
    if type(limit) is not int or not 1 <= limit <= 40 or plan["wake"] == plan["sleep"]:
        return False
    if not all(isinstance(value.get(key), dict) for key in ("days", "skips", "dayRates")):
        return False
    if not all(isinstance(entries, list) for group in (value["days"], value["skips"]) for entries in group.values()):
        return False
    if not isinstance(value.get("mainHeadline"), str) or len(value["mainHeadline"]) > 40:
        return False
    if not isinstance(finance.get("brand"), str) or not isinstance(finance.get("item"), str):
        return False
    if len(finance["brand"]) > 40 or len(finance["item"]) > 40:
        return False
    if type(finance.get("perPack")) is not int or not 1 <= finance["perPack"] <= 100:
        return False
    for key, maximum in (("packPrice", 10000), ("itemPrice", 1000000)):
        amount = finance.get(key)
        if type(amount) not in (int, float) or not 0 <= amount <= maximum:
            return False
    return True


@login_required
def bb_smoking_state(request):
    if request.method == "GET":
        saved = SmokingRoomState.objects.filter(user=request.user).first()
        return JsonResponse({"state": saved.data if saved else None, "revision": saved.revision if saved else 0})
    if request.method != "POST":
        return JsonResponse({"error": "method_not_allowed"}, status=405)
    if len(request.body) > 1_000_000:
        return JsonResponse({"error": "too_large"}, status=413)
    try:
        payload = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"error": "invalid_json"}, status=400)
    if not isinstance(payload, dict) or not _valid_smoking_state(payload.get("state")):
        return JsonResponse({"error": "invalid_state"}, status=400)
    revision = payload.get("revision")
    if type(revision) is not int or revision < 0:
        return JsonResponse({"error": "invalid_revision"}, status=400)
    state = payload["state"]
    if revision == 0:
        try:
            SmokingRoomState.objects.create(user=request.user, data=state)
            return JsonResponse({"revision": 1})
        except IntegrityError:
            pass
    else:
        changed = SmokingRoomState.objects.filter(user=request.user, revision=revision).update(
            data=state, revision=revision + 1, updated_at=timezone.now()
        )
        if changed:
            return JsonResponse({"revision": revision + 1})
    saved = SmokingRoomState.objects.get(user=request.user)
    return JsonResponse({"state": saved.data, "revision": saved.revision}, status=409)

@login_required
def finance_records(request):
    configs = {
        "balance": {"model": FinanceBalanceSnapshot, "form": FinanceBalanceForm, "title": "资金", "label": "新增资金记录", "anchor": "balances"},
        "debt": {"model": FinanceDebt, "form": FinanceDebtForm, "title": "负债", "label": "新增负债记录", "anchor": "debts"},
        "income": {"model": FinanceIncome, "form": FinanceIncomeForm, "title": "收入", "label": "新增收入记录", "anchor": "incomes"},
        "expense": {"model": FinanceMonthlyExpense, "form": FinanceExpenseForm, "title": "月开销", "label": "新增月开销记录", "anchor": "expenses"},
        "networth": {"model": FinanceNetWorth, "form": FinanceNetWorthForm, "title": "净资产", "label": "新增净资产记录", "anchor": "networth"},
    }
    if request.method == "POST":
        kind = request.POST.get("kind", "")
        config = configs.get(kind)
        if not config:
            return HttpResponseForbidden("无效的财务记录类型。")
        form = config["form"](request.POST)
        if form.is_valid():
            item = form.save(commit=False)
            item.user = request.user
            item.save()
            messages.success(request, f"{config['title']}记录已添加。")
            return redirect(f"{reverse('finance_records')}#{config['anchor']}")
        messages.error(request, "记录未保存，请检查填写内容。")
        return render(request, "core/finance_records.html", _finance_context(request.user, configs, invalid_kind=kind, invalid_form=form))
    return render(request, "core/finance_records.html", _finance_context(request.user, configs))


def _finance_context(user, configs, invalid_kind=None, invalid_form=None):
    records = {key: config["model"].objects.filter(user=user) for key, config in configs.items()}
    forms = {}
    for key, config in configs.items():
        if key == invalid_kind:
            forms[key] = invalid_form
        else:
            forms[key] = config["form"](initial={"date": timezone.localdate(), "month": timezone.localdate()})
    latest_balance = records["balance"].first()
    assets = latest_balance.total if latest_balance else 0
    latest_debt_date = records["debt"].aggregate(latest=Max("date"))["latest"]
    debt_total = sum((row.amount for row in records["debt"].filter(date=latest_debt_date)), 0) if latest_debt_date else 0
    latest_income = records["income"].first()
    income_total = latest_income.total if latest_income else 0
    latest_expense = records["expense"].first()
    expense_total = latest_expense.total if latest_expense else 0
    net_worth = assets - debt_total
    networth_records = list(records["networth"])
    latest_snapshot_date = max((day for day in (latest_balance.date if latest_balance else None, latest_debt_date) if day), default=None)
    if latest_snapshot_date and not any(row.date == latest_snapshot_date for row in networth_records):
        networth_records.insert(0, {
            "date": latest_snapshot_date, "funds": assets, "debts": debt_total,
            "net_worth": net_worth, "auto_generated": True,
        })
    chart_values = [
        ("资金", assets, "assets"),
        ("负债", debt_total, "debts"),
        ("净资产", net_worth, "net-worth"),
        ("收入", income_total, "income"),
        ("月开销", expense_total, "expenses"),
    ]
    scale = max((abs(value) for _label, value, _tone in chart_values), default=0) or 1
    chart = [{"label": label, "value": value, "tone": tone, "width": max(2, int(abs(value) * 100 / scale)) if value else 0} for label, value, tone in chart_values]
    return {
        "balance_records": records["balance"], "debt_records": records["debt"],
        "income_records": records["income"], "expense_records": records["expense"],
        "networth_records": networth_records, "finance_forms": forms,
        "finance_configs": configs, "chart": chart, "assets_total": assets,
        "debt_total": debt_total, "income_total": income_total,
        "expense_total": expense_total, "net_worth": net_worth,
    }


@login_required
def finance_record_edit(request, kind, pk):
    configs = _finance_configs()
    config = configs.get(kind)
    if not config:
        return HttpResponseForbidden("无效的财务记录类型。")
    item = get_object_or_404(config["model"], pk=pk, user=request.user)
    form = config["form"](request.POST or None, instance=item)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"{config['title']}记录已更新。")
        return redirect(f"{reverse('finance_records')}#{config['anchor']}")
    return render(request, "core/form_page.html", {"form": form, "title": f"编辑{config['title']}记录", "back_url": "finance_records", "submit_label": "保存修改"})


@login_required
def finance_record_delete(request, kind, pk):
    configs = _finance_configs()
    config = configs.get(kind)
    if not config:
        return HttpResponseForbidden("无效的财务记录类型。")
    item = get_object_or_404(config["model"], pk=pk, user=request.user)
    if request.method == "POST":
        item.delete()
        messages.success(request, f"{config['title']}记录已删除。")
    return redirect(f"{reverse('finance_records')}#{config['anchor']}")


def _finance_configs():
    return {
        "balance": {"model": FinanceBalanceSnapshot, "form": FinanceBalanceForm, "title": "资金", "label": "新增资金记录", "anchor": "balances"},
        "debt": {"model": FinanceDebt, "form": FinanceDebtForm, "title": "负债", "label": "新增负债记录", "anchor": "debts"},
        "income": {"model": FinanceIncome, "form": FinanceIncomeForm, "title": "收入", "label": "新增收入记录", "anchor": "incomes"},
        "expense": {"model": FinanceMonthlyExpense, "form": FinanceExpenseForm, "title": "月开销", "label": "新增月开销记录", "anchor": "expenses"},
        "networth": {"model": FinanceNetWorth, "form": FinanceNetWorthForm, "title": "净资产", "label": "新增净资产记录", "anchor": "networth"},
    }

@login_required
def exercise_health(request):
    try:
        raw_day = request.GET.get("date") or request.POST.get("date", "")
        selected_day = date.fromisoformat(raw_day) if raw_day else timezone.localdate()
    except ValueError:
        selected_day = timezone.localdate()

    meals = list(MealEntry.objects.filter(user=request.user, date=selected_day))
    saved_meals = {item.meal_number: item for item in meals}
    last_saved_meal = max(saved_meals, default=0)
    meal_count = last_saved_meal
    try:
        requested_count = int(request.GET.get("meal_count", meal_count))
        meal_count = min(50, max(meal_count, requested_count))
    except (TypeError, ValueError):
        pass

    bound_meal_form = None
    bound_meal_number = None
    action = request.POST.get("action", "") if request.method == "POST" else ""
    if request.method == "POST" and action == "add_meal":
        try:
            current_count = int(request.POST.get("meal_count", meal_count))
        except ValueError:
            current_count = meal_count
        next_count = min(50, max(meal_count, current_count) + 1)
        return redirect(f"{reverse('exercise_health')}?date={selected_day.isoformat()}&meal_count={next_count}#meals")

    if request.method == "POST" and action == "save_meal":
        try:
            bound_meal_number = int(request.POST.get("meal_number", ""))
        except ValueError:
            bound_meal_number = None
        if bound_meal_number is None or not 1 <= bound_meal_number <= 50:
            messages.error(request, "餐次无效。")
        else:
            existing = MealEntry.objects.filter(user=request.user, date=selected_day, meal_number=bound_meal_number).first()
            bound_meal_form = MealEntryForm(request.POST, instance=existing)
            if bound_meal_form.is_valid():
                cleaned = bound_meal_form.cleaned_data
                if cleaned.get("food", "").strip() or cleaned.get("meal_time"):
                    item = bound_meal_form.save(commit=False)
                    item.user = request.user
                    item.date = selected_day
                    item.meal_number = bound_meal_number
                    item.save()
                    messages.success(request, f"第{bound_meal_number}餐已保存。")
                elif existing:
                    existing.delete()
                    messages.success(request, f"第{bound_meal_number}餐记录已清空。")
                next_count = max(meal_count, bound_meal_number)
                return redirect(f"{reverse('exercise_health')}?date={selected_day.isoformat()}&meal_count={next_count}#meals")

    if request.method == "POST" and action == "delete_meal":
        try:
            number = int(request.POST.get("meal_number", ""))
        except ValueError:
            number = 0
        if 1 <= number <= 50:
            MealEntry.objects.filter(user=request.user, date=selected_day, meal_number=number).delete()
            following_meals = MealEntry.objects.filter(
                user=request.user, date=selected_day, meal_number__gt=number
            ).order_by("meal_number")
            for meal in following_meals:
                meal.meal_number -= 1
                meal.save(update_fields=["meal_number"])
        messages.success(request, f"第{number}餐记录已删除。")
        remaining_slots = max(0, meal_count - 1)
        return redirect(f"{reverse('exercise_health')}?date={selected_day.isoformat()}&meal_count={remaining_slots}#meals")

    category_form = None
    custom_type_form = CustomExerciseTypeForm(request.POST if request.method == "POST" and action == "add_custom_type" else None)
    if request.method == "POST" and action == "add_custom_type" and custom_type_form.is_valid():
        custom_type = custom_type_form.save(commit=False)
        custom_type.user = request.user
        custom_type.save()
        return redirect(f"{reverse('exercise_health')}?date={selected_day.isoformat()}&manage_categories=1")

    if request.method == "POST" and action == "delete_category":
        category = get_object_or_404(ExerciseCategory, pk=request.POST.get("category_id"), user=request.user)
        type_name = category.custom_type.name if category.custom_type_id else category.get_kind_display()
        ExerciseLog.objects.filter(category=category).update(
            category=None,
            category_name_snapshot=category.name,
            category_type_snapshot=type_name,
        )
        category.delete()
        return redirect(f"{reverse('exercise_health')}?date={selected_day.isoformat()}&manage_categories=1")

    if request.method == "POST" and action == "delete_custom_type":
        custom_type = get_object_or_404(CustomExerciseType, pk=request.POST.get("custom_type_id"), user=request.user)
        with transaction.atomic():
            for category in custom_type.categories.all():
                ExerciseLog.objects.filter(category=category).update(
                    category=None,
                    category_name_snapshot=category.name,
                    category_type_snapshot=custom_type.name,
                )
            custom_type.delete()
        return redirect(f"{reverse('exercise_health')}?date={selected_day.isoformat()}&manage_categories=1")

    if request.method == "POST" and action == "add_category":
        category_form = ExerciseCategoryForm(request.POST, user=request.user)
        if category_form.is_valid():
            kind = category_form.cleaned_data["kind"]
            custom_type = category_form.cleaned_data["custom_type"]
            name = category_form.cleaned_data["name"].strip()
            duplicate_filter = {"user": request.user, "kind": kind, "name": name, "custom_type": custom_type}
            if ExerciseCategory.objects.filter(**duplicate_filter).exists():
                category_form.add_error("name", "这个分类已经添加过了。")
            else:
                category = category_form.save(commit=False)
                category.user = request.user
                category.custom_type = custom_type
                category.name = name
                category.save()
                return redirect(f"{reverse('exercise_health')}?date={selected_day.isoformat()}&manage_categories=1")

    bound_exercise_form = None
    editing_exercise_id = None
    if request.method == "POST" and action == "edit_exercise":
        try:
            editing_exercise_id = int(request.POST.get("exercise_id", ""))
        except ValueError:
            editing_exercise_id = None
        exercise_to_edit = get_object_or_404(ExerciseLog, user=request.user, pk=editing_exercise_id, date=selected_day)
        bound_exercise_form = ExerciseLogForm(request.POST, instance=exercise_to_edit, user=request.user)
        if bound_exercise_form.is_valid():
            bound_exercise_form.save()
            messages.success(request, "运动记录已更新。")
            return redirect(f"{reverse('exercise_health')}?date={selected_day.isoformat()}#exercise-log")

    exercise_form = ExerciseLogForm(request.POST if request.method == "POST" and action == "add_exercise" else None, user=request.user)
    if request.method == "POST" and action == "add_exercise" and exercise_form.is_valid():
        exercise = exercise_form.save(commit=False)
        exercise.user = request.user
        exercise.date = selected_day
        exercise.save()
        messages.success(request, "运动记录已保存。")
        return redirect(f"{reverse('exercise_health')}?date={selected_day.isoformat()}#exercise-log")

    if request.method == "POST" and action == "delete_exercise":
        try:
            exercise_id = int(request.POST.get("exercise_id", ""))
        except ValueError:
            exercise_id = 0
        ExerciseLog.objects.filter(user=request.user, pk=exercise_id, date=selected_day).delete()
        messages.success(request, "运动记录已删除。")
        return redirect(f"{reverse('exercise_health')}?date={selected_day.isoformat()}#exercise-log")

    meal_rows = []
    meal_numbers = sorted(saved_meals)
    meal_numbers.extend(range(last_saved_meal + 1, meal_count + 1))
    if bound_meal_form is not None and bound_meal_number not in meal_numbers:
        meal_numbers.append(bound_meal_number)
        meal_numbers.sort()
    for number in meal_numbers:
        entry = saved_meals.get(number)
        form = bound_meal_form if bound_meal_number == number and bound_meal_form else MealEntryForm(instance=entry)
        meal_rows.append({"number": number, "entry": entry, "form": form})
    categories = ExerciseCategory.objects.filter(user=request.user)
    custom_types = CustomExerciseType.objects.filter(user=request.user).prefetch_related("categories")
    daily_exercise_logs = ExerciseLog.objects.filter(user=request.user, date=selected_day).select_related("category")
    exercise_rows = []
    for log in daily_exercise_logs:
        edit_form = bound_exercise_form if editing_exercise_id == log.pk and bound_exercise_form else ExerciseLogForm(instance=log, user=request.user)
        edit_form.fields["kind"].widget.attrs["id"] = f"id_kind_edit_{log.pk}"
        edit_form.fields["notes"].widget.attrs["id"] = f"id_notes_edit_{log.pk}"
        exercise_rows.append({"log": log, "form": edit_form, "editing": editing_exercise_id == log.pk})
    training_categories = list(dict.fromkeys(log.category.name if log.category_id else log.category_name_snapshot for log in daily_exercise_logs))
    meal_total = len(meals)
    training_total = daily_exercise_logs.count()
    exercise_month = _parse_calendar_month(request.GET.get("exercise_month"), selected_day)
    exercise_month_end = (exercise_month.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    monthly_exercise_counts = {
        row["date"]: row["total"]
        for row in ExerciseLog.objects.filter(
            user=request.user, date__range=(exercise_month, exercise_month_end)
        ).values("date").annotate(total=Count("id"))
    }
    exercise_calendar_weeks = [
        [{"date": day, "count": monthly_exercise_counts.get(day, 0), "in_month": day.month == exercise_month.month, "selected": day == selected_day}
         for day in week]
        for week in calendar.Calendar(firstweekday=0).monthdatescalendar(exercise_month.year, exercise_month.month)
    ]
    return render(request, "core/exercise_health.html", {
        "selected_day": selected_day,
        "previous_day": selected_day - timedelta(days=1),
        "next_day": selected_day + timedelta(days=1),
        "meal_rows": meal_rows,
        "meal_count": meal_count,
        "exercise_form": exercise_form,
        "category_form": category_form,
        "aerobic_categories": categories.filter(kind=ExerciseCategory.Kind.AEROBIC),
        "anaerobic_categories": categories.filter(kind=ExerciseCategory.Kind.ANAEROBIC),
        "custom_categories": categories.filter(kind=ExerciseCategory.Kind.CUSTOM),
        "custom_types": custom_types,
        "custom_type_form": custom_type_form,
        "exercise_logs": daily_exercise_logs,
        "exercise_rows": exercise_rows,
        "all_exercise_categories": categories,
        "meal_total": meal_total,
        "meal_ring_percent": min(meal_total, 4) * 25,
        "training_total": training_total,
        "training_ring_percent": 100 if training_total else 0,
        "training_categories": training_categories,
        "exercise_month": exercise_month,
        "previous_exercise_month": (exercise_month - timedelta(days=1)).replace(day=1),
        "next_exercise_month": (exercise_month_end + timedelta(days=1)).replace(day=1),
        "exercise_calendar_weeks": exercise_calendar_weeks,
        "exercise_month_days": len(monthly_exercise_counts),
        "exercise_month_sessions": sum(monthly_exercise_counts.values()),
    })

@login_required
def tasks(request):
    initial = {"start_time": f"{request.GET.get('date')}T00:00"} if request.GET.get("date") else None
    form = TaskForm(request.POST or None, user=request.user, initial=initial)
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False); item.user = request.user
        item.completed_at = timezone.now() if item.status == Task.Status.DONE else None
        item.save(); messages.success(request, "任务已创建。"); return redirect("tasks")
    qs = Task.objects.filter(user=request.user).select_related("project", "domain", "weekly_plan__project", "weekly_plan__weekly_review").annotate(
        priority_rank=Case(
            When(priority=Task.Priority.TOP, then=Value(0)),
            When(priority=Task.Priority.HIGH, then=Value(1)),
            When(priority=Task.Priority.NORMAL, then=Value(2)),
            When(priority=Task.Priority.LOW, then=Value(3)),
            default=Value(4),
            output_field=IntegerField(),
        )
    )
    status = request.GET.get("status", "open")
    sort = request.GET.get("sort", "priority")
    if sort not in {"priority", "time"}: sort = "priority"
    if status == "open": qs = qs.exclude(status__in=[Task.Status.DONE, Task.Status.CANCELLED])
    elif status in dict(Task.Status.choices): qs = qs.filter(status=status)
    if sort == "time": qs = qs.order_by(F("start_time").asc(nulls_last=True), "priority_rank", "created_at")
    else: qs = qs.order_by("priority_rank", F("start_time").asc(nulls_last=True), "-created_at")
    return render(request, "core/tasks.html", {"form": form, "items": qs[:100], "status_filter": status, "sort_filter": sort})

@login_required
def task_edit(request, pk):
    item = get_object_or_404(Task, pk=pk, user=request.user)
    form = TaskForm(request.POST or None, instance=item, user=request.user)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False); obj.completed_at = obj.completed_at or (timezone.now() if obj.status == Task.Status.DONE else None); obj.save(); messages.success(request, "任务已更新。"); return redirect("tasks")
    return render(request, "core/form_page.html", {"form": form, "title": "编辑任务", "back_url": "tasks", "submit_label": "保存任务"})

@login_required
def task_delete(request, pk):
    item = get_object_or_404(Task, pk=pk, user=request.user)
    next_page = request.POST.get("next", "tasks")
    if request.method == "POST":
        item.delete()
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            today_tasks = Task.objects.filter(user=request.user, start_time__date=timezone.localdate()).exclude(status__in=[Task.Status.CANCELLED, Task.Status.PAUSED])
            return JsonResponse({"ok": True, "id": pk, "done_count": today_tasks.filter(status=Task.Status.DONE).count(), "task_count": today_tasks.count()})
        messages.success(request, "任务已删除。")
        if next_page == "tasks":
            status = request.POST.get("status", "open")
            if status not in {"open", "", *(value for value, _label in Task.Status.choices)}:
                status = "open"
            sort = request.POST.get("sort", "priority")
            if sort not in {"priority", "time"}: sort = "priority"
            query = f"?status={status}" + ("&sort=time" if sort == "time" else "")
            return redirect(f"{reverse('tasks')}{query}")
    return redirect(next_page if next_page in {"tasks", "today", "week"} else "tasks")

@login_required
def task_toggle(request, pk):
    item = get_object_or_404(Task, pk=pk, user=request.user)
    if request.method == "POST":
        item.status = Task.Status.DOING if item.status == Task.Status.DONE else Task.Status.DONE
        item.completed_at = timezone.now() if item.status == Task.Status.DONE else None
        item.save(update_fields=["status", "completed_at"])
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            today = timezone.localdate()
            today_tasks = Task.objects.filter(user=request.user, start_time__date=today).exclude(status=Task.Status.CANCELLED)
            return JsonResponse({"ok": True, "id": item.pk, "completed": item.status == Task.Status.DONE, "done_count": today_tasks.filter(status=Task.Status.DONE).count(), "task_count": today_tasks.count()})
    next_page = request.POST.get("next", "today")
    return redirect(next_page if next_page in {"today", "week", "tasks"} else "today")

@login_required
def projects(request):
    form = ProjectForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False); obj.user = request.user; obj.save(); messages.success(request, "长期目标已创建。"); return redirect("projects")
    status_filter = request.GET.get("status", "all")
    if status_filter not in {"all", *(value for value, _label in Project.Status.choices)}: status_filter = "all"
    period_filter = request.GET.get("period", "all")
    if period_filter not in {"all", "past", "future", "undated"}: period_filter = "all"
    priority_filter = request.GET.get("priority", "all")
    priority_values = {value for value, _label in Project.Priority.choices}
    if priority_filter not in {"all", *priority_values}: priority_filter = "all"
    items = list(Project.objects.filter(user=request.user).select_related("domain").annotate(
        priority_rank=Case(
            When(priority=Project.Priority.TOP, then=Value(0)),
            When(priority=Project.Priority.HIGH, then=Value(1)),
            When(priority=Project.Priority.NORMAL, then=Value(2)),
            When(priority=Project.Priority.LOW, then=Value(3)),
            default=Value(4),
            output_field=IntegerField(),
        )
    ).order_by("priority_rank", "-created_at"))
    if status_filter != "all": items = [item for item in items if item.status == status_filter]
    if priority_filter != "all": items = [item for item in items if item.priority == priority_filter]
    if period_filter != "all":
        today = timezone.localdate()
        def goal_date(item): return item.target_date or item.start_date
        if period_filter == "past": items = [item for item in items if goal_date(item) and timezone.localtime(goal_date(item)).date() < today]
        elif period_filter == "future": items = [item for item in items if goal_date(item) and timezone.localtime(goal_date(item)).date() >= today]
        else: items = [item for item in items if not goal_date(item)]
    return render(request, "core/projects.html", {
        "form": form, "items": items, "status_filter": status_filter, "period_filter": period_filter,
        "priority_filter": priority_filter, "priority_choices": Project.Priority.choices,
        "project_status_choices": Project.Status.choices,
    })

@login_required
def project_edit(request, pk):
    item = get_object_or_404(Project, pk=pk, user=request.user); form = ProjectForm(request.POST or None, instance=item, user=request.user)
    if request.method == "POST" and form.is_valid(): form.save(); messages.success(request, "长期目标已更新。"); return redirect("projects")
    return render(request, "core/form_page.html", {"form": form, "title": "编辑长期目标", "back_url": "projects", "submit_label": "保存长期目标"})

@login_required
def project_delete(request, pk):
    item = get_object_or_404(Project, pk=pk, user=request.user)
    if request.method == "POST": item.delete(); messages.success(request, "长期目标已删除，关联任务和周计划保留。")
    return redirect("projects")

@login_required
def habits(request):
    form = HabitCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False); obj.user = request.user; obj.save(); messages.success(request, "习惯已创建。"); return redirect("habits")
    week = _week_start(timezone.localdate()); logs = HabitLog.objects.filter(user=request.user, date__range=(week, week + timedelta(days=6)), completed=True).values_list("habit_id", flat=True)
    from collections import Counter
    counts = Counter(logs)
    today_logs = {log.habit_id: log for log in HabitLog.objects.filter(user=request.user, date=timezone.localdate())}
    return render(request, "core/habits.html", {"form": form, "items": Habit.objects.filter(user=request.user), "today": timezone.localdate(), "today_logs": today_logs, "weekly_counts": counts, "logs": HabitLog.objects.filter(user=request.user, completed=True).select_related("habit").order_by("-date", "habit__id")})

@login_required
def habit_log(request, pk):
    habit = get_object_or_404(Habit, pk=pk, user=request.user)
    if request.method == "POST":
        is_ajax = request.headers.get("x-requested-with") == "XMLHttpRequest"
        today = timezone.localdate()
        try:
            log_date = date.fromisoformat(request.POST.get("date", "")) if request.POST.get("date") else today
        except ValueError:
            return JsonResponse({"ok": False, "error": "日期无效。"}, status=400) if is_ajax else redirect("today")
        if log_date < _week_start(today) or log_date > today:
            return JsonResponse({"ok": False, "error": "只能记录本周已到来的日期。"}, status=400) if is_ajax else redirect("today")
        log, created = HabitLog.objects.get_or_create(user=request.user, habit=habit, date=log_date, defaults={"completed": True})
        if not created:
            log.completed = not log.completed
            log.save(update_fields=["completed"])
            if not is_ajax: messages.success(request, "习惯打卡状态已更新。")
        elif not is_ajax:
            messages.success(request, "习惯打卡已完成。")
        if is_ajax:
            active_habits = Habit.objects.filter(user=request.user, active=True)
            completed_count = HabitLog.objects.filter(user=request.user, habit__in=active_habits, date=today, completed=True).count()
            return JsonResponse({"ok": True, "completed": log.completed, "date": log_date.isoformat(), "done_count": completed_count, "habit_count": active_habits.count()})
        return redirect("today" if request.POST.get("next") == "today" else "habits")
    return redirect("habits")

@login_required
def habit_daily_note(request, pk):
    habit = get_object_or_404(Habit, pk=pk, user=request.user)
    if request.method == "POST":
        text = request.POST.get("notes", "").strip()
        log, created = HabitLog.objects.get_or_create(user=request.user, habit=habit, date=timezone.localdate(), defaults={"completed": False, "notes": text})
        if created and not text:
            log.delete()
        elif not created:
            log.notes = text
            if not text and not log.completed:
                log.delete()
            else:
                log.save(update_fields=["notes"])
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"ok": True, "notes": text})
        messages.success(request, "今日收获与进度已保存。" if text else "今日收获与进度已清除。")
    return redirect("today")

@login_required
def habit_edit(request, pk):
    item = get_object_or_404(Habit, pk=pk, user=request.user); form = HabitForm(request.POST or None, instance=item)
    if request.method == "POST" and form.is_valid(): form.save(); messages.success(request, "习惯已更新。"); return redirect("habits")
    return render(request, "core/form_page.html", {"form": form, "title": "编辑习惯", "back_url": "habits", "submit_label": "保存习惯"})

@login_required
def habit_delete(request, pk):
    item = get_object_or_404(Habit, pk=pk, user=request.user)
    if request.method == "POST": item.delete(); messages.success(request, "习惯及其打卡记录已删除。")
    return redirect("habits")

@login_required
def reviews(request):
    daily_q = request.GET.get("daily_q", "").strip()
    weekly_q = request.GET.get("weekly_q", "").strip()
    daily = DailyReview.objects.filter(user=request.user).filter(
        Q(completed__gt="") | Q(problem__gt="") | Q(next_step__gt="")
    )
    weekly = WeeklyReview.objects.filter(user=request.user).filter(
        Q(focus__gt="") | Q(wins__gt="") | Q(delayed_tasks__gt="") | Q(overtime_tasks__gt="")
        | Q(project_progress__gt="") | Q(habit_summary__gt="") | Q(next_week__gt="") | Q(reflection__gt="")
    )
    if daily_q:
        daily = daily.filter(Q(completed__icontains=daily_q) | Q(problem__icontains=daily_q) | Q(next_step__icontains=daily_q))
    else:
        daily = daily[:30]
    if weekly_q:
        weekly = weekly.filter(
            Q(focus__icontains=weekly_q) | Q(wins__icontains=weekly_q) | Q(delayed_tasks__icontains=weekly_q)
            | Q(overtime_tasks__icontains=weekly_q) | Q(project_progress__icontains=weekly_q)
            | Q(habit_summary__icontains=weekly_q) | Q(next_week__icontains=weekly_q) | Q(reflection__icontains=weekly_q)
        )
    else:
        weekly = weekly[:20]
    daily = list(daily)
    weekly = list(weekly)
    for entries, keyword, fields in (
        (daily, daily_q, ("completed", "problem", "next_step")),
        (weekly, weekly_q, ("focus", "wins", "delayed_tasks", "overtime_tasks", "project_progress", "habit_summary", "next_week", "reflection")),
    ):
        if not keyword:
            continue
        for entry in entries:
            for field in fields:
                value = getattr(entry, field)
                html = review_rich_html(value)
                plain = rich_text_to_plain(html) if html is not None else value
                text = " ".join(plain.split())
                position = text.casefold().find(keyword.casefold())
                if position >= 0:
                    start = max(0, position - 24)
                    end = position + len(keyword) + 48
                    entry.match_excerpt = ("…" if start else "") + text[start:end] + ("…" if end < len(text) else "")
                    break
    return render(request, "core/reviews.html", {"daily": daily, "weekly": weekly, "daily_q": daily_q, "weekly_q": weekly_q, "today": timezone.localdate(), "week_start": _week_start(timezone.localdate())})


def _review_back_href(request, section):
    terms = {key: request.GET.get(key, "").strip() for key in ("daily_q", "weekly_q") if request.GET.get(key, "").strip()}
    if not terms:
        return reverse("reviews")
    return f"{reverse('reviews')}?{urlencode(terms)}#{section}-records"


def _review_task_suggestion(label, name):
    separator = "\n" if "\n" in name or "\r" in name else ""
    return f"{label}{separator}{name}"


@login_required
def daily_review(request):
    try: day = date.fromisoformat(request.GET.get("date", "")) if request.GET.get("date") else timezone.localdate()
    except ValueError: day = timezone.localdate()
    review, _ = DailyReview.objects.get_or_create(user=request.user, date=day); form = DailyReviewForm(request.POST or None, instance=review)
    back_href = _review_back_href(request, "daily")
    if request.method == "POST" and form.is_valid(): form.save(); messages.success(request, "每日复盘已保存。"); return redirect(back_href)
    completed_tasks = Task.objects.filter(user=request.user, status=Task.Status.DONE, completed_at__date=day).order_by("completed_at", "created_at")
    # Include older completed tasks that predate completed_at tracking when they were planned for this day.
    legacy_tasks = Task.objects.filter(user=request.user, status=Task.Status.DONE, completed_at__isnull=True, start_time__date=day).order_by("start_time", "created_at")
    completed_lines = [_review_task_suggestion("任务：", task.name) for task in list(completed_tasks) + list(legacy_tasks)]
    completed_habits = HabitLog.objects.filter(user=request.user, date=day, completed=True).select_related("habit").order_by("habit__id")
    completed_lines.extend(f"习惯：{log.habit.name}" + (f"（备注：{log.notes.strip()}）" if log.notes.strip() else "") for log in completed_habits)
    next_day = day + timedelta(days=1)
    next_tasks = Task.objects.filter(user=request.user, start_time__date=next_day, status=Task.Status.DOING).order_by("start_time", "-priority", "created_at")
    next_lines = [_review_task_suggestion("任务：", task.name) for task in next_tasks]
    return render(request, "core/daily_review_form.html", {**review_calendar(request, day), "form": form, "title": f"每日复盘 · {day:%Y-%m-%d}", "selected_day": day, "is_today": day == timezone.localdate(), "back_url": "reviews", "back_href": back_href, "daily_q": request.GET.get("daily_q", ""), "weekly_q": request.GET.get("weekly_q", ""), "search_term": request.GET.get("highlight", "").strip(), "submit_label": "保存复盘", "completed_suggestions": completed_lines, "next_suggestions": next_lines})

@login_required
def weekly_review(request):
    try: start = date.fromisoformat(request.GET.get("week", "")) if request.GET.get("week") else _week_start(timezone.localdate())
    except ValueError: start = _week_start(timezone.localdate())
    start = _week_start(start); end = start + timedelta(days=6)
    review, _ = WeeklyReview.objects.get_or_create(user=request.user, week_start=start)
    form = WeeklyReviewForm(request.POST or None, instance=review)
    back_href = _review_back_href(request, "weekly")
    if request.method == "POST" and form.is_valid(): form.save(); messages.success(request, "每周复盘已保存。"); return redirect(back_href)
    completed_tasks = list(Task.objects.filter(user=request.user, status=Task.Status.DONE, completed_at__date__range=(start, end)).order_by("completed_at", "created_at"))
    legacy_tasks = Task.objects.filter(user=request.user, status=Task.Status.DONE, completed_at__isnull=True, start_time__date__range=(start, end)).order_by("start_time", "created_at")
    seen_task_ids = {task.pk for task in completed_tasks}
    completed_tasks.extend(task for task in legacy_tasks if task.pk not in seen_task_ids)
    task_suggestions = []
    for task in completed_tasks:
        completed_on = timezone.localtime(task.completed_at or task.start_time).date()
        task_suggestions.append(_review_task_suggestion(f"{completed_on:%m月%d日} · 任务：", task.name))

    habit_logs = HabitLog.objects.filter(user=request.user, date__range=(start, end), completed=True).select_related("habit").order_by("date", "habit__id")
    habit_suggestions = [f"{log.date:%m月%d日} · {log.habit.name}" + (f"（备注：{log.notes.strip()}）" if log.notes.strip() else "") for log in habit_logs]

    week_plans = list(WeeklyFocusTask.objects.filter(user=request.user, weekly_review=review, project__isnull=False).select_related("project").order_by("project__name", "start_time", "created_at"))
    goal_task_filter = (Q(start_time__date__range=(start, end)) | Q(completed_at__date__range=(start, end)) | Q(weekly_plan__weekly_review=review))
    goal_tasks = Task.objects.filter(user=request.user).filter(goal_task_filter).filter(
        Q(project__isnull=False) | Q(weekly_plan__project__isnull=False)
    ).select_related("project", "weekly_plan__project").order_by("project__name", "weekly_plan__project__name", "start_time", "created_at")
    goal_sections = {}
    for plan in week_plans:
        goal_sections.setdefault(plan.project.name, []).append(f"周计划：{plan.name}（{plan.get_status_display()}）")
    for task in goal_tasks:
        project = task.project or (task.weekly_plan.project if task.weekly_plan_id else None)
        if project:
            suggestion = _review_task_suggestion("任务：", f"{task.name}（{task.get_status_display()}）")
            goal_sections.setdefault(project.name, []).append(suggestion)
    goal_suggestions = []
    for name, lines in sorted(goal_sections.items()):
        goal_suggestions.append(f"长期目标：{name}")
        goal_suggestions.extend(lines)

    next_start = start + timedelta(days=7)
    next_end = next_start + timedelta(days=6)
    next_tasks = Task.objects.filter(user=request.user, start_time__date__range=(next_start, next_end), status=Task.Status.DOING).order_by("start_time", "-priority", "created_at")
    next_events = CalendarEvent.objects.filter(user=request.user, event_date__range=(next_start, next_end), status=CalendarEvent.Status.DOING).order_by("event_date", "start_time", "created_at")
    next_suggestions = [
        _review_task_suggestion(f"{timezone.localtime(task.start_time):%m月%d日} · 任务：", task.name)
        for task in next_tasks
    ]
    next_suggestions.extend(f"{event.event_date:%m月%d日} · 日历：{event.title}" + (f"（{event.notes.strip()}）" if event.notes.strip() else "") for event in next_events)
    context = {
        "form": form, "title": f"每周复盘 · {start:%m-%d} 至 {end:%m-%d}", "back_url": "reviews", "back_href": back_href, "search_term": request.GET.get("highlight", "").strip(), "submit_label": "保存周复盘",
        "week_start": start, "week_end": end,
        "task_suggestions": task_suggestions,
        "habit_suggestions": habit_suggestions,
        "goal_suggestions": goal_suggestions,
        "next_suggestions": next_suggestions,
    }
    context.update(review_calendar(request, start))
    return render(request, "core/weekly_review.html", context)

@login_required
def settings_page(request):
    setting, _ = UserSetting.objects.get_or_create(user=request.user)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "theme":
            theme = request.POST.get("theme", "")
            if theme in dict(UserSetting.Theme.choices):
                setting.theme = theme; setting.save(update_fields=["theme"]); messages.success(request, "界面主题已保存。")
        elif action == "layout":
            setting.navigation_order = ",".join(normalize_order(request.POST.get("navigation_order", ""), NAV_ITEMS))
            setting.dashboard_order = ",".join(normalize_order(request.POST.get("dashboard_order", ""), DASHBOARD_ITEMS))
            setting.dashboard_visible = ",".join(normalize_selection(request.POST.getlist("dashboard_visible"), DASHBOARD_ITEMS))
            widths = {}
            for key, _label in DASHBOARD_ITEMS:
                value = request.POST.get(f"dashboard_width_{key}", "")
                if value in {"half", "full"}:
                    widths[key] = value
            setting.dashboard_widths = json.dumps(widths)
            setting.save(update_fields=["navigation_order", "dashboard_order", "dashboard_visible", "dashboard_widths"])
            messages.success(request, "工作台顺序已保存。")
        return redirect("settings")
    nav_by_id = {item[0]: item for item in NAV_ITEMS}
    dashboard_by_id = {item[0]: item for item in DASHBOARD_ITEMS}
    navigation_order = normalize_order(setting.navigation_order, NAV_ITEMS)
    dashboard_order = normalize_order(setting.dashboard_order, DASHBOARD_ITEMS)
    dashboard_visible = visible_ids(setting.dashboard_visible, DASHBOARD_ITEMS)
    if "fat_loss" not in setting.dashboard_order.split(",") and "fat_loss" not in dashboard_visible:
        dashboard_visible.append("fat_loss")
    dashboard_widths = normalize_dashboard_widths(setting.dashboard_widths)
    visible_set = set(dashboard_visible)
    return render(request, "core/settings.html", {"domain_count": Domain.objects.filter(user=request.user).count(), "habit_count": Habit.objects.filter(user=request.user).count(), "setting": setting, "navigation_items": [{"id": key, "label": nav_by_id[key][1]} for key in navigation_order], "dashboard_items": [{"id": key, "label": dashboard_by_id[key][1], "visible": key in visible_set, "width": dashboard_widths.get(key, "full" if key in {"stats", "weekly"} else "half"), "resizable": key not in {"stats", "weekly"}} for key in dashboard_order], "navigation_order": ",".join(navigation_order), "dashboard_order": ",".join(dashboard_order), "dashboard_visible": ",".join(dashboard_visible)})

@login_required
def domains(request):
    form = DomainForm(request.POST or None)
    if request.method == "POST" and form.is_valid(): obj = form.save(commit=False); obj.user = request.user; obj.save(); messages.success(request, "领域已创建。"); return redirect("domains")
    return render(request, "core/domains.html", {"form": form, "items": Domain.objects.filter(user=request.user)})

@login_required
def domain_delete(request, pk):
    item = get_object_or_404(Domain, pk=pk, user=request.user)
    if request.method == "POST": item.delete(); messages.success(request, "领域已删除，关联长期目标和任务保留。")
    return redirect("domains")
