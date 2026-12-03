"""Local account flows and owner isolation using synthetic records."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (BlackboardNote, CalendarEvent, DailyReview, Habit, HabitLog,
                     Project, Task, TimeBlock, UserSetting, WeeklyFocusTask, WeeklyReview)

User = get_user_model()
PASSWORD = 'Synthetic-Harbor-729!'


class LocalAccountTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(username='local-owner', password=PASSWORD)

    def payload(self, **changes):
        data = {'username': 'local-second', 'password1': 'Synthetic-Second-283!',
                'password2': 'Synthetic-Second-283!', 'current_password': PASSWORD}
        data.update(changes)
        return data

    def test_anonymous_and_csrf_protection(self):
        for name in ('account_create', 'password_change'):
            for method in (self.client.get, self.client.post):
                self.assertEqual(method(reverse(name)).status_code, 302)
            client = Client(enforce_csrf_checks=True)
            client.force_login(self.owner)
            self.assertEqual(client.post(reverse(name), self.payload()).status_code, 403)
        self.assertEqual(User.objects.count(), 1)

    def test_create_requires_password_and_rejects_duplicate_or_weak_input(self):
        self.client.force_login(self.owner)
        for changes in ({'current_password': ''}, {'current_password': 'incorrect'},
                        {'username': self.owner.username},
                        {'password1': '12345678', 'password2': '12345678'}):
            with self.subTest(changes=list(changes)):
                response = self.client.post(reverse('account_create'), self.payload(**changes))
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context['form'].errors)
                self.assertEqual(User.objects.count(), 1)

    def test_create_keeps_original_session_and_new_account_can_login(self):
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(reverse('settings')), reverse('password_change'))
        self.assertContains(self.client.get(reverse('settings')), reverse('account_create'))
        response = self.client.post(reverse('account_create'), self.payload(is_superuser='1', is_staff='1'))
        self.assertRedirects(response, reverse('settings'))
        self.assertEqual(self.client.session['_auth_user_id'], str(self.owner.pk))
        second = User.objects.get(username='local-second')
        self.assertFalse(second.is_staff or second.is_superuser)
        self.assertTrue(UserSetting.objects.filter(user=second).exists())
        self.client.post(reverse('logout'))
        self.assertTrue(self.client.login(username=second.username, password=self.payload()['password1']))
        self.assertEqual(self.client.get(reverse('today')).status_code, 200)

    def test_password_change_validates_old_password_and_keeps_current_session(self):
        self.client.force_login(self.owner)
        other_session = Client()
        other_session.force_login(self.owner)
        payload = {'old_password': 'incorrect', 'new_password1': 'Synthetic-New-482!',
                   'new_password2': 'Synthetic-New-482!'}
        self.assertEqual(self.client.post(reverse('password_change'), payload).status_code, 200)
        self.owner.refresh_from_db()
        self.assertTrue(self.owner.check_password(PASSWORD))
        payload['old_password'] = PASSWORD
        self.assertRedirects(self.client.post(reverse('password_change'), payload), reverse('settings'))
        self.assertEqual(self.client.session['_auth_user_id'], str(self.owner.pk))
        self.assertEqual(self.client.get(reverse('today')).status_code, 200)
        self.assertEqual(other_session.get(reverse('today')).status_code, 302)
        self.client.post(reverse('logout'))
        self.assertFalse(self.client.login(username=self.owner.username, password=PASSWORD))
        self.assertTrue(self.client.login(username=self.owner.username, password=payload['new_password1']))


class AccountIsolationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(username='isolation-a', password=PASSWORD)
        cls.other = User.objects.create_user(username='isolation-b', password=PASSWORD)
        cls.day = timezone.localdate()
        start = cls.day - timedelta(days=cls.day.weekday())
        cls.project = Project.objects.create(user=cls.owner, name='A-private-project')
        cls.week = WeeklyReview.objects.create(user=cls.owner, week_start=start, wins='A-private-week-review')
        cls.plan = WeeklyFocusTask.objects.create(user=cls.owner, weekly_review=cls.week,
                                                  project=cls.project, name='A-private-plan')
        cls.task = Task.objects.create(user=cls.owner, project=cls.project, weekly_plan=cls.plan,
                                       name='A-private-task', notes='A-private-task-note')
        cls.habit = Habit.objects.create(user=cls.owner, name='A-private-habit')
        HabitLog.objects.create(user=cls.owner, habit=cls.habit, date=cls.day,
                                notes='A-private-habit-notes', note='A-private-legacy-note')
        DailyReview.objects.create(user=cls.owner, date=cls.day, completed='A-private-daily-review')
        cls.block = TimeBlock.objects.create(user=cls.owner, title='A-private-time-block')
        cls.event = CalendarEvent.objects.create(user=cls.owner, event_date=cls.day, title='A-private-event')
        BlackboardNote.objects.create(user=cls.owner, content='A-private-blackboard')
        UserSetting.objects.create(user=cls.owner, theme='light', dashboard_visible='blackboard')

    def switch_to_other(self):
        self.assertEqual(self.client.post(reverse('login'),
                         {'username': self.owner.username, 'password': PASSWORD}).status_code, 302)
        self.assertContains(self.client.get(reverse('today')), 'A-private-blackboard')
        self.client.post(reverse('logout'))
        self.assertEqual(self.client.post(reverse('login'),
                         {'username': self.other.username, 'password': PASSWORD}).status_code, 302)

    def test_logout_login_hides_main_data_and_keeps_settings_separate(self):
        self.switch_to_other()
        for name in ('today', 'projects', 'tasks', 'habits', 'week', 'time_planning',
                     'reviews', 'daily_review', 'weekly_review'):
            with self.subTest(page=name):
                self.assertNotContains(self.client.get(reverse(name)), 'A-private-')
        self.assertContains(self.client.get(reverse('today')), 'data-theme="charcoal"')
        self.client.post(reverse('settings'), {'action': 'theme', 'theme': 'charcoal'})
        self.owner.life_setting.refresh_from_db()
        self.assertEqual(self.owner.life_setting.theme, 'light')

    def test_foreign_mutations_and_relationship_choices_are_rejected(self):
        self.switch_to_other()
        for name, item in (('task_edit', self.task), ('project_edit', self.project),
                           ('habit_log', self.habit), ('calendar_event_edit', self.event),
                           ('time_block_edit', self.block), ('weekly_plan_edit', self.plan)):
            with self.subTest(route=name):
                self.assertEqual(self.client.post(reverse(name, args=[item.pk]), {}).status_code, 404)
        response = self.client.post(reverse('tasks'), {'name': 'foreign-link', 'project': self.project.pk,
            'weekly_plan': self.plan.pk, 'priority': 'normal', 'status': 'doing',
            'actual_minutes': 0})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['form'].errors)
        self.assertFalse(Task.objects.filter(user=self.other).exists())
        self.client.post(reverse('blackboard_note_save'), {'content': 'B-private-blackboard', 'user': self.owner.pk})
        self.assertEqual(BlackboardNote.objects.get(user=self.owner).content, 'A-private-blackboard')
        self.assertEqual(BlackboardNote.objects.get(user=self.other).content, 'B-private-blackboard')
        self.client.post(reverse('logout'))
        self.client.post(reverse('login'), {'username': self.owner.username, 'password': PASSWORD})
        self.assertContains(self.client.get(reverse('today')), 'A-private-blackboard')
        self.assertNotContains(self.client.get(reverse('today')), 'B-private-blackboard')

    def test_old_tab_csrf_token_is_rejected_after_account_switch(self):
        client = Client(enforce_csrf_checks=True)
        client.get(reverse('login'))
        client.post(reverse('login'), {'username': self.owner.username, 'password': PASSWORD},
                    HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)
        old_token = client.cookies['csrftoken'].value
        client.post(reverse('logout'), HTTP_X_CSRFTOKEN=old_token)
        client.get(reverse('login'))
        client.post(reverse('login'), {'username': self.other.username, 'password': PASSWORD},
                    HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)
        for name in ('blackboard_note_save', 'tasks', 'browser_backup'):
            self.assertEqual(client.post(reverse(name), {'content': 'stale-a-content'},
                             HTTP_X_CSRFTOKEN=old_token).status_code, 403)
        self.assertFalse(BlackboardNote.objects.filter(user=self.other).exists())
