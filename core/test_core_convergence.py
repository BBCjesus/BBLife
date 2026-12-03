"""D1.3 core behavior and browser export regression contracts."""
from pathlib import Path
import tempfile

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import NoReverseMatch, reverse

from .models import BlackboardNote, UserSetting


class CoreConvergenceTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='convergence-owner')
        self.client.force_login(self.user)

    def test_all_retired_routes_and_tools_are_absent(self):
        for name in ('fat_loss', 'life_center', 'notes_home', 'notes_save', 'bb_smoking', 'bb_smoking_state', 'finance_records', 'finance_record_edit', 'finance_record_delete', 'exercise_health', 'garden_home', 'garden_issues', 'garden_issue_new', 'garden_issue_detail', 'garden_issue_edit', 'garden_issue_delete', 'garden_issue_update_edit', 'garden_guide', 'garden_new', 'garden_pot', 'garden_edit', 'garden_delete', 'garden_photo', 'garden_reminder', 'garden_record'):
            with self.subTest(name=name), self.assertRaises(NoReverseMatch): reverse(name)
        for path in ('/tools/', '/life-center/', '/life-center/notes/', '/life-center/bb-smoking/state/', '/life-center/exercise-health/fat-loss/'):
            with self.subTest(path=path): self.assertEqual(self.client.get(path).status_code,404)

    def test_old_layout_ids_are_filtered_without_rewriting_saved_values(self):
        setting=UserSetting.objects.create(user=self.user,navigation_order='life_center,today',dashboard_order='fat_loss,blackboard,tasks',dashboard_visible='fat_loss,blackboard',dashboard_widths='{"blackboard":"full","fat_loss":"half"}')
        for page in ('today','settings'):
            response=self.client.get(reverse(page))
            self.assertEqual(response.status_code,200)
            self.assertNotContains(response,'data-dashboard-item="fat_loss"')
            self.assertNotContains(response,'生活中心')
            self.assertNotContains(response,'100 天减脂计划')
        setting.refresh_from_db()
        self.assertEqual(setting.dashboard_order,'fat_loss,blackboard,tasks')
        self.assertEqual(setting.dashboard_visible,'fat_loss,blackboard')
        self.assertContains(self.client.get(reverse('today')),'data-dashboard-visible="blackboard"')

    def test_blackboard_rejects_foreign_overwrite_and_sanitizes_rich_text(self):
        other=get_user_model().objects.create_user(username='convergence-other')
        BlackboardNote.objects.create(user=other,content='other-owned')
        response=self.client.post(reverse('blackboard_note_save'),{'content':'<p>safe</p><script>alert(1)</script><img src=x onerror=alert(1)>','user':other.pk},HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code,200)
        self.assertEqual(BlackboardNote.objects.get(user=other).content,'other-owned')
        content=BlackboardNote.objects.get(user=self.user).content
        self.assertNotIn('<script',content); self.assertNotIn('onerror',content)


class CoreBrowserBackupTests(TestCase):
    def test_retired_endpoint_does_not_write_drafts(self):
        user = get_user_model().objects.create_user(username='backup-owner')
        self.client.force_login(user)
        with tempfile.TemporaryDirectory() as directory, override_settings(BROWSER_BACKUP_ROOT=Path(directory)):
            response = self.client.post(reverse('browser_backup'), '{}', content_type='application/json')
            self.assertEqual(response.status_code, 410)
            self.assertFalse(list(Path(directory).iterdir()))
