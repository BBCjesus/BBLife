"""Domain removal: public UI, current schema and a real synthetic 0058 -> 0059 upgrade."""
from datetime import date

from django.apps import apps
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.exceptions import FieldDoesNotExist
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from .models import Project, Task


class DomainRetirementTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='retirement-owner')
        self.client.force_login(self.user)

    def test_model_fields_admin_and_routes_are_removed(self):
        with self.assertRaises(LookupError):
            apps.get_model('core', 'Domain')
        for model in (Project, Task):
            with self.assertRaises(FieldDoesNotExist):
                model._meta.get_field('domain')
        self.assertNotIn('domain', {model._meta.model_name for model in admin.site._registry})
        for path in ('/settings/domains/', '/settings/domains/1/delete/'):
            for method in (self.client.get, self.client.post):
                self.assertEqual(method(path).status_code, 404)
        for name in ('settings', 'tasks', 'projects'):
            response = self.client.get(reverse(name))
            self.assertNotContains(response, 'name="domain"')
            self.assertNotContains(response, '领域管理')

    def test_goal_and_task_creation_and_editing_still_work(self):
        self.assertRedirects(self.client.post(reverse('projects'),
            {'name': 'new goal', 'priority': 'normal', 'status': 'doing'}), reverse('projects'))
        project = Project.objects.get(user=self.user)
        self.assertRedirects(self.client.post(reverse('tasks'),
            {'name': 'new task', 'project': project.pk, 'priority': 'normal', 'status': 'doing',
             'actual_minutes': 12, 'estimated_minutes': 30}), reverse('tasks'))
        task = Task.objects.get(user=self.user)
        self.assertRedirects(self.client.post(reverse('task_edit', args=[task.pk]),
            {'name': 'edited task', 'project': project.pk, 'priority': 'normal', 'status': 'doing',
             'actual_minutes': 12, 'estimated_minutes': 30, 'notes': 'kept notes'}), reverse('tasks'))
        task.refresh_from_db()
        self.assertEqual((task.project_id, task.notes), (project.pk, 'kept notes'))


class DomainMigrationTests(TransactionTestCase):
    def test_0058_to_0059_removes_classification_and_preserves_core_data(self):
        executor = MigrationExecutor(connection)
        executor.migrate([('core', '0058_retire_legacy_domains')])
        self.addCleanup(lambda: MigrationExecutor(connection).migrate([('core', '0061_editor_sizes')]))
        old = executor.loader.project_state([('core', '0058_retire_legacy_domains')]).apps
        user = old.get_model('auth', 'User').objects.create(username='synthetic-old-owner')
        domain = old.get_model('core', 'Domain').objects.create(user_id=user.pk, name='retired domain')
        project = old.get_model('core', 'Project').objects.create(user_id=user.pk, domain_id=domain.pk, name='kept goal')
        review = old.get_model('core', 'WeeklyReview').objects.create(user_id=user.pk, week_start=date(2026, 11, 30), wins='kept review')
        plan = old.get_model('core', 'WeeklyFocusTask').objects.create(user_id=user.pk, project_id=project.pk,
                weekly_review_id=review.pk, name='kept plan')
        task = old.get_model('core', 'Task').objects.create(user_id=user.pk, project_id=project.pk,
                weekly_plan_id=plan.pk, domain_id=domain.pk, name='kept task', notes='kept task notes',
                actual_minutes=12, estimated_minutes=30)
        habit = old.get_model('core', 'Habit').objects.create(user_id=user.pk, name='kept habit')
        log = old.get_model('core', 'HabitLog').objects.create(user_id=user.pk, habit_id=habit.pk,
                date=date(2026, 12, 2), note='legacy note', notes='current notes')
        board = old.get_model('core', 'BlackboardNote').objects.create(user_id=user.pk, content='kept board')
        MigrationExecutor(connection).migrate([('core', '0059_retire_domains')])
        self.assertNotIn('core_domain', connection.introspection.table_names())
        for table in ('core_project', 'core_task'):
            with connection.cursor() as cursor:
                self.assertNotIn('domain_id', {column.name for column in connection.introspection.get_table_description(cursor, table)})
        kept = Task.objects.get(pk=task.pk)
        self.assertEqual((kept.user_id, kept.project_id, kept.weekly_plan_id), (user.pk, project.pk, plan.pk))
        self.assertEqual((kept.name, kept.notes, kept.actual_minutes, kept.estimated_minutes),
                         ('kept task', 'kept task notes', 12, 30))
        self.assertEqual(Project.objects.get(pk=project.pk).name, 'kept goal')
        self.assertEqual(apps.get_model('core', 'HabitLog').objects.get(pk=log.pk).notes, 'current notes')
        self.assertEqual(apps.get_model('core', 'HabitLog').objects.get(pk=log.pk).note, 'legacy note')
        self.assertEqual(apps.get_model('core', 'BlackboardNote').objects.get(pk=board.pk).content, 'kept board')
        self.assertEqual(apps.get_model('core', 'WeeklyReview').objects.get(pk=review.pk).wins, 'kept review')
        with connection.cursor() as cursor:
            cursor.execute('PRAGMA foreign_key_check')
            self.assertEqual(cursor.fetchall(), [])
