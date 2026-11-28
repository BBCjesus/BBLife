"""Retirement contracts; fixtures and test database contain no user data."""
from django.apps import apps
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.urls import reverse

from .models import BlackboardNote, DailyReview, HabitLog, Task, WeeklyFocusTask, WeeklyReview


class RetirementContractTests(TestCase):
    def test_retired_models_and_admin_registrations_are_absent(self):
        for name in ('TimeLog', 'PeriodReview', 'CustomExerciseType', 'ExerciseCategory', 'ExerciseLog', 'FatLossDay', 'FatLossMeasurement', 'FatLossPlan', 'FatLossWeek', 'FinanceBalanceSnapshot', 'FinanceDebt', 'FinanceIncome', 'FinanceMonthlyExpense', 'FinanceNetWorth', 'GardenCare', 'GardenIssue', 'GardenIssueUpdate', 'GardenLog', 'GardenPot', 'MealEntry', 'NotesLibrary', 'SmokingRoomState'):
            with self.subTest(model=name):
                with self.assertRaises(LookupError):
                    apps.get_model("core", name)
        registered = {model._meta.model_name for model in admin.site._registry if model._meta.app_label == "core"}
        self.assertEqual(registered, {
            "domain", "project", "task", "timeblock", "calendarevent", "habit", "habitlog",
            "dailyreview", "weeklyreview", "usersetting",
        })

    def test_core_time_review_and_memo_contracts_remain(self):
        self.assertEqual(Task._meta.get_field("actual_minutes").get_internal_type(), "PositiveIntegerField")
        self.assertEqual(Task._meta.get_field("actual_minutes").default, 0)
        self.assertEqual(Task._meta.get_field("estimated_minutes").get_internal_type(), "PositiveIntegerField")
        self.assertTrue(Task._meta.get_field("estimated_minutes").null)
        self.assertIs(WeeklyFocusTask._meta.get_field("weekly_review").remote_field.model, WeeklyReview)
        self.assertEqual(DailyReview._meta.db_table, "core_dailyreview")
        self.assertEqual(WeeklyReview._meta.db_table, "core_weeklyreview")
        self.assertEqual(HabitLog._meta.get_field("note").max_length, 240)
        self.assertEqual(HabitLog._meta.get_field("notes").get_internal_type(), "TextField")

    def test_migrated_schema_keeps_core_tables_and_excludes_retired_tables(self):
        tables = set(connection.introspection.table_names())
        self.assertFalse({'core_gardenpot', 'core_noteslibrary', 'core_customexercisetype', 'core_timelog', 'core_financeincome', 'core_smokingroomstate', 'core_gardencare', 'core_fatlossday', 'core_fatlossweek', 'core_financemonthlyexpense', 'core_gardenissueupdate', 'core_exercisecategory', 'core_financenetworth', 'core_financebalancesnapshot', 'core_fatlossplan', 'core_mealentry', 'core_exerciselog', 'core_fatlossmeasurement', 'core_periodreview', 'core_financedebt', 'core_gardenissue', 'core_gardenlog', 'core_fatlossplan_habits'} & tables)
        self.assertTrue({
            "core_task", "core_dailyreview", "core_weeklyreview", "core_weeklyfocustask",
            "core_habitlog", "core_blackboardnote",
        } <= tables)

    def test_blackboard_save_and_dashboard_remain_available(self):
        user = get_user_model().objects.create_user(username="retirement-board-owner")
        self.client.force_login(user)
        response = self.client.post(reverse("blackboard_note_save"), {
            "action": "save", "content": "<p>retirement-safe-board</p>",
        }, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        self.assertEqual(BlackboardNote.objects.get(user=user).content, "<p>retirement-safe-board</p>")
        self.assertContains(self.client.get(reverse("today")), "retirement-safe-board")
