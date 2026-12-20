"""Account appearance: uploads, defaults, isolation and additive migration."""
import base64
from datetime import date
from io import BytesIO

from PIL import Image
from PIL.PngImagePlugin import PngInfo
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from .models import Habit, HabitLog, UserSetting


def icon_upload(name='icon.png', size=(80, 40)):
    image = Image.new('RGB', size, '#805ad5')
    output = BytesIO()
    info = PngInfo()
    info.add_text('Comment', 'synthetic private metadata')
    image.save(output, 'PNG', pnginfo=info)
    return SimpleUploadedFile(name, output.getvalue(), content_type='image/png')


class AppearanceTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='appearance-owner')
        self.other = get_user_model().objects.create_user(username='appearance-other')
        self.setting = UserSetting.objects.create(user=self.user)
        UserSetting.objects.create(user=self.other)
        self.client.force_login(self.user)

    def save(self, **data):
        return self.client.post(reverse('settings'), dict(action='appearance', **data))

    def test_invalid_image_or_text_does_not_partially_save(self):
        for data in ({'brand_upload': SimpleUploadedFile('bad.svg', b'<svg></svg>')},
                     {'brand_upload': SimpleUploadedFile('bad.png', b'not a PNG')},
                     {'brand_upload': SimpleUploadedFile('large.png', b'x' * (2 * 1024 * 1024 + 1))},
                     {'brand_upload': icon_upload(size=(2049, 1))},
                     {'display_name': 'x' * 25}, {'dashboard_tagline': 'x' * 81}):
            with self.subTest(fields=list(data)):
                response = self.save(**dict(display_name='unsaved', **data)) if 'display_name' not in data else self.save(**data)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context['appearance_form'].errors)
                self.setting.refresh_from_db()
                self.assertEqual((self.setting.display_name, self.setting.brand_icon), ('', ''))

    def test_icons_normalize_to_small_png_without_original_metadata(self):
        response = self.save(brand_upload=icon_upload(size=(500, 300)), habit_upload=icon_upload())
        self.assertEqual(response.url, reverse('settings') + '#appearance')
        self.setting.refresh_from_db()
        for value in (self.setting.brand_icon, self.setting.habit_icon):
            self.assertTrue(value.startswith('data:image/png;base64,'))
            raw = base64.b64decode(value.partition(',')[2])
            self.assertNotIn(b'synthetic private metadata', raw)
            with Image.open(BytesIO(raw)) as image:
                self.assertLessEqual(max(image.size), 256)
                self.assertEqual(image.format, 'PNG')

    def test_custom_name_tagline_and_icons_only_affect_own_account(self):
        self.save(display_name='My desk', dashboard_tagline='One thing today',
                  brand_upload=icon_upload(), habit_upload=icon_upload(), user=self.other.pk)
        habit = Habit.objects.create(user=self.user, name='test habit')
        HabitLog.objects.create(user=self.user, habit=habit, date=date.today(), completed=True)
        page = self.client.get(reverse('today'))
        for text in ('My desk', 'One thing today', 'data-custom-habit-icon'):
            self.assertContains(page, text)
        self.assertContains(self.client.get(reverse('tasks')), '任务中心 · My desk')
        self.client.force_login(self.other)
        page = self.client.get(reverse('today'))
        self.assertNotContains(page, 'My desk')
        self.assertNotContains(page, 'One thing today')
        self.assertNotContains(page, 'data-custom-habit-icon')
        self.assertContains(page, '今天，向前一步。')

    def test_text_edits_preserve_icons_and_resets_restore_defaults(self):
        self.save(brand_upload=icon_upload(), habit_upload=icon_upload())
        self.setting.refresh_from_db()
        previous = self.setting.brand_icon, self.setting.habit_icon
        self.save(display_name='New name', dashboard_tagline='New tagline')
        self.setting.refresh_from_db()
        self.assertEqual((self.setting.brand_icon, self.setting.habit_icon), previous)
        self.save(display_name='', dashboard_tagline='', reset_brand='on', reset_habit='on')
        self.setting.refresh_from_db()
        self.assertEqual((self.setting.display_name, self.setting.dashboard_tagline,
                          self.setting.brand_icon, self.setting.habit_icon), ('', '', '', ''))
        self.assertContains(self.client.get(reverse('today')), '今天，向前一步。')

    def test_upload_and_reset_conflict_is_rejected(self):
        response = self.save(brand_upload=icon_upload(), reset_brand='on')
        self.assertEqual(response.status_code, 200)
        self.assertIn('brand_upload', response.context['appearance_form'].errors)

    def test_text_is_escaped_and_theme_layout_saves_preserve_appearance(self):
        self.save(display_name='<script>x</script>', dashboard_tagline='<b>plain text</b>')
        self.client.post(reverse('settings'), {'action': 'theme', 'theme': 'light'})
        self.client.post(reverse('settings'), {'action': 'layout', 'navigation_order': 'tasks,today',
                                              'dashboard_order': 'blackboard', 'dashboard_visible': ['blackboard']})
        self.setting.refresh_from_db()
        self.assertEqual(self.setting.display_name, '<script>x</script>')
        self.assertEqual(self.setting.dashboard_tagline, '<b>plain text</b>')
        page = self.client.get(reverse('today'))
        self.assertContains(page, '&lt;script&gt;x&lt;/script&gt;')
        self.assertContains(page, '&lt;b&gt;plain text&lt;/b&gt;')
        self.assertNotContains(page, '<script>x</script>')

    def test_login_and_csrf_protect_appearance(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post(reverse('settings'), {'action': 'appearance'}).status_code, 403)
        client.force_login(self.user)
        self.assertEqual(client.post(reverse('settings'), {'action': 'appearance'}).status_code, 403)
        self.client.logout()
        self.assertEqual(self.save(display_name='not saved').status_code, 302)


class AppearanceMigrationTests(TransactionTestCase):
    def test_windows_preferences_preserve_existing_dark_theme_and_icons(self):
        executor = MigrationExecutor(connection)
        executor.migrate([('core', '0061_editor_sizes')])
        self.addCleanup(lambda: MigrationExecutor(connection).migrate([('core', '0063_user_avatar')]))
        old = executor.loader.project_state([('core', '0061_editor_sizes')]).apps
        user = old.get_model('auth', 'User').objects.create(username='existing-dark-owner')
        old.get_model('core', 'UserSetting').objects.create(user_id=user.pk, theme='charcoal', brand_icon='synthetic-existing-icon', editor_sizes={'blackboard-width': 600})
        MigrationExecutor(connection).migrate([('core', '0063_user_avatar')])
        setting = UserSetting.objects.get(user_id=user.pk)
        self.assertEqual((setting.theme, setting.brand_icon, setting.editor_sizes), ('charcoal', 'synthetic-existing-icon', {'blackboard-width': 600}))
        self.assertEqual((setting.dashboard_subtitle, setting.show_weekday, setting.bookmark_tip_dismissed), ('', True, False))

    def test_existing_settings_get_defaults_without_losing_theme_or_layout(self):
        executor = MigrationExecutor(connection)
        executor.migrate([('core', '0059_retire_domains')])
        self.addCleanup(lambda: MigrationExecutor(connection).migrate([('core', '0063_user_avatar')]))
        old = executor.loader.project_state([('core', '0059_retire_domains')]).apps
        user = old.get_model('auth', 'User').objects.create(username='old-appearance-owner')
        old.get_model('core', 'UserSetting').objects.create(user_id=user.pk, theme='light',
                navigation_order='tasks,today', dashboard_visible='blackboard', dashboard_widths='{"blackboard":"full"}')
        MigrationExecutor(connection).migrate([('core', '0060_user_appearance')])
        migrated = MigrationExecutor(connection).loader.project_state([('core', '0060_user_appearance')]).apps
        setting = migrated.get_model('core', 'UserSetting').objects.get(user_id=user.pk)
        self.assertEqual((setting.display_name, setting.dashboard_tagline, setting.brand_icon, setting.habit_icon), ('', '', '', ''))
        self.assertEqual((setting.theme, setting.navigation_order, setting.dashboard_visible,
                          setting.dashboard_widths), ('light', 'tasks,today', 'blackboard', '{"blackboard":"full"}'))
