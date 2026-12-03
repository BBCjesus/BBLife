import json

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .models import UserSetting


class EditorSizesTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(username='sizes-owner')
        self.other = get_user_model().objects.create_user(username='sizes-other')
        self.client.force_login(self.owner)

    def post(self, value):
        return self.client.post(reverse('editor_sizes'), json.dumps(value), content_type='application/json')

    def test_invalid_input_does_not_create_preferences(self):
        for value in ({}, [], {'daily-completed': True}, {'daily-completed': 149},
                      {'daily-completed': 4097}, {'daily-completed': '300'}, {'user': self.other.pk}):
            self.assertEqual(self.post(value).status_code, 400)
        self.assertFalse(UserSetting.objects.filter(user=self.owner).exists())

    def test_partial_save_and_account_isolation_survive_new_session(self):
        self.assertEqual(self.post({'blackboard-width': 600, 'blackboard-height': 320}).status_code, 200)
        self.assertEqual(self.post({'daily-completed': 450}).status_code, 200)
        self.assertEqual(UserSetting.objects.get(user=self.owner).editor_sizes,
                         {'blackboard-width': 600, 'blackboard-height': 320, 'daily-completed': 450})
        self.client.logout()
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse('settings')).context['editor_sizes'], {})
        self.client.logout()
        self.client.force_login(self.owner)
        response = self.client.get(reverse('settings'))
        self.assertEqual(response.context['editor_sizes']['daily-completed'], 450)
        self.assertContains(response, 'id="editor-sizes"')
        self.assertNotContains(response, 'core/browser-backup.js')
        self.assertNotContains(response, 'data-browser-backup-open')

    def test_login_csrf_and_post_required(self):
        self.assertEqual(Client().post(reverse('editor_sizes')).status_code, 302)
        self.assertEqual(self.client.get(reverse('editor_sizes')).status_code, 405)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        self.assertEqual(client.post(reverse('editor_sizes'), '{}', content_type='application/json').status_code, 403)
