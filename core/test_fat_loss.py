from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from .fat_loss_forms import FatLossPlanForm
from .models import FatLossPlan, FatLossWeek, ExerciseCategory, ExerciseLog, FatLossDay, Project


class FatLossTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="plan-owner")
        self.other = get_user_model().objects.create_user(username="other-owner")
        self.client.force_login(self.user)
        self.today = timezone.localdate()
        self.start = self.today - timedelta(days=10)
        self.week = self.today - timedelta(days=self.today.weekday())
        self.url = reverse("fat_loss")
        self.data = {"action": "settings", "goal_name": "100天测试计划", "start_date": self.start.isoformat(), "initial_weight": "80", "target_weight": "75"}
        self.client.post(self.url, self.data)
        self.plan = FatLossPlan.objects.get(user=self.user)
        self.week_url = self.url + '?health_week=' + self.week.isoformat()

    def test_only_four_goal_fields_and_old_cards_removed(self):
        self.assertEqual(list(FatLossPlanForm(user=self.user).fields), ["goal_name", "start_date", "initial_weight", "target_weight"])
        response = self.client.get(self.url)
        self.assertContains(response, "每周饮食与运动")
        for text in ("身体变化", "每日复盘", "每周调整", "习惯追踪", "目标成果"):
            self.assertNotContains(response, text)

    def test_invalid_goal_does_not_change_data(self):
        self.client.post(self.url, {**self.data, "target_weight": "81"})
        self.plan.refresh_from_db()
        self.assertEqual(float(self.plan.target_weight), 75)

    def test_goal_update_preserves_shared_data(self):
        goal = self.plan.project
        goal.desired_outcome = "原有成果"
        goal.save()
        self.client.post(self.url, {**self.data, "goal_name": "新名称"})
        goal.refresh_from_db()
        self.assertEqual(goal.name, "新名称")
        self.assertEqual(goal.desired_outcome, "原有成果")

    def test_week_targets_validate_then_save(self):
        for value in (-1, 8):
            response = self.client.post(self.week_url, {"action": "health_week", "anaerobic_target": value, "aerobic_target": 1})
            self.assertEqual(response.status_code, 200)
            self.assertFalse(FatLossWeek.objects.exists())
        response = self.client.post(self.week_url, {"action": "health_week", "diet_plan": "本周饮食", "anaerobic_target": 3, "aerobic_target": 1})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(FatLossWeek.objects.get(plan=self.plan).diet_plan, "本周饮食")

    def test_login_required(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def exercise(self, user, day, kind, name, notes=""):
        category = ExerciseCategory.objects.create(user=user, kind=kind, name=name)
        return ExerciseLog.objects.create(user=user, date=day, category=category, notes=notes)

    def test_calendar_reads_shared_records_and_details(self):
        self.exercise(self.user, self.today, "anaerobic", "胸部训练", "20kg推胸")
        self.exercise(self.user, self.today, "aerobic", "骑车", "骑行30分钟")
        response = self.client.get(self.week_url)
        self.assertContains(response, "fat-loss-circle-anaerobic")
        self.assertContains(response, "fat-loss-circle-aerobic")
        self.assertEqual(response.context["health_anaerobic_done"], 1)
        self.assertNotContains(response, "保存记录与打卡")
        response = self.client.get(self.week_url, {"exercise_day": self.today.isoformat(), "kind": "anaerobic"})
        self.assertContains(response, "20kg推胸")
        self.assertEqual(len(response.context["exercise_details_logs"]), 1)

    def test_count_training_days_not_individual_exercises(self):
        self.exercise(self.user, self.today, "anaerobic", "背部训练")
        self.exercise(self.user, self.today, "anaerobic", "腿部训练")
        self.assertEqual(self.client.get(self.week_url).context["health_anaerobic_done"], 1)

    def test_calendar_owner_and_date_scope(self):
        self.exercise(self.other, self.today, "aerobic", "他人记录", "私密运动")
        self.exercise(self.user, self.start - timedelta(days=1), "aerobic", "周期外记录")
        response = self.client.get(self.week_url)
        self.assertEqual(response.context["health_aerobic_done"], 0)
        details = self.client.get(self.week_url, {"exercise_day": self.today.isoformat(), "kind": "aerobic"})
        self.assertNotContains(details, "私密运动")
        self.assertEqual(self.client.get(self.url, {"health_week": "invalid"}).status_code, 404)
        self.assertEqual(self.client.get(self.url, {"health_week": (self.start - timedelta(days=70)).isoformat()}).status_code, 404)

    def test_review_validate_update_and_preserve_weekly_plan(self):
        self.client.post(self.week_url, {"action": "health_week", "diet_plan": "本周饮食", "anaerobic_target": 3, "aerobic_target": 1})
        data = {"action": "health_review", "review_weight": "-1", "exercise_review": "三次无氧", "diet_review": "按计划", "adjustment": "下周调整"}
        self.assertEqual(self.client.post(self.week_url, data).status_code, 200)
        self.assertIsNone(FatLossWeek.objects.get(plan=self.plan).review_weight)
        data["review_weight"] = "78.5"
        self.assertEqual(self.client.post(self.week_url, data).status_code, 302)
        self.client.post(self.week_url, {**data, "adjustment": "新的调整"})
        week = FatLossWeek.objects.get(plan=self.plan)
        self.assertEqual(week.diet_plan, "本周饮食")
        self.assertEqual(week.adjustment, "新的调整")
        self.assertEqual(float(week.review_weight), 78.5)
        self.assertEqual(FatLossWeek.objects.filter(plan=self.plan).count(), 1)
        self.client.post(self.week_url, {"action": "health_week", "diet_plan": "新饮食", "anaerobic_target": 2, "aerobic_target": 1})
        week.refresh_from_db()
        self.assertEqual(week.adjustment, "新的调整")

    def test_review_does_not_leak_between_accounts(self):
        self.client.post(self.week_url, {"action": "health_review", "review_weight": "78", "adjustment": "私密复盘"})
        self.client.force_login(self.other)
        self.client.post(self.url, self.data)
        self.assertNotContains(self.client.get(self.week_url), "私密复盘")

    def test_single_week_and_navigation(self):
        response = self.client.get(self.week_url)
        self.assertEqual(len(response.context["health_calendar"]), 1)
        self.assertEqual(len(response.context["health_calendar"][0]), 7)
        next_week = self.week + timedelta(days=7)
        self.assertEqual(self.client.get(self.url, {"health_week": next_week.isoformat()}).context["health_week_start"], next_week)

    def test_diet_types_validate_save_and_owner_scope(self):
        data = {"action": "diet_type", "day": self.today.isoformat(), "diet_type": "invalid"}
        self.assertEqual(self.client.post(self.week_url, data).status_code, 200)
        self.assertFalse(FatLossDay.objects.exists())
        for value in ("low", "high", "normal", "free", ""):
            self.assertEqual(self.client.post(self.week_url, {**data, "diet_type": value}).status_code, 302)
            self.assertEqual(FatLossDay.objects.get(week__plan=self.plan).diet_type, value)
        self.assertEqual(FatLossDay.objects.count(), 1)
        self.client.force_login(self.other)
        self.client.post(self.url, self.data)
        self.client.post(self.week_url, {**data, "diet_type": "high"})
        self.assertEqual(FatLossDay.objects.get(week__plan=self.plan).diet_type, "")
        self.assertEqual(self.client.post(self.week_url, {**data, "day": (self.week-timedelta(days=1)).isoformat()}).status_code, 404)

    def test_manual_weight_and_live_exercise_summary(self):
        self.exercise(self.user, self.today, "anaerobic", "推胸", "20kg")
        response = self.client.get(self.week_url)
        self.assertContains(response, 'inputmode="decimal"')
        self.assertContains(response, 'type="text" name="review_weight"')
        self.assertContains(response, "20kg")
        self.assertContains(response, 'name="exercise_review"')
        self.assertContains(response, 'data-fill-template="fat-loss-exercise-suggestions"')
        self.assertNotContains(response, 'placeholder="手动填写体重"')
        self.client.post(self.week_url, {"action": "health_review", "review_weight": "78.5", "exercise_review": "伪造导入"})
        week = FatLossWeek.objects.get(plan=self.plan)
        self.assertEqual(week.exercise_review, "伪造导入")
        self.assertEqual(float(week.review_weight), 78.5)

    def test_archived_category_and_removed_record_sync(self):
        log = self.exercise(self.user, self.today, "anaerobic", "历史训练", "历史细节")
        log.category.delete()
        response = self.client.get(self.week_url, {"exercise_day": self.today.isoformat(), "kind": "anaerobic"})
        self.assertContains(response, "历史细节")
        self.assertEqual(response.context["health_anaerobic_done"], 1)
        log.delete()
        self.assertEqual(self.client.get(self.week_url).context["health_anaerobic_done"], 0)

    def test_training_projects_save_and_review_stays_manual(self):
        self.client.post(self.week_url, {"action": "health_week", "anaerobic_target": 3, "aerobic_target": 1, "anaerobic_projects": "胸、背、腿", "aerobic_projects": "骑车"})
        week = FatLossWeek.objects.get(plan=self.plan)
        self.assertEqual(week.anaerobic_projects, "胸、背、腿")
        self.assertEqual(week.aerobic_projects, "骑车")
        self.exercise(self.user, self.today, "aerobic", "跑步", "新运动记录")
        response = self.client.get(self.week_url)
        self.assertEqual(response.context["health_review_form"]["exercise_review"].value(), "")
        self.client.post(self.week_url, {"action": "health_review", "exercise_review": "我的手写复盘"})
        response = self.client.get(self.week_url)
        self.assertEqual(response.context["health_review_form"]["exercise_review"].value(), "我的手写复盘")

    def test_weekly_ajax_save_returns_json_without_redirect(self):
        data = {"action": "health_week", "diet_plan": "原地保存", "anaerobic_target": 2, "aerobic_target": 1}
        response = self.client.post(self.week_url, data, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["anaerobic_target"], 2)
        self.assertEqual(FatLossWeek.objects.get(plan=self.plan).diet_plan, "原地保存")
        response = self.client.post(self.week_url, {**data, "anaerobic_target": 8}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 400)
        self.assertIn("anaerobic_target", response.json()["errors"])
        self.assertEqual(FatLossWeek.objects.get(plan=self.plan).anaerobic_target, 2)

    def test_month_overview_training_names_and_week_scope(self):
        self.exercise(self.user, self.today, "anaerobic", "胸", "本周细节")
        response = self.client.get(self.week_url, {"calendar_view": "month"})
        self.assertContains(response, "无氧－胸")
        self.assertTrue(response.context["calendar_month_view"])
        self.assertGreaterEqual(len(response.context["health_calendar"]), 4)
        self.assertEqual(response.context["health_week_start"], self.week)
        self.assertEqual(self.client.get(self.week_url, {"calendar_view": "week"}).context["calendar_month_view"], False)
        next_month = (self.today.replace(day=28) + timedelta(days=4)).replace(day=1)
        response = self.client.get(self.week_url, {"calendar_view": "month", "calendar_month": next_month.strftime("%Y-%m")})
        self.assertIn("本周细节", response.context["exercise_summary"])
        self.assertEqual(response.context["health_week_start"], self.week)
        data = {"action": "diet_type", "day": next_month.isoformat(), "diet_type": "low"}
        response = self.client.post(self.week_url + "&calendar_view=month&calendar_month=" + next_month.strftime("%Y-%m"), data)
        self.assertEqual(response.status_code, 302)
        record = FatLossDay.objects.get(date=next_month, week__plan=self.plan)
        self.assertEqual(record.week.week_start, next_month - timedelta(days=next_month.weekday()))
        self.assertEqual(record.diet_type, "low")

    def test_invalid_month_overview(self):
        self.assertEqual(self.client.get(self.week_url, {"calendar_view": "month", "calendar_month": "bad"}).status_code, 404)
        self.assertEqual(self.client.get(self.week_url, {"calendar_view": "month", "calendar_month": "2020-01"}).status_code, 404)


    def test_home_plan_card_and_account_scope(self):
        response = self.client.get(reverse("today"))
        self.assertContains(response, 'data-dashboard-item="fat_loss"')
        self.assertEqual(response.context["fat_loss_summary"]["plan"], self.plan)
        self.assertIn("fat_loss", response.context["dashboard_visible"])
        self.client.force_login(self.other)
        response = self.client.get(reverse("today"))
        self.assertNotContains(response, 'data-dashboard-item="fat_loss"')

    def test_home_respects_explicitly_hidden_plan_card(self):
        from .models import UserSetting
        from .ui import DASHBOARD_ITEMS
        setting, _ = UserSetting.objects.get_or_create(user=self.user)
        setting.dashboard_order = ",".join(key for key, _ in DASHBOARD_ITEMS)
        setting.dashboard_visible = "tasks"
        setting.save()
        response = self.client.get(reverse("today"))
        self.assertNotIn("fat_loss", response.context["dashboard_visible"])

    def test_weekly_target_weight_ajax_validate_and_persist(self):
        data = {"action": "health_week", "target_weight": "-1", "anaerobic_target": 3, "aerobic_target": 1}
        response = self.client.post(self.week_url, data, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 400)
        self.assertIn("target_weight", response.json()["errors"])
        response = self.client.post(self.week_url, {**data, "target_weight": "78.5"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(float(FatLossWeek.objects.get(plan=self.plan).target_weight), 78.5)
        self.assertEqual(float(self.plan.target_weight), 75)

    def test_weekly_weight_accepts_kg_suffix(self):
        for value in ("78kg", "78 KG", "78公斤", "78千克", "78"):
            response = self.client.post(self.week_url, {"action": "health_week", "target_weight": value, "anaerobic_target": 3, "aerobic_target": 1}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
            self.assertEqual(response.status_code, 200, value)
            self.assertEqual(float(FatLossWeek.objects.get(plan=self.plan).target_weight), 78)
        response = self.client.post(self.week_url, {"action": "health_week", "target_weight": "78斤", "anaerobic_target": 3, "aerobic_target": 1}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 400)

    def test_diet_inline_editor_preserves_bold_and_highlight(self):
        from .rich_text import REVIEW_HTML_PREFIX
        content = REVIEW_HTML_PREFIX + '<p><strong>早餐</strong> <mark data-highlight="green">面包</mark></p>'
        response = self.client.post(self.week_url, {"action": "health_week", "diet_plan": content, "anaerobic_target": 3, "aerobic_target": 1}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(FatLossWeek.objects.get(plan=self.plan).diet_plan, content)
        response = self.client.get(self.week_url)
        self.assertContains(response, 'data-review-editor')
        self.assertContains(response, 'data-highlight=&quot;green&quot;')
        self.assertNotContains(response, 'data-diet-markdown-toggle')

    def test_four_diet_columns_save_independently(self):
        from .rich_text import REVIEW_HTML_PREFIX
        data = {"action": "health_week", "anaerobic_target": 3, "aerobic_target": 1, "diet_plan": "正常日原文", "diet_low": REVIEW_HTML_PREFIX + '<p><strong>低碳</strong></p>', "diet_high": "高碳安排", "diet_free": "放纵安排"}
        response = self.client.post(self.week_url, data, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 200)
        week = FatLossWeek.objects.get(plan=self.plan)
        for name in ("diet_plan", "diet_low", "diet_high", "diet_free"):
            self.assertEqual(getattr(week, name), data[name])
        response = self.client.get(self.week_url)
        self.assertContains(response, 'class="field fat-loss-diet-column"', count=4)
