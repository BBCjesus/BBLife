"""Regression checks for December Windows feedback, using synthetic accounts only."""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .forms import FirstAccountForm
from .models import BlackboardNote, Task, UserSetting


class WindowsFeedbackTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='feedback-owner', password='before-password')
        self.setting = UserSetting.objects.create(user=self.user)
        self.client.force_login(self.user)

    def test_new_account_defaults_to_light(self):
        self.assertEqual(self.setting.theme, 'light')

    def test_subtitle_and_weekday_are_account_preferences(self):
        self.client.post(reverse('settings'), {'action': 'appearance', 'dashboard_subtitle': '只做一件事'})
        self.setting.refresh_from_db()
        self.assertEqual(self.setting.dashboard_subtitle, '只做一件事')
        self.assertFalse(self.setting.show_weekday)
        page = self.client.get(reverse('today'))
        self.assertContains(page, '<p class="muted">只做一件事</p>', html=True)

    def test_bookmark_dismissal_is_per_account_and_post_only(self):
        self.assertContains(self.client.get(reverse('today')), 'data-bookmark-tip')
        url = reverse('bookmark_tip_dismiss')
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url)
        self.assertNotContains(self.client.get(reverse('today')), 'data-bookmark-tip')
        other = get_user_model().objects.create_user(username='other-owner')
        self.client.force_login(other)
        self.assertContains(self.client.get(reverse('today')), 'data-bookmark-tip')

    def test_username_change_preserves_ownership_and_login(self):
        task = Task.objects.create(user=self.user, name='private task')
        BlackboardNote.objects.create(user=self.user, content='<p><strong>重点</strong></p>')
        response = self.client.post(reverse('username_change'), {'username': 'renamed-owner'})
        self.assertEqual(response.status_code, 302)
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, 'renamed-owner')
        self.assertEqual(task.user_id, self.user.pk)
        self.assertContains(self.client.get(reverse('today')), '重点')
        self.client.logout()
        self.assertTrue(self.client.login(username='renamed-owner', password='before-password'))

    def test_username_rejects_empty_and_duplicate(self):
        get_user_model().objects.create_user(username='existing-owner')
        for name in ('', 'existing-owner', 'bad name'):
            self.assertEqual(self.client.post(reverse('username_change'), {'username': name}).status_code, 200)
            self.user.refresh_from_db()
            self.assertEqual(self.user.username, 'feedback-owner')

    def test_local_password_is_nonempty_confirmed_and_hashed(self):
        form = FirstAccountForm({'username': 'simple-local', 'password1': '1', 'password2': '1'})
        self.assertTrue(form.is_valid(), form.errors)
        user = form.save()
        self.assertNotEqual(user.password, '1')
        self.assertTrue(user.check_password('1'))
        self.assertFalse(FirstAccountForm({'username': 'empty-local', 'password1': '', 'password2': ''}).is_valid())
        self.assertFalse(FirstAccountForm({'username': 'mismatch-local', 'password1': '1', 'password2': '2'}).is_valid())

    def test_password_change_also_accepts_simple_password(self):
        response = self.client.post(reverse('password_change'), {'old_password': 'before-password', 'new_password1': '2', 'new_password2': '2'})
        self.assertEqual(response.status_code, 302)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('2'))

    def test_dark_preference_is_retained_and_new_default_icons_are_used(self):
        self.setting.theme = 'charcoal'
        self.setting.save()
        page = self.client.get(reverse('today'))
        self.assertContains(page, 'data-theme="charcoal"')
        self.assertContains(page, 'core/default-logo.png')
        self.assertContains(page, 'core/default-habit.png')

    def test_new_account_actions_require_login_and_csrf(self):
        anonymous = Client()
        protected = Client(enforce_csrf_checks=True)
        protected.force_login(self.user)
        for name in ('username_change', 'bookmark_tip_dismiss'):
            self.assertEqual(anonymous.post(reverse(name), {}).status_code, 302)
            self.assertEqual(protected.post(reverse(name), {}).status_code, 403)
