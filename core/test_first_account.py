"""First-use account tests with synthetic users only."""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import OperationalError
from django.test import Client, TestCase
from django.urls import reverse

from .forms import FirstAccountForm
from .models import Habit, UserSetting

User = get_user_model()


class FirstAccountTests(TestCase):
    def payload(self, **changes):
        data = {'username': 'local-owner', 'password1': 'Synthetic-Harbor-729!',
                'password2': 'Synthetic-Harbor-729!'}
        data.update(changes)
        return data

    def test_invalid_input_creates_no_account(self):
        for changes in ({'username': ''}, {'username': 'invalid name'},
                        {'password2': 'different'}, {'password1': '12345678', 'password2': '12345678'}):
            with self.subTest(changes=list(changes)):
                response = self.client.post(reverse('first_account'), self.payload(**changes))
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context['form'].errors)
                self.assertFalse(User.objects.exists())

    def test_first_account_requires_csrf_and_only_accepts_get_post(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post(reverse('first_account'), self.payload()).status_code, 403)
        self.assertFalse(User.objects.exists())
        client.get(reverse('first_account'))
        self.assertEqual(client.put(reverse('first_account'),
                                   HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value).status_code, 405)
        response = client.post(reverse('first_account'), self.payload(),
                               HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)
        self.assertRedirects(response, reverse('today'))

    def test_empty_login_routes_to_setup_without_creating_records(self):
        self.assertRedirects(self.client.get(reverse('login')), reverse('first_account'))
        self.assertFalse(User.objects.exists())
        self.assertFalse(UserSetting.objects.exists())
        self.assertContains(self.client.get(reverse('first_account')), '无需联网或邮箱')

    def test_create_login_logout_and_login_again(self):
        response = self.client.post(reverse('first_account'), self.payload(is_superuser='1', is_staff='1'))
        self.assertRedirects(response, reverse('today'))
        user = User.objects.get()
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.is_staff)
        self.assertTrue(user.check_password(self.payload()['password1']))
        self.assertNotEqual(user.password, self.payload()['password1'])
        self.assertTrue(UserSetting.objects.filter(user=user).exists())
        self.assertFalse(Habit.objects.exists())
        self.client.post(reverse('logout'))
        fresh_client = Client()
        response = fresh_client.post(reverse('login'), {'username': user.username,
                                                       'password': self.payload()['password1']})
        self.assertRedirects(response, reverse('today'))
        self.assertEqual(User.objects.count(), 1)

    def test_existing_account_closes_get_post_even_if_inactive(self):
        user = User.objects.create_user(username='existing', is_active=False)
        for method in (self.client.get, self.client.post):
            response = method(reverse('first_account'), self.payload())
            self.assertRedirects(response, reverse('login'))
        self.assertEqual(list(User.objects.values_list('pk', flat=True)), [user.pk])

    def test_success_closes_setup_to_authenticated_and_stale_clients(self):
        self.client.post(reverse('first_account'), self.payload())
        self.assertRedirects(self.client.get(reverse('first_account')), reverse('today'))
        stale = Client()
        response = stale.post(reverse('first_account'), self.payload(username='second'))
        self.assertRedirects(response, reverse('login'))
        self.assertEqual(User.objects.count(), 1)
        self.assertNotContains(stale.get(reverse('login')), '仅限受邀')

    def test_final_check_blocks_account_created_during_validation(self):
        original = FirstAccountForm.is_valid

        def valid_then_another_account(form):
            valid = original(form)
            User.objects.create_user(username='other-tab')
            return valid

        with patch.object(FirstAccountForm, 'is_valid', valid_then_another_account):
            self.assertRedirects(self.client.post(reverse('first_account'), self.payload()), reverse('login'))
        self.assertEqual(list(User.objects.values_list('username', flat=True)), ['other-tab'])

    def test_database_failure_rolls_back_account_and_allows_retry(self):
        with patch('core.views.UserSetting.objects.create', side_effect=OperationalError('synthetic busy')):
            response = self.client.post(reverse('first_account'), self.payload())
        self.assertEqual(response.status_code, 503)
        self.assertNotContains(response, 'synthetic busy', status_code=503)
        self.assertFalse(User.objects.exists())
        self.assertFalse(UserSetting.objects.exists())
        self.assertRedirects(self.client.post(reverse('first_account'), self.payload()), reverse('today'))
