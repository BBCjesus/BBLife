"""Second-round source preview regression; all accounts and data are synthetic."""
import json
from pathlib import Path
import tempfile

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from config.startup_diagnostics import record_failure
from .models import UserSetting
from .test_appearance import icon_upload


class WindowsRoundTwoTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='preview-owner', password='1')
        self.setting = UserSetting.objects.create(user=self.user)
        self.client.force_login(self.user)

    def test_new_second_account_is_disabled_but_existing_account_can_login(self):
        for method in (self.client.get, self.client.post):
            self.assertEqual(method(reverse('account_create'), {'username': 'blocked', 'password1': '1', 'password2': '1', 'current_password': '1'}).status_code, 403)
        self.assertEqual(get_user_model().objects.count(), 1)
        self.assertNotContains(self.client.get(reverse('settings')), '另一个本地账户')
        get_user_model().objects.create_user(username='existing-second', password='2')
        self.client.logout()
        self.assertTrue(self.client.login(username='existing-second', password='2'))

    def test_avatar_saved_independently_and_reset_restores_initial(self):
        page = self.client.get(reverse('settings'))
        self.assertContains(page, '<span data-avatar-fallback>P</span>', html=True)
        self.assertContains(self.client.get(reverse('today')), '<span class="avatar">P</span>', html=True)
        self.setting.brand_icon = 'synthetic-existing-brand'
        self.setting.save()
        response = self.client.post(reverse('settings'), {'action': 'appearance', 'show_weekday': 'on', 'avatar_upload': icon_upload()})
        self.assertEqual(response.status_code, 302)
        self.setting.refresh_from_db()
        self.assertTrue(self.setting.avatar_icon.startswith('data:image/png;base64,'))
        self.assertEqual(self.setting.brand_icon, 'synthetic-existing-brand')
        self.assertContains(self.client.get(reverse('today')), 'alt="个人头像"')
        self.client.post(reverse('settings'), {'action': 'appearance', 'reset_avatar': 'on'})
        self.setting.refresh_from_db()
        self.assertEqual(self.setting.avatar_icon, '')
        self.assertEqual(self.setting.brand_icon, 'synthetic-existing-brand')
        self.assertContains(self.client.get(reverse('today')), '<span class="avatar">P</span>', html=True)

    def test_avatar_invalid_upload_keeps_saved_image(self):
        self.client.post(reverse('settings'), {'action': 'appearance', 'avatar_upload': icon_upload()})
        self.setting.refresh_from_db()
        before = self.setting.avatar_icon
        from django.core.files.uploadedfile import SimpleUploadedFile
        response = self.client.post(reverse('settings'), {'action': 'appearance', 'avatar_upload': SimpleUploadedFile('bad.png', b'not an image')})
        self.assertEqual(response.status_code, 200)
        self.setting.refresh_from_db()
        self.assertEqual(self.setting.avatar_icon, before)

    def test_new_data_copy_and_crop_instructions_match_controls(self):
        page = self.client.get(reverse('settings'))
        for text in ('导出数据', '导入数据', '撤销上次导入', '重置居中', '个人头像', 'weekday-toggle'):
            self.assertContains(page, text)
        for text in ('水平位置', '垂直位置', '下次启动使用所选目录', '导入备份到新目录'):
            self.assertNotContains(page, text)
        self.assertNotContains(self.client.get(reverse('today')), '格式与快捷键')

    def test_diagnostics_exclude_exception_values(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'logs').mkdir()
            try:
                raise ValueError('synthetic-private-value-not-for-log')
            except ValueError as error:
                path = record_failure(root, 'Django 初始化', error)
            text = path.read_text(encoding='utf-8')
            self.assertNotIn('synthetic-private-value-not-for-log', text)
            self.assertEqual(json.loads(text)['exception_type'], 'ValueError')
