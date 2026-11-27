import json
from datetime import date, datetime, time, timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from .models import BlackboardNote, CalendarEvent, CustomExerciseType, DailyReview, Domain, ExerciseCategory, ExerciseLog, FinanceBalanceSnapshot, FinanceDebt, FinanceIncome, FinanceMonthlyExpense, FinanceNetWorth, Habit, HabitLog, MealEntry, Project, SmokingRoomState, Task, TimeBlock, UserSetting, WeeklyFocusTask, WeeklyReview

User = get_user_model()

def local_datetime(day, clock=time.min):
    return timezone.make_aware(datetime.combine(day, clock))

class LifeOSAccessTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="alice", password="S3cure-pass-123")
        self.other = User.objects.create_user(username="bob", password="S3cure-pass-456")

    def test_private_pages_require_login(self):
        response = self.client.get(reverse("today"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_login_and_logout(self):
        response = self.client.post(reverse("login"), {"username": "alice", "password": "S3cure-pass-123"})
        self.assertRedirects(response, reverse("today"))
        self.assertEqual(self.client.get(reverse("today")).status_code, 200)
        self.client.post(reverse("logout"))
        self.assertRedirects(self.client.get(reverse("today")), f"{reverse('login')}?next={reverse('today')}")

    def test_task_data_is_scoped_to_owner(self):
        Task.objects.create(user=self.other, name="Bob private", start_time=local_datetime(timezone.localdate()))
        self.client.force_login(self.user)
        response = self.client.get(reverse("tasks"))
        self.assertNotContains(response, "Bob private")
        foreign = Task.objects.get(name="Bob private")
        self.assertEqual(self.client.get(reverse("task_edit", args=[foreign.pk])).status_code, 404)

    def test_task_create_and_status_toggle(self):
        self.client.force_login(self.user)
        task_form = self.client.get(reverse("tasks"))
        self.assertContains(task_form, 'type="datetime-local" name="start_time"')
        self.assertContains(task_form, 'type="datetime-local" name="end_time"')
        self.assertNotContains(task_form, "计划日期")
        today = timezone.localdate()
        response = self.client.post(reverse("tasks"), {"name": "Write plan", "start_time": f"{today.isoformat()}T09:30", "end_time": f"{today.isoformat()}T10:00", "priority": "top", "status": "doing", "estimated_minutes": 30, "actual_minutes": 0, "notes": ""})
        self.assertRedirects(response, reverse("tasks"))
        task = Task.objects.get(user=self.user, name="Write plan")
        self.assertEqual(timezone.localtime(task.start_time).time().replace(tzinfo=None), time(9, 30))
        self.assertEqual(timezone.localtime(task.end_time).time().replace(tzinfo=None), time(10, 0))
        self.assertContains(self.client.get(reverse("today")), "09:30")
        self.assertContains(self.client.get(reverse("week")), "09:30")
        self.assertContains(self.client.get(reverse("tasks")), "09:30")
        self.client.post(reverse("task_toggle", args=[task.pk]), {"next": "today"})
        task.refresh_from_db()
        self.assertEqual(task.status, Task.Status.DONE)
        self.assertIsNotNone(task.completed_at)
        self.assertContains(self.client.get(reverse("today")), '<strong class="strike">Write plan</strong>', html=True)

    def test_overdue_task_rolls_to_today_and_preserves_its_time_range(self):
        user = User.objects.create_user(username="taskrollover", password="S3cure-pass-123")
        today = timezone.localdate()
        task = Task.objects.create(
            user=user,
            name="Overdue focus",
            start_time=local_datetime(today - timedelta(days=1), time(9, 30)),
            end_time=local_datetime(today - timedelta(days=1), time(11, 0)),
        )
        self.client.force_login(user)
        response = self.client.get(reverse("today"))
        self.assertContains(response, "Overdue focus")
        task.refresh_from_db()
        self.assertEqual(timezone.localtime(task.start_time), local_datetime(today, time(9, 30)))
        self.assertEqual(timezone.localtime(task.end_time), local_datetime(today, time(11, 0)))

    def test_week_and_today_task_rows_offer_toggle_and_delete(self):
        user = User.objects.create_user(username="dailyactions", password="S3cure-pass-123")
        today = date.today()
        task = Task.objects.create(user=user, name="Plan row", start_time=local_datetime(today))
        self.client.force_login(user)
        week_response = self.client.get(reverse("week"))
        self.assertContains(week_response, reverse("task_toggle", args=[task.pk]))
        self.assertContains(week_response, reverse("task_delete", args=[task.pk]))
        today_response = self.client.get(reverse("today"))
        self.assertContains(today_response, reverse("task_toggle", args=[task.pk]))
        self.assertContains(today_response, reverse("task_delete", args=[task.pk]))
        toggle_response = self.client.post(reverse("task_toggle", args=[task.pk]), {"next": "week"})
        self.assertRedirects(toggle_response, reverse("week"))
        task.refresh_from_db()
        self.assertEqual(task.status, Task.Status.DONE)
        delete_response = self.client.post(reverse("task_delete", args=[task.pk]), {"next": "week"})
        self.assertRedirects(delete_response, reverse("week"))
        self.assertFalse(Task.objects.filter(pk=task.pk).exists())

    def test_task_center_list_has_delete_action_and_keeps_status_filter(self):
        user = User.objects.create_user(username="tasklistdelete", password="S3cure-pass-123")
        task = Task.objects.create(user=user, name="可删除任务", status=Task.Status.DONE)
        self.client.force_login(user)
        page = self.client.get(reverse("tasks") + "?status=done")
        self.assertContains(page, reverse("task_delete", args=[task.pk]))
        self.assertContains(page, "删除")
        response = self.client.post(reverse("task_delete", args=[task.pk]), {"next": "tasks", "status": "done"})
        self.assertRedirects(response, reverse("tasks") + "?status=done")
        self.assertFalse(Task.objects.filter(pk=task.pk).exists())

    def test_add_habit_form_hides_standard_configuration(self):
        user = User.objects.create_user(username="habitform", password="S3cure-pass-123")
        self.client.force_login(user)
        habits_page = self.client.get(reverse("habits"))
        self.assertContains(habits_page, "我的习惯")
        self.assertNotContains(habits_page, "习惯追踪")
        self.assertNotContains(habits_page, "最低标准")
        self.client.post(reverse("habits"), {"name": "Walk", "weekly_goal": 3, "scheduled_time": "07:30", "duration_minutes": 25, "notes": "更有精神，已经坚持一周", "active": "on"})
        habit = Habit.objects.get(user=user, name="Walk")
        self.assertEqual(habit.minimum_standard, "")
        self.assertEqual(habit.extra_standard, "")
        self.assertEqual(habit.scheduled_time.strftime("%H:%M"), "07:30")
        self.assertEqual(habit.duration_minutes, 25)
        self.assertFalse(hasattr(habit, "notes"))

    def test_no_public_registration_endpoint(self):
        response = self.client.get("/accounts/signup/")
        self.assertEqual(response.status_code, 404)

    def test_authenticated_navigation_pages_render(self):
        self.client.force_login(self.user)
        for name in ("today", "week", "weekly_plan_create", "tasks", "projects", "habits", "life_center", "exercise_health", "finance_records", "reviews", "daily_review", "weekly_review", "settings", "domains", "time_planning", "calendar_event_create"):
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_life_center_links_both_local_tools(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("life_center"))
        self.assertContains(response, "仓位计算器")
        self.assertContains(response, "笑杯占扑")
        self.assertContains(response, "BB戒烟室")
        self.assertContains(response, reverse("bb_smoking"))
        self.assertContains(response, "/static/core/tools/cangwei/index.html")
        self.assertContains(response, "/static/core/tools/xiaobei-site/index.html")
        self.assertNotContains(response, ">小工具<")
        self.assertRedirects(self.client.get("/tools/"), reverse("life_center"))

    def test_bb_smoking_requires_login(self):
        self.assertEqual(self.client.get(reverse("bb_smoking")).status_code, 302)
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse("bb_smoking")), "BB戒烟室")

    def test_bb_smoking_state_is_shared_by_account_with_conflict_protection(self):
        url = reverse("bb_smoking_state")
        state = {"version": 1, "plan": {"wake": "08:00", "sleep": "18:00", "limit": 10},
                 "days": {}, "skips": {}, "dayRates": {}, "mainHeadline": "少叭一口",
                 "finance": {"brand": "", "packPrice": 20, "perPack": 20, "item": "", "itemPrice": 0}}
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.user)
        self.assertIsNone(self.client.get(url).json()["state"])
        response = self.client.post(url, json.dumps({"state": state, "revision": 0}), content_type="application/json")
        self.assertEqual(response.json()["revision"], 1)
        state["skips"]["2026-11-19"] = [{"time": 123456789, "amount": 1}]
        response = self.client.post(url, json.dumps({"state": state, "revision": 1}), content_type="application/json")
        self.assertEqual(response.json()["revision"], 2)
        self.assertEqual(self.client.get(url).json()["state"]["skips"], state["skips"])
        self.assertEqual(self.client.post(url, json.dumps({"state": state, "revision": 1}), content_type="application/json").status_code, 409)
        self.client.force_login(self.other)
        self.assertIsNone(self.client.get(url).json()["state"])
        self.assertEqual(SmokingRoomState.objects.count(), 1)

    def test_bb_smoking_state_rejects_bad_input_and_missing_csrf(self):
        url = reverse("bb_smoking_state")
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(url, '{"state":{},"revision":0}', content_type="application/json").status_code, 400)
        protected = Client(enforce_csrf_checks=True)
        protected.force_login(self.user)
        self.assertEqual(protected.post(url, '{}', content_type="application/json").status_code, 403)
        page = protected.get(reverse("bb_smoking"))
        self.assertContains(page, 'name="csrf-token"')
        self.assertContains(page, reverse("bb_smoking_state"))
        self.assertEqual(protected.post(url, '{}', content_type="application/json",
                                        HTTP_X_CSRFTOKEN=protected.cookies["csrftoken"].value).status_code, 400)

class LifeOSWorkflowTests(TestCase):
    def test_dashboard_task_and_habit_toggles_return_ajax_state(self):
        user = User.objects.create_user(username="ajaxdashboard", password="S3cure-pass-123")
        task = Task.objects.create(user=user, name="Ship update", start_time=local_datetime(timezone.localdate()), priority=Task.Priority.TOP)
        habit = Habit.objects.create(user=user, name="Exercise")
        self.client.force_login(user)
        task_response = self.client.post(reverse("task_toggle", args=[task.pk]), {"next": "today"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(task_response.status_code, 200)
        self.assertJSONEqual(task_response.content, {"ok": True, "id": task.pk, "completed": True, "done_count": 1, "task_count": 1})
        habit_response = self.client.post(reverse("habit_log", args=[habit.pk]), {"next": "today"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(habit_response.status_code, 200)
        self.assertJSONEqual(habit_response.content, {"ok": True, "completed": True, "date": date.today().isoformat(), "done_count": 1, "habit_count": 1})

    def test_dashboard_shows_only_active_projects_in_a_short_list(self):
        user = User.objects.create_user(username="dashboardprojects", password="S3cure-pass-123")
        Project.objects.create(user=user, name="Active low", status=Project.Status.DOING, priority=Project.Priority.LOW)
        Project.objects.create(user=user, name="Active top one", status=Project.Status.DOING, priority=Project.Priority.TOP)
        Project.objects.create(user=user, name="Active high", status=Project.Status.DOING, priority=Project.Priority.HIGH)
        Project.objects.create(user=user, name="Active normal", status=Project.Status.DOING, priority=Project.Priority.NORMAL)
        Project.objects.create(user=user, name="Active top two", status=Project.Status.DOING, priority=Project.Priority.TOP)
        Project.objects.create(user=user, name="Paused project", status=Project.Status.PAUSED)
        self.client.force_login(user)
        response = self.client.get(reverse("today"))
        self.assertEqual(len(response.context["ongoing_projects"]), 4)
        self.assertEqual([item.priority for item in response.context["ongoing_projects"]], [Project.Priority.TOP, Project.Priority.TOP, Project.Priority.HIGH, Project.Priority.NORMAL])
        self.assertEqual(response.context["ongoing_projects"][0].name, "Active top two")
        self.assertContains(response, "长期目标")
        self.assertContains(response, reverse("projects"))
        self.assertNotContains(response, "Paused project")

    def test_dashboard_lists_future_and_unscheduled_active_tasks_with_separate_limits(self):
        user = User.objects.create_user(username="upcomingtasks", password="S3cure-pass-123")
        today = timezone.localdate()
        for index in range(6):
            Task.objects.create(user=user, name=f"Future task {index}", start_time=local_datetime(today + timedelta(days=1 + index)))
            Task.objects.create(user=user, name=f"Unscheduled task {index}")
        Task.objects.create(user=user, name="Today task", start_time=local_datetime(today))
        Task.objects.create(user=user, name="Overdue task", start_time=local_datetime(today - timedelta(days=1)))
        Task.objects.create(user=user, name="Completed future task", start_time=local_datetime(today + timedelta(days=2)), status=Task.Status.DONE)
        Task.objects.create(user=user, name="Cancelled future task", start_time=local_datetime(today + timedelta(days=2)), status=Task.Status.CANCELLED)
        for status in (Task.Status.DONE, Task.Status.CANCELLED, Task.Status.PAUSED):
            Task.objects.create(user=user, name=f"Unscheduled {status}", status=status)
        other_user = User.objects.create_user(username="other-upcoming-tasks")
        Task.objects.create(user=other_user, name="Other user's unscheduled task")
        self.client.force_login(user)
        response = self.client.get(reverse("today"))
        upcoming = list(response.context["upcoming_tasks"])
        self.assertEqual(
            [task.name for task in upcoming],
            [f"Future task {index}" for index in range(5)] + [f"Unscheduled task {index}" for index in range(5, 0, -1)],
        )
        self.assertContains(response, "后续任务")
        self.assertContains(response, ">未安排时间</span>", count=5)
        self.assertContains(response, reverse("tasks"))

    def test_dashboard_shows_week_focus_and_weekly_progress(self):
        user = User.objects.create_user(username="weeklyowner", password="S3cure-pass-123")
        today = date.today()
        week_start = today - timedelta(days=today.weekday())
        review = WeeklyReview.objects.create(user=user, week_start=week_start)
        WeeklyFocusTask.objects.create(user=user, weekly_review=review, name="Done task", status=WeeklyFocusTask.Status.DONE)
        WeeklyFocusTask.objects.create(user=user, weekly_review=review, name="Open task")
        self.client.force_login(user)
        response = self.client.get(reverse("today"))
        self.assertContains(response, "本周")
        self.assertContains(response, "1 / 2")

    def test_dashboard_week_plans_are_priority_sorted_and_compact(self):
        user = User.objects.create_user(username="weeklypriority", password="S3cure-pass-123")
        start = timezone.localdate() - timedelta(days=timezone.localdate().weekday())
        review = WeeklyReview.objects.create(user=user, week_start=start)
        names = [
            ("普通计划 A", WeeklyFocusTask.Priority.NORMAL),
            ("低优先计划 A", WeeklyFocusTask.Priority.LOW),
            ("最重要计划 A", WeeklyFocusTask.Priority.TOP),
            ("高优先计划", WeeklyFocusTask.Priority.HIGH),
            ("普通计划 B", WeeklyFocusTask.Priority.NORMAL),
            ("最重要计划 B", WeeklyFocusTask.Priority.TOP),
            ("低优先计划 B", WeeklyFocusTask.Priority.LOW),
        ]
        for name, priority in names:
            WeeklyFocusTask.objects.create(user=user, weekly_review=review, name=name, priority=priority)
        self.client.force_login(user)
        response = self.client.get(reverse("today"))
        self.assertEqual(
            [item.name for item in response.context["week_tasks"]],
            ["最重要计划 A", "最重要计划 B", "高优先计划", "普通计划 A", "普通计划 B"],
        )
        self.assertEqual(response.context["week_task_count"], 7)
        self.assertContains(response, "还有 2 项计划")
        week_response = self.client.get(reverse("week"))
        self.assertEqual(
            [item.name for item in week_response.context["focus_tasks"]],
            ["最重要计划 A", "最重要计划 B", "高优先计划", "普通计划 A", "普通计划 B", "低优先计划 A", "低优先计划 B"],
        )

    def test_dashboard_week_focus_has_completion_toggle(self):
        user = User.objects.create_user(username="dashboardfocus", password="S3cure-pass-123")
        start = date.today() - timedelta(days=date.today().weekday())
        review = WeeklyReview.objects.create(user=user, week_start=start)
        focus = WeeklyFocusTask.objects.create(user=user, weekly_review=review, name="Ship feature")
        self.client.force_login(user)
        response = self.client.get(reverse("today"))
        self.assertContains(response, 'name="action" value="focus_task_toggle"')
        self.assertContains(response, f'name="focus_task_id" value="{focus.pk}"')
        self.client.post(reverse("week"), {"action": "focus_task_toggle", "focus_task_id": focus.pk})
        focus.refresh_from_db()
        self.assertEqual(focus.status, WeeklyFocusTask.Status.DONE)
        self.assertContains(self.client.get(reverse("today")), "1 / 1")

    def test_habit_completion_is_a_simple_daily_toggle(self):
        user = User.objects.create_user(username="habitowner", password="S3cure-pass-123")
        habit = Habit.objects.create(user=user, name="Read")
        self.client.force_login(user)
        response = self.client.get(reverse("today"))
        self.assertNotContains(response, "最低")
        self.assertNotContains(response, "超常")
        self.assertNotContains(response, "今天要做")
        self.client.post(reverse("habit_log", args=[habit.pk]), {"action": "toggle", "next": "today"})
        log = HabitLog.objects.get(user=user, habit=habit)
        self.assertEqual(log.level, HabitLog.Level.NORMAL)
        self.client.post(reverse("habit_log", args=[habit.pk]), {"action": "toggle", "next": "today"})
        self.assertTrue(HabitLog.objects.filter(pk=log.pk, completed=False).exists())

    def test_today_habit_layout_shows_weekday_checkboxes_before_notes(self):
        user = User.objects.create_user(username="todayhabit", password="S3cure-pass-123")
        habit = Habit.objects.create(user=user, name="Gym", scheduled_time="15:00", duration_minutes=60)
        HabitLog.objects.create(user=user, habit=habit, date=date.today(), notes="More energy this week")
        self.client.force_login(user)
        response = self.client.get(reverse("today"))
        html = response.content.decode()
        start = html.index('class="habit-check-card"')
        end = html.index('data-dashboard-item="time_planning"')
        card = html[start:end]
        self.assertLess(card.index("Gym"), card.index("每周 3 次"))
        self.assertLess(card.index("每周 3 次"), card.index("habit-week-grid"))
        for weekday in ("周一", "周二", "周三", "周四", "周五", "周六", "周日"):
            self.assertIn(weekday, card)
        self.assertLess(card.index("habit-week-grid"), card.index("More energy this week"))
        self.assertLess(card.index("habit-note-editor"), card.index("More energy this week"))
        self.assertContains(response, "More energy this week")
        self.assertContains(response, 'name="notes"')

    def test_habit_weekday_toggle_records_only_the_submitted_day(self):
        user = User.objects.create_user(username="habitweekday", password="S3cure-pass-123")
        habit = Habit.objects.create(user=user, name="Guitar")
        self.client.force_login(user)
        selected_day = date.today() - timedelta(days=date.today().weekday())
        response = self.client.post(reverse("habit_log", args=[habit.pk]), {"date": selected_day.isoformat(), "next": "today"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(response.content, {"ok": True, "completed": True, "date": selected_day.isoformat(), "done_count": int(selected_day == date.today()), "habit_count": 1})
        self.assertTrue(HabitLog.objects.get(user=user, habit=habit, date=selected_day).completed)
        future = date.today() + timedelta(days=1)
        response = self.client.post(reverse("habit_log", args=[habit.pk]), {"date": future.isoformat()}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 400)

    def test_habit_tracker_shows_notes_without_daily_checkbox(self):
        user = User.objects.create_user(username="habitnotes", password="S3cure-pass-123")
        habit = Habit.objects.create(user=user, name="Read")
        HabitLog.objects.create(user=user, habit=habit, date=date.today(), notes="读书后更容易入睡")
        self.client.force_login(user)
        response = self.client.get(reverse("habits"))
        self.assertContains(response, "收获与进度")
        self.assertContains(response, "读书后更容易入睡")
        self.assertNotContains(response, "今天要做")
        self.assertNotContains(response, reverse("habit_log", args=[habit.pk]))
        blank = Habit.objects.create(user=user, name="Stretch")
        response = self.client.get(reverse("habits"))
        self.assertContains(response, blank.name)
        self.assertContains(response, "Stretch")

    def test_habit_note_is_editable_on_dashboard_and_scoped_to_each_day(self):
        user = User.objects.create_user(username="dailyhabitnote", password="S3cure-pass-123")
        habit = Habit.objects.create(user=user, name="Read")
        today = date.today()
        self.client.force_login(user)
        response = self.client.post(reverse("habit_daily_note", args=[habit.pk]), {"notes": "上午记录"})
        self.assertRedirects(response, reverse("today"))
        log = HabitLog.objects.get(user=user, habit=habit, date=today)
        log_id = log.pk
        response = self.client.post(reverse("habit_daily_note", args=[habit.pk]), {"notes": "晚上更新后的最终记录"})
        self.assertRedirects(response, reverse("today"))
        log.refresh_from_db()
        self.assertEqual(log.pk, log_id)
        self.assertEqual(log.notes, "晚上更新后的最终记录")
        self.assertEqual(HabitLog.objects.filter(user=user, habit=habit, date=today).count(), 1)
        self.assertFalse(log.completed)
        self.assertContains(self.client.get(reverse("today")), "晚上更新后的最终记录")
        history = self.client.get(reverse("habits"))
        self.assertEqual(len(history.context["logs"]), 0)
        self.assertContains(history, "每日记录")
        self.assertNotContains(history, "habit-day-record")
        self.client.post(reverse("habit_log", args=[habit.pk]), {"date": today.isoformat()})
        history = self.client.get(reverse("habits"))
        self.assertContains(history, "晚上更新后的最终记录")
        self.assertContains(history, "已完成")
        self.assertContains(history, "habit-day-record")
        HabitLog.objects.create(user=user, habit=habit, date=today + timedelta(days=1), completed=False)
        from django.utils import timezone
        from unittest.mock import patch
        with patch("core.views.timezone.localdate", return_value=today + timedelta(days=1)):
            next_day = self.client.get(reverse("today"))
        self.assertNotContains(next_day, "晚上更新后的最终记录")
        self.assertContains(self.client.get(reverse("habits")), "晚上更新后的最终记录")

    def test_dashboard_habit_note_ajax_saves_without_redirect(self):
        user = User.objects.create_user(username="ajaxhabit", password="S3cure-pass-123")
        habit = Habit.objects.create(user=user, name="Read")
        self.client.force_login(user)
        response = self.client.post(reverse("habit_daily_note", args=[habit.pk]), {"notes": "当前页不跳动"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"ok": True, "notes": "当前页不跳动"})
        self.assertEqual(HabitLog.objects.get(user=user, habit=habit).notes, "当前页不跳动")

    def test_review_textareas_are_larger_and_have_individual_resize_keys(self):
        user = User.objects.create_user(username="reviewresize", password="S3cure-pass-123")
        self.client.force_login(user)
        daily = self.client.get(reverse("daily_review"))
        for key in ("daily-completed", "daily-problem", "daily-next_step"):
            self.assertContains(daily, f'data-review-size="{key}"')
        weekly = self.client.get(reverse("weekly_review"))
        for key in ("weekly-wins", "weekly-habit_summary", "weekly-project_progress", "weekly-reflection", "weekly-next_week"):
            self.assertContains(weekly, f'data-review-size="{key}"')

    def test_weekly_review_shows_habit_counts_and_notes(self):
        user = User.objects.create_user(username="weeklyhabits", password="S3cure-pass-123")
        habit = Habit.objects.create(user=user, name="Gym", weekly_goal=3)
        start = date.today() - timedelta(days=date.today().weekday())
        HabitLog.objects.create(user=user, habit=habit, date=start, completed=True, notes="周一训练，状态不错")
        HabitLog.objects.create(user=user, habit=habit, date=start + timedelta(days=1), completed=True, notes="周二继续坚持")
        self.client.force_login(user)
        response = self.client.get(reverse("weekly_review") + f"?week={start.isoformat()}")
        self.assertContains(response, "填入兴趣打卡")
        self.assertContains(response, "周一训练，状态不错")
        self.assertContains(response, "周二继续坚持")
        self.assertNotContains(response, "本周习惯记录")
        self.assertNotContains(response, "每日收获与进度")

    def test_weekly_review_prefills_five_sections_from_weekly_data(self):
        user = User.objects.create_user(username="weeklyprefill", password="S3cure-pass-123")
        today = timezone.localdate()
        start = today - timedelta(days=today.weekday())
        next_start = start + timedelta(days=7)
        target = Project.objects.create(user=user, name="学习网站开发", status=Project.Status.DOING)
        habit = Habit.objects.create(user=user, name="健身")
        HabitLog.objects.create(user=user, habit=habit, date=start, completed=True, notes="完成力量训练")
        WeeklyReview.objects.create(user=user, week_start=start)
        plan_start = timezone.make_aware(datetime.combine(start + timedelta(days=2), time(9, 0)))
        plan = WeeklyFocusTask.objects.create(user=user, weekly_review=WeeklyReview.objects.get(user=user, week_start=start), project=target, name="完成页面原型", start_time=plan_start)
        Task.objects.create(user=user, name="1. 发布第一版\n2. 验证页面", start_time=local_datetime(start), status=Task.Status.DONE, completed_at=local_datetime(today), project=target, weekly_plan=plan)
        Task.objects.create(user=user, name="下周整理文档", start_time=local_datetime(next_start + timedelta(days=1)), status=Task.Status.DOING)
        CalendarEvent.objects.create(user=user, title="下周复诊", event_date=next_start + timedelta(days=2), notes="带检查报告")
        self.client.force_login(user)

        response = self.client.get(reverse("weekly_review") + f"?week={start.isoformat()}")
        self.assertContains(response, "本周任务完成情况")
        self.assertContains(response, "本周兴趣执行情况")
        self.assertContains(response, "长期目标进度")
        self.assertContains(response, "本周反思")
        self.assertContains(response, "下周任务")
        self.assertContains(response, f"<div>{today:%m月%d日} · 任务：\n1. 发布第一版\n2. 验证页面</div>")
        self.assertContains(response, "<div>任务：\n1. 发布第一版\n2. 验证页面（已完成）</div>")
        self.assertContains(response, "健身（备注：完成力量训练）")
        self.assertContains(response, "长期目标：学习网站开发")
        self.assertContains(response, "周计划：完成页面原型")
        self.assertContains(response, "下周整理文档")
        self.assertContains(response, "下周复诊（带检查报告）")
        self.assertNotContains(response, "本周习惯记录")

        response = self.client.post(reverse("weekly_review") + f"?week={start.isoformat()}", {
            "wins": "本周任务：发布第一版",
            "habit_summary": "本周兴趣：健身",
            "project_progress": "学习网站开发：完成页面原型",
            "reflection": "下次需要提前拆分任务",
            "next_week": "下周安排：复诊",
        })
        self.assertRedirects(response, reverse("reviews"))
        saved = WeeklyReview.objects.get(user=user, week_start=start)
        self.assertEqual(saved.reflection, "下次需要提前拆分任务")

    def test_life_center_has_health_and_finance_entries(self):
        user = User.objects.create_user(username="lifecenter", password="S3cure-pass-123")
        self.client.force_login(user)
        response = self.client.get(reverse("life_center"))
        self.assertContains(response, "运动健康")
        self.assertContains(response, reverse("exercise_health"))
        self.assertContains(response, "财务记录")
        self.assertContains(response, reverse("finance_records"))
        self.assertContains(self.client.get(reverse("finance_records")), "新增资金记录")

    def test_finance_records_are_private_and_support_create_edit_delete(self):
        user = User.objects.create_user(username="financeowner", password="S3cure-pass-123")
        other = User.objects.create_user(username="financeother", password="S3cure-pass-456")
        self.client.force_login(user)
        today = timezone.localdate()
        response = self.client.post(reverse("finance_records"), {
            "kind": "debt", "date": today.isoformat(), "creditor": "测试债主",
            "amount": "12345", "interest_rate": "8", "due_date": "", "notes": "分期还款",
        })
        self.assertRedirects(response, reverse("finance_records") + "#debts")
        debt = FinanceDebt.objects.get(user=user, creditor="测试债主")
        self.assertEqual(debt.amount, 12345)
        edit_url = reverse("finance_record_edit", args=["debt", debt.pk])
        self.assertEqual(self.client.get(edit_url).status_code, 200)
        response = self.client.post(edit_url, {
            "date": today.isoformat(), "creditor": "修改后的债主", "amount": "23456",
            "interest_rate": "5", "due_date": "", "notes": "已修改",
        })
        self.assertRedirects(response, reverse("finance_records") + "#debts")
        debt.refresh_from_db()
        self.assertEqual(debt.creditor, "修改后的债主")
        self.assertEqual(debt.amount, 23456)
        self.assertEqual(self.client.get(reverse("finance_record_edit", args=["debt", 999999])).status_code, 404)
        self.assertEqual(FinanceDebt.objects.filter(user=other).count(), 0)
        self.client.force_login(other)
        self.assertEqual(self.client.get(edit_url).status_code, 404)
        self.client.force_login(user)
        response = self.client.post(reverse("finance_record_delete", args=["debt", debt.pk]))
        self.assertRedirects(response, reverse("finance_records") + "#debts")
        self.assertFalse(FinanceDebt.objects.filter(pk=debt.pk).exists())

    def test_finance_overview_calculates_totals_and_renders_all_ledgers(self):
        user = User.objects.create_user(username="financeoverview", password="S3cure-pass-123")
        today = timezone.localdate()
        balance = FinanceBalanceSnapshot.objects.create(user=user, date=today, industrial_bank=1000, construction_bank=2000)
        FinanceDebt.objects.create(user=user, date=today, creditor="银行", amount=500)
        FinanceIncome.objects.create(user=user, date=today, game=10)
        FinanceMonthlyExpense.objects.create(user=user, month=today.replace(day=1), dining=30)
        networth = FinanceNetWorth.objects.create(user=user, date=today)
        self.client.force_login(user)
        response = self.client.get(reverse("finance_records"))
        self.assertEqual(response.context["assets_total"], 3000)
        self.assertEqual(response.context["debt_total"], 500)
        self.assertEqual(response.context["net_worth"], 2500)
        self.assertEqual(networth.funds, 3000)
        self.assertEqual(networth.debts, 500)
        self.assertEqual(networth.net_worth, 2500)
        self.assertEqual(response.context["income_total"], 10)
        for text in ("资金", "负债", "收入", "月开销", "净资产", "横向对比图"):
            if text == "横向对比图":
                self.assertContains(response, "finance-chart")
            else:
                self.assertContains(response, text)

        balance.stocks = 2500
        balance.save()
        networth.refresh_from_db()
        self.assertEqual(networth.funds, 5500)
        self.assertEqual(networth.net_worth, 5000)

    def test_finance_net_worth_shows_latest_balance_and_debt_without_manual_entry(self):
        user = User.objects.create_user(username="latestfinance", password="S3cure-pass-123")
        FinanceBalanceSnapshot.objects.create(user=user, date=date(2026, 10, 14), industrial_bank=108963)
        FinanceNetWorth.objects.create(user=user, date=date(2026, 10, 14))
        FinanceBalanceSnapshot.objects.create(user=user, date=date(2026, 11, 18), industrial_bank=105199)
        for amount in (79405, 13000, 140000):
            FinanceDebt.objects.create(user=user, date=date(2026, 11, 18), creditor=f"债主 {amount}", amount=amount)
        self.client.force_login(user)
        response = self.client.get(reverse("finance_records"))
        self.assertEqual(response.context["assets_total"], 105199)
        self.assertEqual(response.context["debt_total"], 232405)
        self.assertEqual(response.context["net_worth"], -127206)
        current = response.context["networth_records"][0]
        self.assertEqual(current["date"], date(2026, 11, 18))
        self.assertEqual(current["funds"], 105199)
        self.assertEqual(current["debts"], 232405)
        self.assertEqual(current["net_worth"], -127206)
        self.assertContains(response, "最新数据自动计算")
        self.assertEqual(FinanceNetWorth.objects.filter(user=user).count(), 1)

    def test_health_overview_rings_use_meal_and_training_rules(self):
        user = User.objects.create_user(username="healthrings", password="S3cure-pass-123")
        self.client.force_login(user)
        response = self.client.get(reverse("exercise_health"))
        self.assertEqual(response.context["meal_ring_percent"], 0)
        self.assertEqual(response.context["training_ring_percent"], 0)
        self.assertContains(response, 'style="--ring-progress:0%"')

        today = timezone.localdate()
        for number in range(1, 6):
            MealEntry.objects.create(user=user, date=today, meal_number=number, food=f"餐{number}")
        ExerciseLog.objects.create(user=user, date=today, notes="训练一次")
        response = self.client.get(reverse("exercise_health"))
        self.assertEqual(response.context["meal_total"], 5)
        self.assertEqual(response.context["meal_ring_percent"], 100)
        self.assertEqual(response.context["training_total"], 1)
        self.assertEqual(response.context["training_ring_percent"], 100)

    def test_daily_meal_slots_save_time_add_extra_meals_and_remain_user_scoped(self):
        user = User.objects.create_user(username="healthmeals", password="S3cure-pass-123")
        other = User.objects.create_user(username="healthmealsother", password="S3cure-pass-456")
        today = timezone.localdate()
        foreign_meal = MealEntry.objects.create(user=other, date=today, meal_number=1, meal_time=time(7, 0), food="私密早餐")
        self.client.force_login(user)
        page = self.client.get(reverse("exercise_health"))
        self.assertEqual(len(page.context["meal_rows"]), 0)
        self.assertNotContains(page, 'class="meal-entry"')
        added = self.client.post(reverse("exercise_health"), {"action": "add_meal", "meal_count": "0"})
        self.assertIn("meal_count=1", added.url)
        self.assertEqual(len(self.client.get(added.url).context["meal_rows"]), 1)
        self.assertNotContains(page, "私密早餐")

        url = reverse("exercise_health")
        response = self.client.post(url, {"action": "save_meal", "meal_number": "1", "meal_count": "3", "meal_time": "08:10", "food": "燕麦和鸡蛋"})
        self.assertEqual(response.status_code, 302)
        entry = MealEntry.objects.get(user=user, date=today, meal_number=1)
        self.assertEqual(entry.meal_time, time(8, 10))
        self.assertEqual(entry.food, "燕麦和鸡蛋")
        self.client.post(url, {"action": "save_meal", "meal_number": "1", "meal_count": "3", "meal_time": "08:30", "food": "牛奶和面包"})
        self.assertEqual(MealEntry.objects.filter(user=user, date=today, meal_number=1).count(), 1)
        entry.refresh_from_db()
        self.assertEqual(entry.meal_time, time(8, 30))
        self.assertEqual(entry.food, "牛奶和面包")

        response = self.client.post(url, {"action": "add_meal", "meal_count": "1"})
        self.assertIn("meal_count=2", response.url)
        page = self.client.get(response.url)
        self.assertEqual(len(page.context["meal_rows"]), 2)
        self.assertContains(page, "第2餐")
        response = self.client.post(response.url.split("#")[0], {"action": "add_meal", "meal_count": "2"})
        self.assertIn("meal_count=3", response.url)
        self.client.post(response.url.split("#")[0], {"action": "save_meal", "meal_number": "3", "meal_count": "3", "meal_time": "19:00", "food": "米饭和蔬菜"})
        self.assertTrue(MealEntry.objects.filter(user=user, date=today, meal_number=3, meal_time=time(19), food="米饭和蔬菜").exists())
        self.assertContains(page, "现在")
        self.assertTrue(MealEntry.objects.filter(pk=foreign_meal.pk, user=other).exists())

        response = self.client.post(url, {"action": "delete_meal", "date": today.isoformat(), "meal_number": "1", "meal_count": "3"})
        self.assertIn("meal_count=2", response.url)
        shifted = MealEntry.objects.get(user=user, date=today, meal_number=2)
        self.assertEqual(shifted.food, "米饭和蔬菜")

    def test_health_exercise_categories_are_custom_and_daily_logs_are_private(self):
        user = User.objects.create_user(username="healthworkout", password="S3cure-pass-123")
        other = User.objects.create_user(username="healthworkoutother", password="S3cure-pass-456")
        today = timezone.localdate()
        foreign_category = ExerciseCategory.objects.create(user=other, kind=ExerciseCategory.Kind.AEROBIC, name="私人项目")
        self.client.force_login(user)
        page = self.client.get(reverse("exercise_health"))
        self.assertEqual(page.context["aerobic_categories"].count(), 0)
        self.assertEqual(page.context["anaerobic_categories"].count(), 0)
        self.assertEqual(len(page.context["meal_rows"]), 0)
        self.assertIn(("aerobic", "有氧"), page.context["exercise_form"].fields["kind"].choices)
        self.assertNotContains(page, "私人项目")

        self.client.post(reverse("exercise_health"), {"action": "add_category", "kind": "aerobic", "name": "自行车"})
        self.client.post(reverse("exercise_health"), {"action": "add_category", "kind": "anaerobic", "name": "杠铃"})
        aerobic = ExerciseCategory.objects.get(user=user, kind=ExerciseCategory.Kind.AEROBIC, name="自行车")
        anaerobic = ExerciseCategory.objects.get(user=user, kind=ExerciseCategory.Kind.ANAEROBIC, name="杠铃")
        self.client.post(reverse("exercise_health"), {"action": "add_exercise", "kind": "aerobic", "category": str(aerobic.pk), "notes": "骑了30分钟自行车"})
        log = ExerciseLog.objects.get(user=user, date=today, category=aerobic)
        self.assertEqual(log.notes, "骑了30分钟自行车")
        response = self.client.get(reverse("exercise_health"))
        self.assertContains(response, "有氧")
        self.assertContains(response, "自行车")
        self.assertContains(response, "骑了30分钟自行车")

        self.assertContains(response, "杠铃")

        response = self.client.post(reverse("exercise_health"), {"action": "add_custom_type", "name": "HIIT"})
        self.assertIn("manage_categories=1", response.url)
        self.assertNotIn("#", response.url)
        custom_type = CustomExerciseType.objects.get(user=user, name="HIIT")
        page = self.client.get(response.url)
        self.assertContains(page, 'id="exercise-categories" open')
        self.assertContains(page, "自定义运动大类（前往创建）")
        self.assertContains(page, f"custom:{custom_type.pk}")
        self.assertContains(page, "创建运动大类")
        response = self.client.post(reverse("exercise_health"), {"action": "add_category", "kind": "custom", "custom_type": str(custom_type.pk), "name": "全身"})
        self.assertIn("manage_categories=1", response.url)
        self.assertNotIn("#", response.url)
        custom = ExerciseCategory.objects.get(user=user, kind=ExerciseCategory.Kind.CUSTOM, custom_type=custom_type, name="全身")
        self.client.post(reverse("exercise_health"), {"action": "add_exercise", "kind": f"custom:{custom_type.pk}", "category": str(custom.pk), "notes": "高强度间歇训练20分钟"})
        self.assertTrue(ExerciseLog.objects.filter(user=user, date=today, category=custom, notes="高强度间歇训练20分钟").exists())

        response = self.client.post(reverse("exercise_health"), {"action": "add_exercise", "kind": "aerobic", "category": str(foreign_category.pk), "notes": "不应保存"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(ExerciseLog.objects.filter(user=user, notes="不应保存").exists())

        response = self.client.post(reverse("exercise_health"), {"action": "add_exercise", "kind": "anaerobic", "category": str(aerobic.pk), "notes": "不匹配"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(ExerciseLog.objects.filter(user=user, notes="不匹配").exists())

    def test_exercise_calendar_marks_recorded_days_and_opens_daily_details(self):
        user = User.objects.create_user(username="exercisehistory", password="S3cure-pass-123")
        other = User.objects.create_user(username="exercisehistoryother", password="S3cure-pass-456")
        for day, note in ((5, "跑步 20 分钟"), (5, "拉伸 10 分钟"), (17, "骑车 30 分钟")):
            ExerciseLog.objects.create(user=user, date=date(2026, 11, day), category_name_snapshot="运动", notes=note)
        ExerciseLog.objects.create(user=other, date=date(2026, 11, 18), category_name_snapshot="私人运动", notes="私人记录")
        self.client.force_login(user)
        url = reverse("exercise_health")
        response = self.client.get(url, {"date": "2026-11-17"})
        self.assertEqual(response.context["exercise_month_days"], 2)
        self.assertEqual(response.context["exercise_month_sessions"], 3)
        self.assertContains(response, "2026年11月5日，2条运动记录")
        self.assertContains(response, "骑车 30 分钟")
        self.assertNotContains(response, "私人记录")
        older = self.client.get(url, {"date": "2026-11-05"})
        self.assertContains(older, "跑步 20 分钟")
        self.assertContains(older, "拉伸 10 分钟")
        december = self.client.get(url, {"date": "2026-11-05", "exercise_month": "2026-12"})
        self.assertEqual(december.context["exercise_month_sessions"], 0)
        self.assertEqual(december.context["selected_day"], date(2026, 11, 5))

    def test_health_categories_can_be_deleted_while_historical_logs_are_kept(self):
        user = User.objects.create_user(username="healthdelete", password="S3cure-pass-123")
        other = User.objects.create_user(username="healthdeleteother", password="S3cure-pass-456")
        self.client.force_login(user)
        self.client.post(reverse("exercise_health"), {"action": "add_category", "kind": "aerobic", "name": "跑步"})
        aerobic_category = ExerciseCategory.objects.get(user=user, kind=ExerciseCategory.Kind.AEROBIC, name="跑步")
        aerobic_log = ExerciseLog.objects.create(user=user, date=timezone.localdate(), category=aerobic_category, notes="慢跑5公里")
        self.client.post(reverse("exercise_health"), {"action": "add_custom_type", "name": "HIIT"})
        custom_type = CustomExerciseType.objects.get(user=user, name="HIIT")
        self.client.post(reverse("exercise_health"), {"action": "add_category", "kind": "custom", "custom_type": str(custom_type.pk), "name": "全身"})
        custom_category = ExerciseCategory.objects.get(user=user, custom_type=custom_type, name="全身")
        custom_log = ExerciseLog.objects.create(user=user, date=timezone.localdate(), category=custom_category, notes="间歇训练")

        response = self.client.post(reverse("exercise_health"), {"action": "delete_category", "category_id": aerobic_category.pk})
        self.assertIn("manage_categories=1", response.url)
        aerobic_log.refresh_from_db()
        self.assertIsNone(aerobic_log.category_id)
        self.assertEqual(aerobic_log.category_name_snapshot, "跑步")
        self.assertEqual(aerobic_log.category_type_snapshot, "有氧")

        response = self.client.post(reverse("exercise_health"), {"action": "delete_custom_type", "custom_type_id": custom_type.pk})
        self.assertIn("manage_categories=1", response.url)
        custom_log.refresh_from_db()
        self.assertIsNone(custom_log.category_id)
        self.assertEqual(custom_log.category_name_snapshot, "全身")
        self.assertEqual(custom_log.category_type_snapshot, "HIIT")
        self.assertFalse(CustomExerciseType.objects.filter(pk=custom_type.pk).exists())
        self.assertFalse(ExerciseCategory.objects.filter(pk=custom_category.pk).exists())

        foreign_type = CustomExerciseType.objects.create(user=other, name="Foreign")
        response = self.client.post(reverse("exercise_health"), {"action": "delete_custom_type", "custom_type_id": foreign_type.pk})
        self.assertEqual(response.status_code, 404)

    def test_week_page_queries_past_completed_plans_and_future_tasks(self):
        user = User.objects.create_user(username="weekquery", password="S3cure-pass-123")
        self.client.force_login(user)
        today = timezone.localdate()
        current_week = today - timedelta(days=today.weekday())
        past_review = WeeklyReview.objects.create(user=user, week_start=current_week - timedelta(days=7))
        WeeklyReview.objects.create(user=user, week_start=current_week + timedelta(days=7))
        past_plan = WeeklyFocusTask.objects.create(user=user, weekly_review=past_review, name="过去的周计划", status=WeeklyFocusTask.Status.DONE)
        WeeklyFocusTask.objects.create(user=user, weekly_review=past_review, name="过去待完成计划")
        Task.objects.create(user=user, name="未来进行中任务", status=Task.Status.DOING, start_time=local_datetime(today + timedelta(days=3)))
        Task.objects.create(user=user, name="已完成的旧任务", status=Task.Status.DONE, start_time=local_datetime(today - timedelta(days=3)))

        response = self.client.get(reverse("week"), {"plan_status": "done", "plan_period": "past", "task_status": "doing", "task_period": "future"})
        self.assertEqual(list(response.context["query_focus_tasks"]), [past_plan])
        self.assertEqual([task.name for task in response.context["query_tasks"]], ["未来进行中任务"])
        self.assertEqual(response.context["query_focus_count"], 1)
        self.assertEqual(response.context["query_task_count"], 1)
        self.assertContains(response, "查询到 1 条", count=2)

    def test_project_page_filters_goal_status_and_past_or_future_dates(self):
        user = User.objects.create_user(username="goalquery", password="S3cure-pass-123")
        self.client.force_login(user)
        today = timezone.localdate()
        past_goal = Project.objects.create(user=user, name="过去目标", status=Project.Status.DOING, target_date=local_datetime(today - timedelta(days=4)))
        Project.objects.create(user=user, name="未来目标", status=Project.Status.DOING, target_date=local_datetime(today + timedelta(days=4)))
        Project.objects.create(user=user, name="已完成目标", status=Project.Status.DONE, target_date=local_datetime(today + timedelta(days=4)))

        response = self.client.get(reverse("projects"), {"status": "doing", "period": "past"})
        self.assertEqual(response.context["items"], [past_goal])

    def test_project_list_orders_highest_priority_first(self):
        user = User.objects.create_user(username="goalpriorityorder", password="S3cure-pass-123")
        low = Project.objects.create(user=user, name="低优先目标", priority=Project.Priority.LOW)
        normal = Project.objects.create(user=user, name="普通目标", priority=Project.Priority.NORMAL)
        high = Project.objects.create(user=user, name="高优先目标", priority=Project.Priority.HIGH)
        top = Project.objects.create(user=user, name="最重要目标", priority=Project.Priority.TOP)
        self.client.force_login(user)
        response = self.client.get(reverse("projects"))
        self.assertEqual(list(response.context["items"]), [top, high, normal, low])

    def test_time_planning_queries_completed_and_future_calendar_events(self):
        user = User.objects.create_user(username="eventquery", password="S3cure-pass-123")
        self.client.force_login(user)
        today = timezone.localdate()
        future_event = CalendarEvent.objects.create(user=user, title="未来已完成事件", event_date=today + timedelta(days=2), status=CalendarEvent.Status.DONE)
        CalendarEvent.objects.create(user=user, title="过去未完成事件", event_date=today - timedelta(days=2), status=CalendarEvent.Status.DOING)

        response = self.client.get(reverse("time_planning"), {"event_status": "done", "event_period": "future"})
        self.assertEqual(list(response.context["query_events"]), [future_event])

    def test_priority_filters_work_for_goals_events_week_plans_and_scheduled_tasks(self):
        user = User.objects.create_user(username="priorityquery", password="S3cure-pass-123")
        self.client.force_login(user)
        today = timezone.localdate()
        goal = Project.objects.create(user=user, name="高优先目标", priority=Project.Priority.HIGH)
        Project.objects.create(user=user, name="普通目标", priority=Project.Priority.NORMAL)
        self.assertEqual(self.client.get(reverse("projects"), {"priority": "high"}).context["items"], [goal])

        high_event = CalendarEvent.objects.create(user=user, title="高优先事件", event_date=today, priority=Task.Priority.HIGH)
        CalendarEvent.objects.create(user=user, title="普通事件", event_date=today, priority=Task.Priority.NORMAL)
        self.assertEqual(list(self.client.get(reverse("time_planning"), {"event_priority": "high"}).context["query_events"]), [high_event])

        review = WeeklyReview.objects.create(user=user, week_start=today - timedelta(days=today.weekday()))
        high_plan = WeeklyFocusTask.objects.create(user=user, weekly_review=review, name="高优先周计划", priority=WeeklyFocusTask.Priority.HIGH)
        WeeklyFocusTask.objects.create(user=user, weekly_review=review, name="普通周计划", priority=WeeklyFocusTask.Priority.NORMAL)
        self.assertEqual(list(self.client.get(reverse("week"), {"plan_priority": "high"}).context["query_focus_tasks"]), [high_plan])

        high_task = Task.objects.create(user=user, name="高优先日程任务", priority=Task.Priority.HIGH, start_time=local_datetime(today))
        Task.objects.create(user=user, name="普通日程任务", priority=Task.Priority.NORMAL, start_time=local_datetime(today))
        self.assertEqual(list(self.client.get(reverse("week"), {"task_priority": "high"}).context["query_tasks"]), [high_task])

    def test_task_query_includes_tasks_without_start_time(self):
        user = User.objects.create_user(username="undatedquery", password="S3cure-pass-123")
        self.client.force_login(user)
        undated_task = Task.objects.create(user=user, name="无开始时间任务", priority=Task.Priority.HIGH, status=Task.Status.PAUSED)

        all_tasks = self.client.get(reverse("week"), {"task_status": "paused", "task_priority": "high"})
        self.assertEqual(list(all_tasks.context["query_tasks"]), [undated_task])
        undated_only = self.client.get(reverse("week"), {"task_period": "undated"})
        self.assertEqual(list(undated_only.context["query_tasks"]), [undated_task])

    def test_calendar_event_priority_is_saved_and_marked_in_calendar_and_dashboard(self):
        user = User.objects.create_user(username="eventpriority", password="S3cure-pass-123")
        self.client.force_login(user)
        today = timezone.localdate()
        response = self.client.post(reverse("calendar_event_create"), {
            "title": "重要预约", "event_date": today.isoformat(), "start_time": "14:30",
            "priority": Task.Priority.TOP, "notes": "记得提前出发",
        })
        self.assertEqual(response.status_code, 302)
        event = CalendarEvent.objects.get(user=user, title="重要预约")
        self.assertEqual(event.priority, Task.Priority.TOP)
        page = self.client.get(reverse("time_planning"))
        self.assertContains(page, "event-priority-mark priority-top")
        self.assertContains(page, "最重要")
        dashboard = self.client.get(reverse("today"))
        self.assertContains(dashboard, "priority-top")

        response = self.client.post(reverse("calendar_event_edit", args=[event.pk]), {
            "title": "重要预约", "event_date": today.isoformat(), "start_time": "14:30",
            "priority": Task.Priority.LOW, "notes": "已调整优先级",
        })
        self.assertEqual(response.status_code, 302)
        event.refresh_from_db()
        self.assertEqual(event.priority, Task.Priority.LOW)

    def test_theme_setting_persists_and_is_applied(self):
        user = User.objects.create_user(username="themeowner", password="S3cure-pass-123")
        self.client.force_login(user)
        response = self.client.post(reverse("settings"), {"action": "theme", "theme": "light"})
        self.assertRedirects(response, reverse("settings"))
        self.assertEqual(UserSetting.objects.get(user=user).theme, UserSetting.Theme.LIGHT)
        self.assertContains(self.client.get(reverse("today")), 'data-theme="light"')

    def test_navigation_and_dashboard_orders_are_saved_per_user(self):
        user = User.objects.create_user(username="layoutowner", password="S3cure-pass-123")
        self.client.force_login(user)
        response = self.client.post(reverse("settings"), {
            "action": "layout",
            "navigation_order": "tools,today,tools,invalid",
            "dashboard_order": "time_planning,stats",
            "dashboard_visible": ["weekly", "tasks"],
        })
        self.assertRedirects(response, reverse("settings"))
        setting = UserSetting.objects.get(user=user)
        self.assertEqual(setting.navigation_order.split(",")[0], "today")
        self.assertNotIn("tools", setting.navigation_order.split(","))
        self.assertEqual(setting.dashboard_order.split(",")[:2], ["time_planning", "stats"])
        self.assertEqual(setting.dashboard_visible, "weekly,tasks")
        home = self.client.get(reverse("today"))
        self.assertContains(home, 'data-dashboard-order="time_planning,stats,weekly,priority,tasks,upcoming_tasks,projects,fat_loss,habits,reminders,blackboard"')
        self.assertContains(home, 'data-dashboard-visible="weekly,tasks"')
        settings = self.client.get(reverse("settings"))
        self.assertContains(settings, 'data-sortable-list="navigation_order"')
        self.assertNotContains(settings, 'data-sortable-list="tool_order"')
        self.assertNotContains(settings, "小工具顺序")

    def test_project_keeps_long_term_outcome_in_one_management_flow(self):
        user = User.objects.create_user(username="projectowner", password="S3cure-pass-123")
        self.client.force_login(user)
        response = self.client.get(reverse("projects"))
        self.assertContains(response, "长期目标")
        self.assertContains(response, "新建长期目标")
        self.assertContains(response, "目标成果")
        self.assertContains(response, 'type="datetime-local" name="start_date"')
        self.assertContains(response, 'type="datetime-local" name="target_date"')
        self.assertNotContains(response, "关联目标")
        response = self.client.post(reverse("projects"), {"name": "Project", "domain": "", "description": "", "desired_outcome": "达到长期成果", "start_date": "", "target_date": "", "status": "doing", "stage_goals": "", "notes": ""})
        self.assertEqual(response.status_code, 302)
        project = Project.objects.get(user=user, name="Project")
        self.assertEqual(project.desired_outcome, "达到长期成果")
        self.assertEqual(self.client.get("/goals/").status_code, 404)

    def test_actionable_models_share_the_same_four_statuses(self):
        expected = [("doing", "进行中"), ("done", "已完成"), ("cancelled", "已取消"), ("paused", "暂停")]
        self.assertEqual(list(Task.Status.choices), expected)
        self.assertEqual(list(Project.Status.choices), expected)
        self.assertEqual(list(WeeklyFocusTask.Status.choices), expected)
        self.assertEqual(list(CalendarEvent.Status.choices), expected)

        user = User.objects.create_user(username="sharedstatus", password="S3cure-pass-123")
        self.client.force_login(user)
        self.assertContains(self.client.get(reverse("tasks")), 'value="paused"')
        self.assertNotContains(self.client.get(reverse("tasks")), 'value="todo"')
        self.assertContains(self.client.get(reverse("weekly_plan_create")), 'name="status"')
        self.assertContains(self.client.get(reverse("weekly_plan_create")), 'name="priority"')
        self.assertContains(self.client.get(reverse("calendar_event_create")), 'name="status"')
        self.assertContains(self.client.get(reverse("projects")), 'value="paused"')

        self.client.post(reverse("weekly_plan_create"), {
            "name": "暂停的周计划", "project": "", "start_time": "", "end_time": "",
            "arrangement": "", "priority": "high", "status": "paused",
        })
        weekly_plan = WeeklyFocusTask.objects.get(user=user, name="暂停的周计划")
        self.assertEqual(weekly_plan.priority, WeeklyFocusTask.Priority.HIGH)
        self.assertEqual(weekly_plan.status, WeeklyFocusTask.Status.PAUSED)

    def test_project_edit_keeps_unchanged_dates_and_saves_changed_dates(self):
        user = User.objects.create_user(username="projectdates", password="S3cure-pass-123")
        start_date = local_datetime(date(2026, 10, 1))
        target_date = local_datetime(date(2027, 3, 1))
        project = Project.objects.create(user=user, name="长期目标", start_date=start_date, target_date=target_date, notes="旧备注")
        self.client.force_login(user)
        response = self.client.post(reverse("project_edit", args=[project.pk]), {
            "name": project.name,
            "domain": "",
            "description": project.description,
            "desired_outcome": project.desired_outcome,
            # The browser submits the unchanged values while only editing notes.
            "start_date": "2026-10-01T00:00",
            "target_date": "2027-03-01T00:00",
            "status": project.status,
            "stage_goals": project.stage_goals,
            "notes": "补充了一条备注",
        })
        self.assertRedirects(response, reverse("projects"))
        project.refresh_from_db()
        self.assertEqual(project.start_date, start_date)
        self.assertEqual(project.target_date, target_date)
        self.assertEqual(project.notes, "补充了一条备注")

        response = self.client.get(reverse("project_edit", args=[project.pk]))
        self.assertNotContains(response, "本次修改开始日期和目标日期")
        self.assertContains(response, 'type="datetime-local" name="start_date" value="2026-10-01T00:00" class="input"')
        response = self.client.post(reverse("project_edit", args=[project.pk]), {
            "name": project.name,
            "domain": "",
            "description": project.description,
            "desired_outcome": project.desired_outcome,
            "start_date": "2026-10-15T12:30",
            "target_date": "2027-04-15T16:45",
            "status": project.status,
            "stage_goals": project.stage_goals,
            "notes": project.notes,
        })
        self.assertRedirects(response, reverse("projects"))
        project.refresh_from_db()
        self.assertEqual(timezone.localtime(project.start_date), local_datetime(date(2026, 10, 15), time(12, 30)))
        self.assertEqual(timezone.localtime(project.target_date), local_datetime(date(2027, 4, 15), time(16, 45)))

    def test_first_admin_gets_seed_data_once(self):
        admin = User.objects.create_superuser(username="owner", password="S3cure-pass-789", email="owner@example.test")
        self.assertEqual(Domain.objects.filter(user=admin).count(), 4)
        self.assertEqual(Habit.objects.filter(user=admin).count(), 5)
        admin.save()
        self.assertEqual(Domain.objects.filter(user=admin).count(), 4)
        self.assertEqual(Habit.objects.filter(user=admin).count(), 5)

    def test_habit_checkin_and_review_are_persisted(self):
        user = User.objects.create_user(username="carol", password="S3cure-pass-123")
        habit = Habit.objects.create(user=user, name="Read", weekly_goal=5)
        self.client.force_login(user)
        self.client.post(reverse("habit_log", args=[habit.pk]), {"level": "minimum"})
        self.assertTrue(HabitLog.objects.filter(user=user, habit=habit).exists())
        start = date.today()
        response = self.client.post(reverse("weekly_review") + f"?week={start.isoformat()}", {"wins": "Two outcomes", "delayed_tasks": "", "overtime_tasks": "", "project_progress": "", "habit_summary": "", "next_week": ""})
        self.assertRedirects(response, reverse("reviews"))
        self.assertTrue(WeeklyReview.objects.filter(user=user, wins="Two outcomes").exists())

    def test_daily_review_date_picker_opens_and_saves_a_past_day(self):
        user = User.objects.create_user(username="backfillreview", password="S3cure-pass-123")
        selected_day = timezone.localdate() - timedelta(days=2)
        Task.objects.create(user=user, name="过去完成的任务", status=Task.Status.DONE, completed_at=local_datetime(selected_day))
        self.client.force_login(user)

        url = reverse("daily_review") + f"?date={selected_day.isoformat()}"
        response = self.client.get(url)
        self.assertContains(response, "review-calendar-picker")
        self.assertEqual(response.context["selected_day"], selected_day)
        self.assertTrue(any(day["date"] == selected_day and day["selected"] for row in response.context["review_calendar_rows"] for day in row["days"]))
        self.assertContains(response, f"date={selected_day.isoformat()}")
        self.assertContains(response, "填入当天完成")
        self.assertContains(response, "过去完成的任务")

        response = self.client.post(url, {"completed": "补写前天的复盘", "problem": "", "next_step": ""})
        self.assertRedirects(response, reverse("reviews"))
        self.assertEqual(DailyReview.objects.get(user=user, date=selected_day).completed, "补写前天的复盘")

    def test_daily_review_prefill_sources_are_scoped_to_the_review_date(self):
        user = User.objects.create_user(username="reviewprefill", password="S3cure-pass-123")
        today = timezone.localdate()
        tomorrow = today + timedelta(days=1)
        habit = Habit.objects.create(user=user, name="吉他")
        HabitLog.objects.create(user=user, habit=habit, date=today, completed=True, notes="练习了新和弦")
        HabitLog.objects.create(user=user, habit=habit, date=today - timedelta(days=1), completed=True, notes="旧记录")
        Task.objects.create(user=user, name="1. 今日已完成任务\n2. 核对结果", start_time=local_datetime(today), status=Task.Status.DONE, completed_at=local_datetime(today))
        Task.objects.create(user=user, name="明日待办任务", start_time=local_datetime(tomorrow), status=Task.Status.DOING)
        Task.objects.create(user=user, name="明日已取消任务", start_time=local_datetime(tomorrow), status=Task.Status.CANCELLED)
        self.client.force_login(user)

        response = self.client.get(reverse("daily_review"))
        self.assertContains(response, "填入今日完成")
        self.assertContains(response, "填入明日任务")
        self.assertContains(response, "<div>任务：\n1. 今日已完成任务\n2. 核对结果</div>")
        self.assertContains(response, "吉他（备注：练习了新和弦）")
        self.assertContains(response, "明日待办任务")
        self.assertNotContains(response, "明日已取消任务")
        self.assertNotContains(response, "旧记录")

        response = self.client.post(reverse("daily_review"), {
            "completed": "手动补充内容\n任务：今日已完成任务\n习惯：吉他（备注：练习了新和弦）",
            "problem": "今天专注时间不够",
            "next_step": "任务：明日待办任务",
        })
        self.assertRedirects(response, reverse("reviews"))
        review = DailyReview.objects.get(user=user, date=today)
        self.assertIn("手动补充内容", review.completed)
        self.assertIn("今天专注时间不够", review.problem)
        self.assertIn("任务：明日待办任务", review.next_step)

    def test_review_rich_text_survives_reopening_and_keeps_history_plain(self):
        from .rich_text import REVIEW_HTML_PREFIX

        user = User.objects.create_user(username="richreview")
        self.client.force_login(user)
        day = timezone.localdate()
        DailyReview.objects.create(user=user, date=day, problem="旧记录 <strong>原文</strong>")
        response = self.client.post(reverse("daily_review"), {
            "completed": REVIEW_HTML_PREFIX + '<h2>今日总结</h2><ul><li>完成 <b>重点任务</b></li></ul>'
            '<img src=x onerror="alert(1)"><a href="javascript:alert(1)">不安全链接</a><a href>普通文字</a>',
            "problem": "旧记录 <strong>原文</strong>",
            "next_step": REVIEW_HTML_PREFIX + "<div><br></div>",
        })
        self.assertRedirects(response, reverse("reviews"))
        review = DailyReview.objects.get(user=user, date=day)
        self.assertIn("<li>完成 <b>重点任务</b></li>", review.completed)
        self.assertNotIn("onerror", review.completed)
        self.assertNotIn("javascript:", review.completed)
        self.assertEqual(review.problem, "旧记录 <strong>原文</strong>")
        self.assertEqual(review.next_step, "")

        editor = self.client.get(reverse("daily_review"))
        self.assertContains(editor, "&lt;h2&gt;今日总结&lt;/h2&gt;")
        self.assertContains(editor, 'data-review-html=""', count=2)
        self.assertContains(editor, "旧记录 &lt;strong&gt;原文&lt;/strong&gt;")
        self.assertContains(self.client.get(reverse("reviews")), "今日总结 完成 重点任务")

    def test_review_history_only_lists_reviews_with_saved_content(self):
        user = User.objects.create_user(username="reviewhistory", password="S3cure-pass-123")
        today = date.today()
        week_start = today - timedelta(days=today.weekday())
        DailyReview.objects.create(user=user, date=today)
        WeeklyReview.objects.create(user=user, week_start=week_start)
        self.client.force_login(user)

        response = self.client.get(reverse("reviews"))
        self.assertEqual(len(response.context["daily"]), 0)
        self.assertEqual(len(response.context["weekly"]), 0)
        self.assertContains(response, "还没有每日复盘")
        self.assertContains(response, "还没有每周复盘")

        DailyReview.objects.create(user=user, date=today - timedelta(days=1), completed="完成了重要事项")
        WeeklyReview.objects.create(user=user, week_start=week_start - timedelta(days=7), wins="交付了项目阶段成果")
        response = self.client.get(reverse("reviews"))
        self.assertEqual([entry.date for entry in response.context["daily"]], [today - timedelta(days=1)])
        self.assertEqual([entry.week_start for entry in response.context["weekly"]], [week_start - timedelta(days=7)])
        self.assertContains(response, "完成了重要事项")
        self.assertContains(response, "交付了项目阶段成果")

    def test_review_search_finds_older_daily_and_weekly_content_separately(self):
        user = User.objects.create_user(username="reviewsearch", password="S3cure-pass-123")
        other = User.objects.create_user(username="otherreviewsearch", password="S3cure-pass-123")
        today = date.today()
        week_start = today - timedelta(days=today.weekday())
        for offset in range(32):
            DailyReview.objects.create(user=user, date=today - timedelta(days=offset), completed=f"普通每日记录 {offset}")
        old_day = today - timedelta(days=35)
        DailyReview.objects.create(user=user, date=old_day, problem="<!--lifeos-review-html--><p>想起了<strong>长期关键词</strong></p>")
        for offset in range(22):
            WeeklyReview.objects.create(user=user, week_start=week_start - timedelta(weeks=offset), wins=f"普通每周记录 {offset}")
        old_week = week_start - timedelta(weeks=24)
        WeeklyReview.objects.create(user=user, week_start=old_week, reflection="每周独有关键词")
        DailyReview.objects.create(user=other, date=old_day, completed="长期关键词 不应出现")
        self.client.force_login(user)

        default = self.client.get(reverse("reviews"))
        self.assertEqual(len(default.context["daily"]), 30)
        self.assertEqual(len(default.context["weekly"]), 20)

        response = self.client.get(reverse("reviews"), {"daily_q": "长期关键词", "weekly_q": "每周独有关键词"})
        self.assertEqual([entry.date for entry in response.context["daily"]], [old_day])
        self.assertEqual([entry.week_start for entry in response.context["weekly"]], [old_week])
        self.assertContains(response, "想起了长期关键词")
        self.assertContains(response, "每周独有关键词")
        self.assertNotContains(response, "不应出现")
        self.assertContains(response, f"?date={old_day.isoformat()}")
        self.assertContains(response, f"?week={old_week.isoformat()}")

        daily_only = self.client.get(reverse("reviews"), {"daily_q": "长期关键词"})
        self.assertEqual(len(daily_only.context["weekly"]), 20)
        no_match = self.client.get(reverse("reviews"), {"daily_q": "没有这个词"})
        self.assertContains(no_match, "没有找到包含")

    def test_review_search_navigation_highlight_and_return_filters(self):
        user = User.objects.create_user(username="reviewreturn", password="S3cure-pass-123")
        day = date.today() - timedelta(days=2)
        week = day - timedelta(days=day.weekday())
        DailyReview.objects.create(user=user, date=day, problem="讨论 gpt 的用法")
        WeeklyReview.objects.create(user=user, week_start=week, focus="练习 music")
        self.client.force_login(user)

        results = self.client.get(reverse("reviews"), {"daily_q": "gpt", "weekly_q": "music"})
        self.assertContains(results, f"date={day.isoformat()}&amp;daily_q=gpt&amp;highlight=gpt&amp;weekly_q=music")
        self.assertContains(results, f"week={week.isoformat()}&amp;weekly_q=music&amp;highlight=music&amp;daily_q=gpt")

        daily_url = reverse("daily_review") + f"?date={day.isoformat()}&daily_q=gpt&weekly_q=music&highlight=gpt"
        daily = self.client.get(daily_url)
        self.assertEqual(daily.context["back_href"], reverse("reviews") + "?daily_q=gpt&weekly_q=music#daily-records")
        self.assertContains(daily, 'data-review-search-term="gpt"')
        self.assertEqual((daily.context["daily_q"], daily.context["weekly_q"]), ("gpt", "music"))
        saved = self.client.post(daily_url, {"completed": "", "problem": "讨论 gpt 的用法", "next_step": ""})
        self.assertEqual(saved.url, daily.context["back_href"])

        weekly_url = reverse("weekly_review") + f"?week={week.isoformat()}&daily_q=gpt&weekly_q=music&highlight=music"
        weekly = self.client.get(weekly_url)
        self.assertEqual(weekly.context["back_href"], reverse("reviews") + "?daily_q=gpt&weekly_q=music#weekly-records")
        self.assertContains(weekly, 'data-review-search-term="music"')
        self.assertContains(weekly, 'data-review-search-content')
        saved = self.client.post(weekly_url, {"wins": "", "habit_summary": "", "project_progress": "", "reflection": "", "next_week": ""})
        self.assertEqual(saved.url, weekly.context["back_href"])

    def test_time_block_creation_and_owner_isolation(self):
        user = User.objects.create_user(username="dana", password="S3cure-pass-123")
        self.client.force_login(user)
        page = self.client.get(reverse("time_planning"))
        page_markup = page.content.decode()
        self.assertLess(page_markup.index("fixed-schedule-section"), page_markup.index("calendar-panel"))
        response = self.client.post(reverse("time_planning"), {"title": "Focus block", "period": "morning", "start": "09:00", "end": "10:00", "notes": ""})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(TimeBlock.objects.filter(user=user, title="Focus block", period="morning", start=time(9), end=time(10)).exists())
        other = User.objects.create_user(username="erin", password="S3cure-pass-789")
        foreign = TimeBlock.objects.create(user=other, title="Private block", period="noon", start=time(11), end=time(12))
        self.assertEqual(self.client.post(reverse("time_block_delete", args=[foreign.pk])).status_code, 404)

    def test_recurring_calendar_reminders_keep_history_and_month_end_day(self):
        user = User.objects.create_user(username="recurringowner", password="S3cure-pass-123")
        self.client.force_login(user)
        with patch("core.views.timezone.localdate", return_value=date(2026, 1, 31)):
            response = self.client.post(reverse("calendar_event_create"), {
                "title": "电脑备份", "event_date": "2026-01-31", "start_time": "20:00",
                "recurrence": "monthly", "priority": "normal", "status": "doing", "notes": "备份重要文件",
            })
            self.assertEqual(response.status_code, 302)
            first = CalendarEvent.objects.get(user=user, event_date=date(2026, 1, 31))
            self.assertEqual(first.recurrence_day, 31)
            self.assertIsNotNone(first.series_id)
            self.client.post(reverse("calendar_event_toggle", args=[first.pk]))
        second = CalendarEvent.objects.get(user=user, event_date=date(2026, 2, 28))
        self.assertEqual(first.series_id, second.series_id)
        self.assertEqual(second.notes, "备份重要文件")
        with patch("core.views.timezone.localdate", return_value=date(2026, 2, 28)):
            self.client.post(reverse("calendar_event_toggle", args=[second.pk]))
        self.assertTrue(CalendarEvent.objects.filter(user=user, event_date=date(2026, 3, 31)).exists())
        self.client.post(reverse("calendar_event_toggle", args=[first.pk]))
        self.client.post(reverse("calendar_event_toggle", args=[first.pk]))
        self.assertEqual(CalendarEvent.objects.filter(user=user, series_id=first.series_id, event_date=date(2026, 2, 28)).count(), 1)

        weekly = CalendarEvent.objects.create(user=user, title="每周检查", event_date=date(2026, 1, 31), recurrence="weekly")
        with patch("core.views.timezone.localdate", return_value=date(2026, 1, 31)):
            self.client.post(reverse("calendar_event_toggle", args=[weekly.pk]))
        self.assertTrue(CalendarEvent.objects.filter(user=user, title="每周检查", event_date=date(2026, 2, 7)).exists())

    def test_recurring_calendar_events_appear_before_previous_occurrence_is_done(self):
        user = User.objects.create_user(username="futuremonthly", password="S3cure-pass-123")
        self.client.force_login(user)
        response = self.client.post(reverse("calendar_event_create"), {
            "title": "备份 WSL GPT", "event_date": "2026-11-15",
            "recurrence": "monthly", "priority": "high", "status": "doing",
        })
        self.assertEqual(response.status_code, 302)
        first = CalendarEvent.objects.get(user=user, event_date=date(2026, 11, 15))
        december_url = reverse("time_planning") + "?month=2026-12"
        self.assertContains(self.client.get(december_url), "备份 WSL GPT")
        december = CalendarEvent.objects.get(user=user, series_id=first.series_id, event_date=date(2026, 12, 15))
        self.assertEqual(first.status, CalendarEvent.Status.DOING)
        self.assertEqual(december.status, CalendarEvent.Status.DOING)
        self.assertEqual(december.priority, Task.Priority.HIGH)
        self.client.get(december_url)
        self.assertEqual(CalendarEvent.objects.filter(user=user, series_id=first.series_id, event_date=date(2026, 12, 15)).count(), 1)
        self.assertContains(self.client.get(reverse("calendar_event_edit", args=[december.pk])), "删除这一期及后续重复提醒？")
        self.client.post(reverse("calendar_event_delete", args=[december.pk]))
        self.client.get(december_url)
        self.assertFalse(CalendarEvent.objects.filter(user=user, event_date=date(2026, 12, 15)).exists())
        first.refresh_from_db()
        self.assertEqual(first.recurrence, CalendarEvent.Recurrence.NONE)

    def test_calendar_events_are_independent_and_remind_from_seven_days_before(self):
        user = User.objects.create_user(username="calendarowner", password="S3cure-pass-123")
        self.client.force_login(user)
        today = date.today()
        due_date = today + timedelta(days=7)
        create_url = reverse("calendar_event_create") + f"?date={due_date.isoformat()}&month={due_date:%Y-%m}"
        response = self.client.get(create_url)
        self.assertContains(response, "新增日历事件")
        self.assertContains(response, f'value="{due_date.isoformat()}"')
        response = self.client.post(create_url, {"title": "Check passport", "event_date": due_date.isoformat(), "start_time": "10:30", "notes": "Renew before travel"})
        self.assertEqual(response.status_code, 302)
        event = CalendarEvent.objects.get(user=user, title="Check passport")
        self.assertEqual(event.start_time, time(10, 30))
        self.assertFalse(Task.objects.filter(user=user).exists())

        self.client.post(reverse("calendar_event_edit", args=[event.pk]), {"title": "Renew passport", "event_date": due_date.isoformat(), "start_time": "10:30", "notes": "Renew before travel"})
        event.refresh_from_db()
        self.assertEqual(event.title, "Renew passport")
        CalendarEvent.objects.create(user=user, title="Overdue reminder", event_date=today - timedelta(days=2))
        CalendarEvent.objects.create(user=user, title="Eight days away", event_date=today + timedelta(days=8))
        CalendarEvent.objects.create(user=user, title="Already complete", event_date=today + timedelta(days=2), status=CalendarEvent.Status.DONE)

        dashboard = self.client.get(reverse("today"))
        self.assertContains(dashboard, "Renew passport")
        self.assertContains(dashboard, "Overdue reminder")
        self.assertNotContains(dashboard, "Eight days away")
        self.assertNotContains(dashboard, "Already complete")
        self.assertContains(dashboard, 'data-dashboard-item="reminders"')

        calendar_page = self.client.get(reverse("time_planning") + f"?month={due_date:%Y-%m}")
        self.assertContains(calendar_page, "Renew passport")
        self.assertContains(calendar_page, "新增事件")
        toggle = self.client.post(reverse("calendar_event_toggle", args=[event.pk]), HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertJSONEqual(toggle.content, {"ok": True, "completed": True})
        self.assertNotContains(self.client.get(reverse("today")), "Renew passport")

        response = self.client.post(reverse("calendar_event_delete", args=[event.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(CalendarEvent.objects.filter(pk=event.pk).exists())

    def test_calendar_events_are_private_to_their_owner(self):
        user = User.objects.create_user(username="calendarprivacy", password="S3cure-pass-123")
        other = User.objects.create_user(username="calendarother", password="S3cure-pass-456")
        event = CalendarEvent.objects.create(user=other, title="Private appointment", event_date=date.today())
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("calendar_event_edit", args=[event.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("calendar_event_toggle", args=[event.pk])).status_code, 404)

    def test_week_focus_tasks_are_independent_and_count_toward_progress(self):
        user = User.objects.create_user(username="focusitems", password="S3cure-pass-123")
        self.client.force_login(user)
        response = self.client.post(reverse("week"), {"action": "focus_task_add", "name": "Prepare demo"})
        self.assertEqual(response.status_code, 302)
        focus_item = WeeklyFocusTask.objects.get(user=user, name="Prepare demo")
        response = self.client.get(reverse("today"))
        self.assertContains(response, "0 / 1")
        self.client.post(reverse("week"), {"action": "focus_task_toggle", "focus_task_id": focus_item.pk})
        focus_item.refresh_from_db()
        self.assertEqual(focus_item.status, WeeklyFocusTask.Status.DONE)
        self.assertContains(self.client.get(reverse("today")), "1 / 1")

    def test_week_page_marks_review_with_saved_content_as_complete(self):
        user = User.objects.create_user(username="weekreviewstatus", password="S3cure-pass-123")
        self.client.force_login(user)
        week_url = reverse("week")
        self.assertContains(self.client.get(week_url), "写本周复盘 →")
        review = WeeklyReview.objects.get(user=user, week_start=timezone.localdate() - timedelta(days=timezone.localdate().weekday()))
        review.wins = "本周完成了重要事项"
        review.save(update_fields=["wins"])
        self.assertContains(self.client.get(week_url), "已完成 · 查看/修改本周复盘 →")
        self.assertContains(self.client.get(week_url + "?offset=1"), "写本周复盘 →")

    def test_create_next_week_plan_from_current_week(self):
        user = User.objects.create_user(username="nextweekplan", password="S3cure-pass-123")
        self.client.force_login(user)
        next_monday = timezone.localdate() + timedelta(days=7 - timezone.localdate().weekday())
        create_url = reverse("weekly_plan_create")
        self.assertNotContains(self.client.get(create_url), 'name="plan_week"')

        response = self.client.post(create_url, {
            "name": "提前安排下周", "project": "",
            "start_time": f"{next_monday.isoformat()}T21:39", "end_time": "",
            "arrangement": "", "priority": "top", "status": "doing",
        })
        self.assertRedirects(response, reverse("week") + "?offset=1#weekly-focus", fetch_redirect_response=False)
        plan = WeeklyFocusTask.objects.get(user=user, name="提前安排下周")
        self.assertEqual(plan.weekly_review.week_start, next_monday)

        response = self.client.post(create_url + "?offset=1", {
            "name": "下周无时间计划", "project": "",
            "start_time": "", "end_time": "", "arrangement": "", "priority": "normal", "status": "doing",
        })
        self.assertEqual(response.status_code, 302)
        undated = WeeklyFocusTask.objects.get(user=user, name="下周无时间计划")
        self.assertEqual(undated.weekly_review.week_start, next_monday)

        response = self.client.post(create_url, {
            "name": "跨周时间", "project": "",
            "start_time": f"{next_monday.isoformat()}T21:39",
            "end_time": f"{(next_monday + timedelta(days=7)).isoformat()}T09:00",
            "arrangement": "", "priority": "normal", "status": "doing",
        })
        self.assertContains(response, "开始和结束日期必须在该周计划所属周内。")
        self.assertFalse(WeeklyFocusTask.objects.filter(user=user, name="跨周时间").exists())

        response = self.client.post(create_url, {
            "name": "仅结束时间在下周", "project": "", "start_time": "",
            "end_time": f"{next_monday.isoformat()}T09:00",
            "arrangement": "", "priority": "normal", "status": "doing",
        })
        self.assertContains(response, "开始和结束日期必须在该周计划所属周内。")
        self.assertFalse(WeeklyFocusTask.objects.filter(user=user, name="仅结束时间在下周").exists())

    def test_unfinished_plan_joins_precreated_next_week_plan_on_rollover(self):
        user = User.objects.create_user(username="weekcarrymerge", password="S3cure-pass-123")
        self.client.force_login(user)
        this_monday = timezone.localdate() - timedelta(days=timezone.localdate().weekday())
        next_monday = this_monday + timedelta(days=7)
        current_review = WeeklyReview.objects.create(user=user, week_start=this_monday)
        next_review = WeeklyReview.objects.create(user=user, week_start=next_monday)
        unfinished = WeeklyFocusTask.objects.create(user=user, weekly_review=current_review, name="本周未完成")
        WeeklyFocusTask.objects.create(user=user, weekly_review=next_review, name="提前建立的下周计划")

        preview = self.client.get(reverse("week") + "?offset=1")
        self.assertEqual([item.name for item in preview.context["focus_tasks"]], ["提前建立的下周计划"])
        self.assertFalse(WeeklyFocusTask.objects.filter(user=user, carried_from=unfinished).exists())
        with patch("core.views.timezone.localdate", return_value=next_monday):
            response = self.client.get(reverse("week"))
            self.assertContains(response, "本周未完成")
            self.assertContains(response, "提前建立的下周计划")
            self.client.get(reverse("week"))
        carried = WeeklyFocusTask.objects.get(user=user, carried_from=unfinished)
        self.assertEqual(carried.weekly_review, next_review)
        self.assertEqual(WeeklyFocusTask.objects.filter(user=user, weekly_review=next_review).count(), 2)

    def test_week_plan_create_edit_delete_and_dashboard_display(self):
        user = User.objects.create_user(username="weeklyplancrud", password="S3cure-pass-123")
        goal = Project.objects.create(user=user, name="Launch goal")
        self.client.force_login(user)
        day = date.today()
        create_form = self.client.get(reverse("weekly_plan_create"))
        self.assertContains(create_form, 'type="datetime-local" name="start_time"')
        self.assertContains(create_form, 'type="datetime-local" name="end_time"')
        self.assertNotContains(create_form, "安排日期")
        payload = {"name": "Prepare presentation", "project": str(goal.pk), "start_time": f"{day.isoformat()}T11:15", "end_time": f"{day.isoformat()}T12:00", "arrangement": "Draft outline and review slides", "priority": "high"}
        response = self.client.post(reverse("weekly_plan_create"), payload)
        self.assertEqual(response.status_code, 302)
        plan = WeeklyFocusTask.objects.get(user=user, name="Prepare presentation")
        self.assertEqual(timezone.localtime(plan.start_time).date(), day)
        self.assertEqual(timezone.localtime(plan.start_time).time().replace(tzinfo=None), time(11, 15))
        self.assertEqual(timezone.localtime(plan.end_time).time().replace(tzinfo=None), time(12, 0))
        self.assertEqual(plan.project, goal)
        self.assertFalse(Task.objects.filter(user=user).exists())
        week_response = self.client.get(reverse("week"))
        self.assertContains(week_response, "新建周计划")
        self.assertContains(week_response, "11:15")
        self.assertContains(week_response, f"{day.month}月{day.day}日 11:15")
        self.assertContains(week_response, "Draft outline and review slides")
        self.assertContains(week_response, "高")
        self.assertContains(week_response, "所属目标：Launch goal")
        dashboard = self.client.get(reverse("today"))
        self.assertContains(dashboard, "Prepare presentation")
        self.assertContains(dashboard, "11:15")
        self.assertContains(dashboard, "Draft outline and review slides")
        self.assertContains(dashboard, "高")
        self.assertContains(dashboard, "所属目标：Launch goal")

        payload["name"] = "Presentation review"
        response = self.client.post(reverse("weekly_plan_edit", args=[plan.pk]), payload)
        self.assertEqual(response.status_code, 302)
        plan.refresh_from_db()
        self.assertEqual(plan.name, "Presentation review")
        response = self.client.post(reverse("weekly_plan_delete", args=[plan.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(WeeklyFocusTask.objects.filter(pk=plan.pk).exists())

    def test_tasks_can_stand_alone_link_to_a_goal_or_link_to_a_week_plan(self):
        user = User.objects.create_user(username="taskrelations", password="S3cure-pass-123")
        goal = Project.objects.create(user=user, name="Build studio")
        review = WeeklyReview.objects.create(user=user, week_start=date.today() - timedelta(days=date.today().weekday()))
        plan = WeeklyFocusTask.objects.create(user=user, weekly_review=review, project=goal, name="Studio milestone")
        self.client.force_login(user)

        base = {"domain": "", "start_time": "", "end_time": "", "estimated_minutes": "", "actual_minutes": "0", "priority": "normal", "status": "doing", "notes": ""}
        standalone = {**base, "name": "Independent task", "weekly_plan": "", "project": ""}
        self.assertEqual(self.client.post(reverse("tasks"), standalone).status_code, 302)
        task = Task.objects.get(user=user, name="Independent task")
        self.assertIsNone(task.weekly_plan)
        self.assertIsNone(task.project)

        goal_task = {**base, "name": "Goal task", "weekly_plan": "", "project": str(goal.pk)}
        self.assertEqual(self.client.post(reverse("tasks"), goal_task).status_code, 302)
        self.assertEqual(Task.objects.get(user=user, name="Goal task").project, goal)

        plan_task = {**base, "name": "Plan task", "weekly_plan": str(plan.pk), "project": ""}
        self.assertEqual(self.client.post(reverse("tasks"), plan_task).status_code, 302)
        linked_task = Task.objects.get(user=user, name="Plan task")
        self.assertEqual(linked_task.weekly_plan, plan)
        self.assertIsNone(linked_task.project)
        self.assertContains(self.client.get(reverse("week")), "Plan task")

        same_goal = {**base, "name": "Plan and goal task", "weekly_plan": str(plan.pk), "project": str(goal.pk)}
        response = self.client.post(reverse("tasks"), same_goal)
        self.assertEqual(response.status_code, 302)
        related_task = Task.objects.get(user=user, name="Plan and goal task")
        self.assertEqual(related_task.weekly_plan, plan)
        self.assertEqual(related_task.project, goal)

        other_goal = Project.objects.create(user=user, name="Different goal")
        conflicting = {**base, "name": "Conflicting task", "weekly_plan": str(plan.pk), "project": str(other_goal.pk)}
        response = self.client.post(reverse("tasks"), conflicting)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "所选长期目标与周计划关联的目标不一致")
        self.assertFalse(Task.objects.filter(user=user, name="Conflicting task").exists())

    def test_task_list_sorts_by_priority_by_default_and_can_sort_by_time(self):
        user = User.objects.create_user(username="tasklistsort", password="S3cure-pass-123")
        today = timezone.localdate()
        low = Task.objects.create(user=user, name="Low", priority=Task.Priority.LOW, start_time=local_datetime(today, time(8)))
        normal = Task.objects.create(user=user, name="Normal", priority=Task.Priority.NORMAL)
        high = Task.objects.create(user=user, name="High", priority=Task.Priority.HIGH, start_time=local_datetime(today, time(10)))
        top = Task.objects.create(user=user, name="Top", priority=Task.Priority.TOP, start_time=local_datetime(today, time(12)))
        self.client.force_login(user)

        response = self.client.get(reverse("tasks"))
        self.assertEqual(response.context["sort_filter"], "priority")
        self.assertEqual(list(response.context["items"]), [top, high, normal, low])
        self.assertContains(response, "按优先级")
        self.assertContains(response, "按时间")

        response = self.client.get(reverse("tasks"), {"status": "open", "sort": "time"})
        self.assertEqual(list(response.context["items"]), [low, high, top, normal])

        delete_response = self.client.post(reverse("task_delete", args=[top.pk]), {"next": "tasks", "status": "open", "sort": "time"})
        self.assertRedirects(delete_response, reverse("tasks") + "?status=open&sort=time")

    def test_blackboard_note_persists_across_days_and_delete_leaves_no_history(self):
        user = User.objects.create_user(username="blackboarduser", password="S3cure-pass-123")
        self.client.force_login(user)
        response = self.client.get(reverse("today"))
        self.assertContains(response, 'data-dashboard-item="blackboard"')
        self.assertContains(response, 'data-blackboard-user="' + str(user.pk) + '"')
        self.assertNotContains(response, 'class="blackboard-editor-toolbar"')
        self.assertContains(self.client.get(reverse("settings")), "黑板（随手记）")

        response = self.client.post(reverse("blackboard_note_save"), {"action": "save", "content": "Call the dentist next week"})
        self.assertEqual(response.url, reverse("today") + "#blackboard")
        note = BlackboardNote.objects.get(user=user)
        self.assertEqual(note.content, "Call the dentist next week")
        tomorrow = date.today() + timedelta(days=1)
        with patch("core.views.timezone.localdate", return_value=tomorrow):
            next_day_dashboard = self.client.get(reverse("today"))
        self.assertContains(next_day_dashboard, "Call the dentist next week")

        response = self.client.post(reverse("blackboard_note_save"), {"action": "delete"})
        self.assertEqual(response.url, reverse("today") + "#blackboard")
        self.assertFalse(BlackboardNote.objects.filter(user=user).exists())
        self.assertNotContains(self.client.get(reverse("today")), "Call the dentist next week")

    def test_blackboard_ajax_save_returns_result_without_redirect(self):
        user = User.objects.create_user(username="blackboardajax", password="S3cure-pass-123")
        self.client.force_login(user)
        url = reverse("blackboard_note_save")

        response = self.client.post(url, {"action": "save", "content": "<p>Stay here</p>"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"ok": True, "has_content": True})
        self.assertEqual(BlackboardNote.objects.get(user=user).content, "<p>Stay here</p>")

        response = self.client.post(url, {"action": "save", "content": ""}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.json(), {"ok": True, "has_content": False})
        self.assertFalse(BlackboardNote.objects.filter(user=user).exists())

    def test_week_plan_completion_syncs_between_week_and_dashboard(self):
        user = User.objects.create_user(username="weekplansync", password="S3cure-pass-123")
        start = date.today() - timedelta(days=date.today().weekday())
        review = WeeklyReview.objects.create(user=user, week_start=start)
        plan = WeeklyFocusTask.objects.create(user=user, weekly_review=review, name="Sync plan")
        self.client.force_login(user)

        week = self.client.get(reverse("week"))
        self.assertContains(week, 'class="weekly-plan-row" data-week-focus-row')
        response = self.client.post(reverse("week"), {"action": "focus_task_toggle", "focus_task_id": plan.pk}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertJSONEqual(response.content, {"ok": True, "completed": True, "done_count": 1, "task_count": 1})
        dashboard = self.client.get(reverse("today"))
        self.assertContains(dashboard, 'class="check checked"')
        self.assertContains(dashboard, 'class="week-home-name strike"')

        response = self.client.post(reverse("weekly_focus_toggle", args=[plan.pk]), {"action": "focus_task_toggle", "focus_task_id": plan.pk}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertJSONEqual(response.content, {"ok": True, "completed": False, "done_count": 0, "task_count": 1})
        week = self.client.get(reverse("week"))
        self.assertNotContains(week, 'class="check checked"')
        self.assertNotContains(week, 'class="week-home-name strike"')
