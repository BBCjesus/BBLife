"""D1.3 core behavior and browser export regression contracts."""
import copy
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import NoReverseMatch, reverse

from .browser_backup_format import MAX_BYTES
from .models import BlackboardNote, UserSetting
from .test_browser_extract import snapshot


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
    def setUp(self):
        self.user=get_user_model().objects.create_user(username='backup-owner')
        self.client.force_login(self.user)
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.override=override_settings(BASE_DIR=Path(self.temp.name)); self.override.enable(); self.addCleanup(self.override.disable)
        self.s=snapshot(); self.s['account']=str(self.user.pk)
        self.s['localStorage']={f'bblife:blackboard-draft:{self.user.pk}':'synthetic core','bblife:review-height:weekly-reflection':'300'}
        self.s['sessionStorage']={}

    def post(self,s=None,reason='manual',client=None):
        return (client or self.client).post(reverse('browser_backup'),json.dumps({'snapshot':self.s if s is None else s,'reason':reason}),content_type='application/json')

    def test_core_v1_is_written_atomically_and_pre_restore_is_retained(self):
        for reason in ('manual','pre-restore','pre-restore'):
            response=self.post(reason=reason); self.assertEqual(response.status_code,200); self.assertTrue(response.json()['ok'])
        files=list(Path(self.temp.name).rglob('*.json')); self.assertEqual(len(files),3)
        self.assertFalse(list(Path(self.temp.name).rglob('.incomplete-*')))
        for file in files: self.assertEqual(json.loads(file.read_text('utf-8'))['snapshot'],self.s)

    def test_explicit_backup_root_does_not_write_under_app(self):
        root = Path(self.temp.name) / "exports"
        with override_settings(BROWSER_BACKUP_ROOT=root):
            self.assertEqual(self.post().status_code, 200)
        self.assertEqual(len(list(root.rglob("*.json"))), 1)
        self.assertFalse((Path(self.temp.name) / ".browser-backups").exists())

    def test_invalid_account_key_legacy_data_and_identity_are_rejected(self):
        for field,value in [('account','foreign'),('profile','invalid'),('tab','invalid'),('indexedDB',{})]:
            bad=copy.deepcopy(self.s); bad[field]=value
            with self.subTest(field=field): self.assertEqual(self.post(bad).status_code,400)
        for key in ('bb-smoking.v1.user.'+str(self.user.pk),'bblife:blackboard-draft:foreign','xiaobei-history','bblife:review-height:fat-loss-diet','token'):
            bad=copy.deepcopy(self.s); bad['localStorage'][key]='synthetic'
            with self.subTest(key=key): self.assertEqual(self.post(bad).status_code,400)
        self.assertFalse(list(Path(self.temp.name).rglob('*.json')))

    def test_login_post_and_csrf_are_required(self):
        anonymous=Client(); self.assertEqual(self.post(client=anonymous).status_code,302)
        self.assertEqual(self.client.get(reverse('browser_backup')).status_code,405)
        client=Client(enforce_csrf_checks=True); client.force_login(self.user)
        self.assertEqual(self.post(client=client).status_code,403)

    def test_size_invalid_json_and_reason_are_rejected(self):
        with patch('core.browser_backup.MAX_BYTES',16): self.assertEqual(self.post().status_code,413)
        self.assertEqual(self.post(reason='unknown').status_code,400)
        self.assertEqual(self.client.post(reverse('browser_backup'),'{',content_type='application/json').status_code,400)

    def test_symlink_is_rejected_before_write(self):
        original=Path.is_symlink
        with patch.object(Path,'is_symlink',lambda p: p.name=='.browser-backups' or original(p)):
            self.assertEqual(self.post().status_code,409)
        self.assertFalse(list(Path(self.temp.name).rglob('*.json')))
