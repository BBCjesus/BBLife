from datetime import time, timedelta
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from .models import MealEntry

class ManualMealTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="manual-meal-owner")
        self.other = User.objects.create_user(username="manual-meal-other")
        self.client.force_login(self.user)
        self.day = timezone.localdate()
        self.url = reverse("exercise_health") + "?date=" + self.day.isoformat()
    def add(self, count):
        return self.client.post(self.url, {"action": "add_meal", "meal_count": str(count)})
    def save(self, number, food="fictional meal"):
        return self.client.post(self.url, {"action":"save_meal", "meal_number":str(number), "meal_time":"08:10", "food":food})
    def test_empty_date_has_no_rows_or_database_records(self):
        page=self.client.get(self.url)
        self.assertEqual(page.context["meal_rows"], [])
        self.assertEqual(page.context["meal_total"], 0)
        self.assertEqual(page.context["meal_count"], 0)
        self.assertEqual(MealEntry.objects.count(), 0)
    def test_add_is_explicit_draft_and_repeated_post_does_not_create_records(self):
        a=self.add(0);b=self.add(0)
        self.assertEqual(a.url,b.url)
        self.assertEqual(len(self.client.get(a.url).context["meal_rows"]),1)
        self.assertEqual(MealEntry.objects.count(),0)
    def test_save_refresh_and_repeated_save_do_not_add_spare_or_duplicate(self):
        self.add(0)
        self.save(1);self.save(1)
        self.assertEqual(MealEntry.objects.filter(user=self.user).count(),1)
        for _ in range(2):
            page=self.client.get(self.url)
            self.assertEqual(len(page.context["meal_rows"]),1)
            self.assertTrue(all(row["entry"] for row in page.context["meal_rows"]))
    def test_multiple_meals_counts_progress_and_order(self):
        for number in range(1,4):
            self.add(number-1);self.save(number, "meal "+str(number))
        page=self.client.get(self.url)
        self.assertEqual([row["number"] for row in page.context["meal_rows"]],[1,2,3])
        self.assertEqual(page.context["meal_total"],3)
        self.assertEqual(page.context["meal_ring_percent"],75)
        self.assertEqual(len(page.context["meal_rows"]),3)
    def test_edit_and_delete_renumber_without_spare(self):
        self.save(1);self.save(2,"second")
        self.save(1,"edited")
        self.assertEqual(MealEntry.objects.get(user=self.user,meal_number=1).food,"edited")
        self.client.post(self.url,{"action":"delete_meal","meal_number":"1"})
        page=self.client.get(self.url)
        self.assertEqual(page.context["meal_total"],1)
        self.assertEqual([row["number"] for row in page.context["meal_rows"]],[1])
        self.assertEqual(page.context["meal_rows"][0]["entry"].food,"second")
        self.client.post(self.url,{"action":"delete_meal","meal_number":"1"})
        self.assertEqual(self.client.get(self.url).context["meal_rows"],[])
    def test_other_user_and_other_day_are_untouched(self):
        foreign=MealEntry.objects.create(user=self.other,date=self.day,meal_number=1,food="private fixture")
        previous=MealEntry.objects.create(user=self.user,date=self.day-timedelta(days=1),meal_number=1,food="old fixture")
        self.save(1)
        self.client.post(self.url,{"action":"delete_meal","meal_number":"1"})
        self.assertTrue(MealEntry.objects.filter(pk=foreign.pk).exists())
        self.assertTrue(MealEntry.objects.filter(pk=previous.pk).exists())
        self.assertNotContains(self.client.get(self.url),"private fixture")
    def test_historical_blank_and_number_gaps_are_preserved_without_new_drafts(self):
        blank=MealEntry.objects.create(user=self.user,date=self.day,meal_number=2)
        old=MealEntry.objects.create(user=self.user,date=self.day,meal_number=5,food="historical")
        page=self.client.get(self.url)
        self.assertEqual([row["number"] for row in page.context["meal_rows"]],[2,5])
        self.assertEqual(page.context["meal_total"],2)
        self.assertTrue(all(row["entry"] for row in page.context["meal_rows"]))
        self.assertTrue(MealEntry.objects.filter(pk=blank.pk).exists())
        self.assertTrue(MealEntry.objects.filter(pk=old.pk).exists())
    def test_invalid_manual_save_keeps_validation_form_without_record(self):
        page=self.client.post(self.url,{"action":"save_meal","meal_number":"1","meal_time":"not-time","food":"fixture"})
        self.assertEqual(page.status_code,200)
        self.assertEqual(len(page.context["meal_rows"]),1)
        self.assertTrue(page.context["meal_rows"][0]["form"].errors)
        self.assertEqual(MealEntry.objects.count(),0)
