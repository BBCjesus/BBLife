from datetime import datetime, timezone as datetime_timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .forms import TaskForm
from .models import Task


class TaskStartDefaultTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='task-start-fixture')
        self.client.force_login(self.user)
        self.now = datetime(2026, 12, 22, 16, 15, 47, 123, tzinfo=datetime_timezone.utc)

    def test_new_form_uses_current_local_minute(self):
        with timezone.override('Asia/Shanghai'), patch('django.utils.timezone.now', return_value=self.now):
            response = self.client.get(reverse('tasks'))
        self.assertContains(response, 'value="2026-12-23T00:15"')
        self.assertIsNone(response.context['form']['end_time'].value())

    def test_explicit_calendar_date_keeps_its_existing_initial(self):
        response = self.client.get(reverse('tasks') + '?date=2026-12-25')
        self.assertEqual(response.context['form']['start_time'].value(), '2026-12-25T00:00')

    def test_explicit_empty_initial_is_preserved(self):
        form = TaskForm(user=self.user, initial={'start_time': None})
        self.assertIsNone(form['start_time'].value())

    def test_existing_task_without_start_remains_empty(self):
        task = Task.objects.create(user=self.user, name='existing undated')
        response = self.client.get(reverse('task_edit', args=[task.pk]))
        self.assertIsNone(response.context['form']['start_time'].value())

    def test_existing_start_is_not_overwritten(self):
        task = Task.objects.create(user=self.user, name='existing dated', start_time=self.now)
        form = TaskForm(user=self.user, instance=task)
        self.assertEqual(form.initial['start_time'], self.now)

    def test_clearing_start_still_saves_an_undated_task(self):
        response = self.client.post(reverse('tasks'), {'name': 'cleared start', 'start_time': '', 'priority': Task.Priority.NORMAL, 'actual_minutes': 0})
        self.assertEqual(response.status_code, 302)
        self.assertIsNone(Task.objects.get(user=self.user).start_time)

    def test_invalid_post_preserves_submitted_value(self):
        response = self.client.post(reverse('tasks'), {'name': '', 'start_time': '2027-01-02T11:22', 'priority': Task.Priority.NORMAL})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['form'].errors)
        self.assertEqual(response.context['form']['start_time'].value(), '2027-01-02T11:22')

    def test_invalid_time_is_not_replaced_with_now(self):
        response = self.client.post(reverse('tasks'), {'name': 'invalid date', 'start_time': 'invalid', 'priority': Task.Priority.NORMAL})
        self.assertIn('start_time', response.context['form'].errors)
        self.assertEqual(response.context['form']['start_time'].value(), 'invalid')
