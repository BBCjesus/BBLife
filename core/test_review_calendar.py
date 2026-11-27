from datetime import date
from django.contrib.auth import get_user_model
from django.test import TestCase, RequestFactory
from django.urls import reverse
from .models import DailyReview, WeeklyReview
from .review_calendar import review_calendar


class ReviewCalendarTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="review-calendar-owner")
        self.other = get_user_model().objects.create_user(username="review-calendar-other")
        self.client.force_login(self.user)

    def test_daily_and_weekly_share_date_and_week_navigation(self):
        for url in (reverse("daily_review") + '?date=2026-11-27', reverse("weekly_review") + '?week=2026-11-23'):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'review-calendar-picker')
            self.assertContains(response, 'week=2026-11-23')
            self.assertContains(response, 'date=2026-11-27')
            row = next(row for row in response.context['review_calendar_rows'] if row['number'] == 48)
            self.assertIn('week=2026-11-23', row['week_url'])

    def test_missing_week_can_be_written_and_updated(self):
        url = reverse('weekly_review') + '?week=2026-10-12'
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.post(url, {'reflection': '补写漏掉的一周'})
        self.client.post(url, {'reflection': '修改补写内容'})
        review = WeeklyReview.objects.get(user=self.user, week_start=date(2026, 10, 12))
        self.assertEqual(review.reflection, '修改补写内容')
        self.assertEqual(WeeklyReview.objects.filter(user=self.user, week_start=date(2026, 10, 12)).count(), 1)

    def test_old_daily_record_and_owner_isolation(self):
        day = date(2026, 10, 14)
        DailyReview.objects.create(user=self.other, date=day, completed='其他账户内容')
        url = reverse('daily_review') + '?date=2026-10-14'
        self.assertNotContains(self.client.get(url), '其他账户内容')
        self.client.post(url, {'completed': '补写当天'})
        self.assertEqual(DailyReview.objects.get(user=self.user, date=day).completed, '补写当天')
        self.assertEqual(DailyReview.objects.get(user=self.other, date=day).completed, '其他账户内容')

    def test_cross_year_week_and_month_navigation(self):
        request = RequestFactory().get('/reviews/weekly/', {'week': '2027-01-04', 'review_month': '2027-01'})
        request.user = self.user
        context = review_calendar(request, date(2027, 1, 4))
        first = context['review_calendar_rows'][0]
        self.assertEqual(first['number'], 53)
        self.assertIn('week=2026-12-28', first['week_url'])
        self.assertIn('review_month=2026-12', context['review_calendar_previous'])
        self.assertIn('week=2027-01-04', context['review_calendar_previous'])
        self.assertTrue(context['review_calendar_open'])

    def test_written_dots_ignore_empty_records_and_other_users(self):
        from .rich_text import REVIEW_HTML_PREFIX
        DailyReview.objects.create(user=self.user, date=date(2026, 11, 25), completed="完成")
        DailyReview.objects.create(user=self.user, date=date(2026, 11, 26), completed=REVIEW_HTML_PREFIX + "<p><br></p>")
        DailyReview.objects.create(user=self.other, date=date(2026, 11, 24), completed="其他用户")
        WeeklyReview.objects.create(user=self.user, week_start=date(2026, 11, 16), reflection="补写周复盘")
        WeeklyReview.objects.create(user=self.user, week_start=date(2026, 11, 9), reflection="   ")
        response = self.client.get(reverse("daily_review"), {"date": "2026-11-27"})
        rows = response.context["review_calendar_rows"]
        days = {day["date"]: day["written"] for row in rows for day in row["days"]}
        self.assertTrue(days[date(2026, 11, 25)])
        self.assertFalse(days[date(2026, 11, 26)])
        self.assertFalse(days[date(2026, 11, 24)])
        written_weeks = [row["number"] for row in rows if row["written"]]
        self.assertEqual(written_weeks, [47])
        self.assertContains(response, 'class="review-written-dot"', count=2)
