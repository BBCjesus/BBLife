"""Focused settings navigation, release information and form continuity."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
import json

from config.version import VERSION
from .models import UserSetting


class SettingsPageTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='settings-preview-owner')
        self.client.force_login(self.user)

    def test_blackboard_defaults_to_full_row_and_manual_half_width_is_preserved(self):
        response = self.client.get(reverse('today'))
        self.assertEqual(json.loads(response.context['dashboard_widths_json'])['blackboard'], 'full')
        setting, _ = UserSetting.objects.get_or_create(user=self.user)
        setting.dashboard_widths = json.dumps({'blackboard': 'half'})
        setting.save(update_fields=['dashboard_widths'])
        response = self.client.get(reverse('today'))
        self.assertEqual(json.loads(response.context['dashboard_widths_json'])['blackboard'], 'half')
        response = self.client.get(reverse('settings'))
        blackboard = next(item for item in response.context['dashboard_items'] if item['id'] == 'blackboard')
        self.assertTrue(blackboard['resizable'])
        self.assertEqual(blackboard['width'], 'half')

    def test_categories_release_information_and_existing_controls(self):
        response = self.client.get(reverse('settings'))
        for section in ('account', 'appearance', 'workspace', 'data', 'about'):
            self.assertContains(response, f'data-settings-tab="{section}"')
            self.assertContains(response, f'data-settings-panel="{section}"')
        for text in (VERSION, '导出数据', '查看导出步骤', '导入数据', '查看导入步骤',
                     'BBLife 免费使用许可', 'ZPL-2.1', '/static/core/licenses/python.txt',
                     '/static/core/licenses/waitress.txt', '/static/core/licenses/whitenoise.txt',
                     '联系我们', 'href="https://www.bbchaos.com"', 'www.bbchaos.com',
                     'mailto:bbchaos@yeah.net', 'https://github.com/BBCjesus/BBLife',
                     'id="layout-settings-form"', 'data-sortable-list="dashboard_order"'):
            self.assertContains(response, text)
        self.assertNotContains(response, 'settings-grid')
        self.assertNotContains(response, '开发预览版，尚未公开发行。')
        self.assertNotContains(response, '/settings/domains/')

    def test_theme_save_returns_to_appearance(self):
        response = self.client.post(reverse('settings'),
                                    {'action': 'theme', 'theme': 'light', 'settings_section': 'appearance'})
        self.assertEqual(response.url, reverse('settings') + '#appearance')
        self.assertEqual(UserSetting.objects.get(user=self.user).theme, 'light')

    def test_layout_save_returns_to_workspace_and_keeps_visibility_and_widths(self):
        response = self.client.post(reverse('settings'), {'action': 'layout', 'settings_section': 'workspace',
            'navigation_order': 'tasks,today', 'dashboard_order': 'blackboard,stats',
            'dashboard_visible': ['blackboard'], 'dashboard_width_blackboard': 'full'})
        self.assertEqual(response.url, reverse('settings') + '#workspace')
        setting = UserSetting.objects.get(user=self.user)
        self.assertTrue(setting.navigation_order.startswith('tasks,today'))
        self.assertEqual(setting.dashboard_visible, 'blackboard')
        self.assertIn('"blackboard": "full"', setting.dashboard_widths)

    def test_unknown_post_does_not_redirect_to_untrusted_section(self):
        response = self.client.post(reverse('settings'), {'settings_section': '//example.invalid'})
        self.assertEqual(response.url, reverse('settings'))
