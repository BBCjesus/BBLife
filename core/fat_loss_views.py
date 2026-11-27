import calendar
from urllib.parse import urlencode
from datetime import date, datetime, time, timedelta
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.urls import reverse
from .fat_loss_forms import FatLossPlanForm, FatLossWeekForm, FatLossReviewForm
from .models import FatLossPlan, FatLossWeek, FatLossDay, Project, ExerciseLog, MealEntry


@login_required
def fat_loss(request):
    today = timezone.localdate()
    plan = FatLossPlan.objects.filter(user=request.user).select_related("project").first()
    action = request.POST.get("action") if request.method == "POST" else None
    settings_form = FatLossPlanForm(request.POST if action == "settings" else None, instance=plan, user=request.user)
    if action == "settings" and settings_form.is_valid():
        with transaction.atomic():
            plan = settings_form.save(commit=False)
            plan.user = request.user
            project = plan.project or Project(user=request.user)
            project.name = settings_form.cleaned_data["goal_name"]
            project.start_date = timezone.make_aware(datetime.combine(plan.start_date, time.min))
            project.target_date = timezone.make_aware(datetime.combine(plan.start_date + timedelta(days=99), time(23, 59)))
            project.save()
            plan.project = project
            plan.save()
        messages.success(request, "目标计划已保存。")
        return redirect("fat_loss")
    context = {"settings_form": settings_form}
    if plan:
        if action == "settings":
            plan.refresh_from_db()
        end = plan.start_date + timedelta(days=99)
        health_context, response = weekly_health(request, plan, today, end)
        if response:
            return response
        context.update(health_context)
        context.update({"plan": plan, "today": today, "end": end,
            "day_number": max(0, min(100, (today - plan.start_date).days + 1)),
            "days_left": max(0, (end - today).days),
            "time_progress": max(0, min(100, (today - plan.start_date).days + 1))})
    return render(request, "core/fat_loss.html", context)


def weekly_health(request, plan, today, end):
    selected = min(max(today, plan.start_date), end)
    try:
        day = date.fromisoformat(request.GET.get("health_week", selected.isoformat()))
    except ValueError:
        raise Http404("无效的日期")
    start = day - timedelta(days=day.weekday())
    finish = start + timedelta(days=6)
    if finish < plan.start_date or start > end:
        raise Http404("日期不在计划期内")
    month_view = request.GET.get("calendar_view") == "month"
    calendar_start, calendar_end = start, finish
    if month_view:
        try:
            month = date.fromisoformat(request.GET.get("calendar_month", min(max(selected, start), finish).strftime("%Y-%m")) + "-01")
        except ValueError:
            raise Http404("无效的月份")
        calendar_start = month
        calendar_end = month.replace(day=calendar.monthrange(month.year, month.month)[1])
        if calendar_end < plan.start_date or calendar_start > end:
            raise Http404("月份不在计划期内")
    week = FatLossWeek.objects.filter(plan=plan, week_start=start).first()
    action = request.POST.get("action") if request.method == "POST" else None
    form = FatLossWeekForm(request.POST if action == "health_week" else None, instance=week)
    review_form = FatLossReviewForm(request.POST if action == "health_review" else None, instance=week)
    base_query = {"health_week": start.isoformat()}
    if month_view:
        base_query.update(calendar_view="month", calendar_month=month.strftime("%Y-%m"))
    def url(**changes):
        return reverse("fat_loss") + "?" + urlencode({**base_query, **changes})
    diet_error = None
    if action == "diet_type":
        try:
            diet_day = date.fromisoformat(request.POST.get("day", ""))
        except ValueError:
            raise Http404("无效的日期")
        if not max(calendar_start, plan.start_date) <= diet_day <= min(calendar_end, end):
            raise Http404("日期不在本周计划范围内")
        diet_type = request.POST.get("diet_type", "")
        if diet_type not in {"", *FatLossDay.DietType.values}:
            diet_error = "请选择有效的饮食日类型。"
        else:
            with transaction.atomic():
                target_week, _ = FatLossWeek.objects.get_or_create(plan=plan, week_start=diet_day - timedelta(days=diet_day.weekday()))
                FatLossDay.objects.update_or_create(week=target_week, date=diet_day, defaults={"diet_type": diet_type})
            return {}, redirect(url() + "#health-calendar")
    if action in ("health_week", "health_review"):
        active_form = form if action == "health_week" else review_form
        if active_form.is_valid():
            item = active_form.save(commit=False)
            item.plan, item.week_start = plan, start
            item.save()
            if action == "health_week" and request.headers.get("x-requested-with") == "XMLHttpRequest":
                return {}, JsonResponse({"ok": True, "anaerobic_target": item.anaerobic_target, "aerobic_target": item.aerobic_target})
            messages.success(request, "本周安排已保存。" if action == "health_week" else "每周复盘已保存。")
            return {}, redirect(url() + ("#weekly-health" if action == "health_week" else "#health-review"))
    if action == "health_week" and request.headers.get("x-requested-with") == "XMLHttpRequest":
        return {}, JsonResponse({"ok": False, "errors": form.errors}, status=400)
    logs = list(ExerciseLog.objects.filter(user=request.user, date__range=(max(calendar_start, plan.start_date), min(calendar_end, end, today))).select_related("category"))
    grouped = {}
    for log in logs:
        kind = log.category.kind if log.category else {"有氧": "aerobic", "无氧": "anaerobic"}.get(log.category_type_snapshot, "custom")
        grouped.setdefault(log.date, {}).setdefault(kind, []).append(log)
    diet_days = {item.date: item.diet_type for item in FatLossDay.objects.filter(week__plan=plan, date__range=(calendar_start, calendar_end))}
    cells = []
    display_start = calendar_start - timedelta(days=calendar_start.weekday()) if month_view else start
    display_end = calendar_end + timedelta(days=6-calendar_end.weekday()) if month_view else finish
    for offset in range((display_end-display_start).days+1):
        day = display_start + timedelta(days=offset)
        kinds = grouped.get(day, {})
        cells.append({"date": day, "in_plan": plan.start_date <= day <= end and calendar_start <= day <= calendar_end,
            "is_today": day == today, "future": day > today, "diet_type": diet_days.get(day, ""),
            "circles": [{"kind": kind, "label": label, "count": len(kinds[kind]), "summary": "、".join(dict.fromkeys(log.category.name if log.category else log.category_name_snapshot or "历史运动" for log in kinds[kind])), "url": url(exercise_day=day.isoformat(), kind=kind) + "#exercise-details"}
                for kind, label in (("anaerobic", "无氧"), ("aerobic", "有氧"), ("custom", "其他")) if kind in kinds]})
    details_day = None
    details_logs = []
    if request.GET.get("exercise_day"):
        try:
            details_day = date.fromisoformat(request.GET["exercise_day"])
        except ValueError:
            raise Http404("无效的运动日期")
        if not max(calendar_start, plan.start_date) <= details_day <= min(calendar_end, end, today):
            raise Http404("运动日期不在显示范围内")
        kind = request.GET.get("kind")
        if kind not in ("anaerobic", "aerobic", "custom"):
            raise Http404("无效的运动类型")
        details_logs = grouped.get(details_day, {}).get(kind, [])
    weekly_logs = ExerciseLog.objects.filter(user=request.user, date__range=(max(start, plan.start_date), min(finish, end, today)))
    # Count training days, so several exercises in one session do not inflate completion.
    def days_count(kind, label):
        from django.db.models import Q
        return weekly_logs.filter(Q(category__kind=kind) | Q(category__isnull=True, category_type_snapshot=label)).values("date").distinct().count()
    summary = [f"无氧 {days_count('anaerobic', '无氧')} 天 / 目标 {week.anaerobic_target if week else 3} 次；有氧 {days_count('aerobic', '有氧')} 天 / 目标 {week.aerobic_target if week else 1} 次"]
    summary_logs = list(weekly_logs.select_related("category"))
    for log in summary_logs:
        name = log.category.name if log.category else log.category_name_snapshot or "历史运动"
        detail = f"{log.date:%m月%d日} · {name}"
        if log.duration_minutes:
            detail += f" · {log.duration_minutes} 分钟"
        if log.notes:
            detail += " · " + log.notes
        summary.append(detail)
    if not summary_logs:
        summary.append("本周尚无运动健康记录。")
    return {
        "exercise_summary": "\n".join(summary), "diet_type_choices": FatLossDay.DietType.choices, "diet_error": diet_error,
        "health_week_form": form, "health_review_form": review_form, "health_week_start": start, "health_week_end": finish,
        "health_previous_url": url(health_week=(start - timedelta(days=7)).isoformat()) + "#weekly-health" if start > plan.start_date else None,
        "health_next_url": url(health_week=(start + timedelta(days=7)).isoformat()) + "#weekly-health" if finish < end else None,
        "health_post_url": url(), "health_calendar": [cells[index:index+7] for index in range(0,len(cells),7)],
        "calendar_month_view": month_view, "calendar_month": calendar_start,
        "calendar_week_url": url(calendar_view="week") + "#health-calendar",
        "calendar_month_url": url(calendar_view="month") + "#health-calendar",
        "calendar_previous_month_url": url(calendar_month=(calendar_start-timedelta(days=1)).strftime("%Y-%m")) + "#health-calendar" if month_view and calendar_start > plan.start_date.replace(day=1) else None,
        "calendar_next_month_url": url(calendar_month=(calendar_end+timedelta(days=1)).strftime("%Y-%m")) + "#health-calendar" if month_view and calendar_end < end else None,
        "health_anaerobic_done": days_count("anaerobic", "无氧"), "health_aerobic_done": days_count("aerobic", "有氧"),
        "health_meal_days": MealEntry.objects.filter(user=request.user, date__range=(max(start, plan.start_date), min(finish, end, today))).exclude(food="").values("date").distinct().count(),
        "health_anaerobic_target": week.anaerobic_target if week else 3, "health_aerobic_target": week.aerobic_target if week else 1,
        "exercise_details_day": details_day, "exercise_details_logs": details_logs,
    }, None
