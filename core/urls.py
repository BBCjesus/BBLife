from django.urls import path
from django.views.generic import RedirectView
from . import fat_loss_views, browser_backup, garden_issues, garden_views, notes_views, views

urlpatterns = [
    path("life-center/exercise-health/fat-loss/", fat_loss_views.fat_loss, name="fat_loss"),
    path("browser-backup/", browser_backup.browser_backup, name="browser_backup"),
    path("life-center/notes/", notes_views.notes_home, name="notes_home"),
    path("life-center/notes/save/", notes_views.notes_save, name="notes_save"),
    path("life-center/garden/", garden_views.garden_home, name="garden_home"),
    path("life-center/garden/issues/", garden_issues.garden_issues, name="garden_issues"),
    path("life-center/garden/issues/new/", garden_issues.garden_issue_new, name="garden_issue_new"),
    path("life-center/garden/issues/<int:pk>/", garden_issues.garden_issue_detail, name="garden_issue_detail"),
    path("life-center/garden/issues/<int:pk>/edit/", garden_issues.garden_issue_edit, name="garden_issue_edit"),
    path("life-center/garden/issues/<int:pk>/delete/", garden_issues.garden_issue_delete, name="garden_issue_delete"),
    path("life-center/garden/issues/<int:pk>/updates/<int:update_pk>/edit/", garden_issues.garden_issue_edit, name="garden_issue_update_edit"),
    path("life-center/garden/guide/<slug:species>/", garden_views.garden_guide, name="garden_guide"),
    path("life-center/garden/new/", garden_views.garden_edit, name="garden_new"),
    path("life-center/garden/pots/<int:pk>/", garden_views.garden_pot, name="garden_pot"),
    path("life-center/garden/pots/<int:pk>/edit/", garden_views.garden_edit, name="garden_edit"),
    path("life-center/garden/pots/<int:pk>/delete/", garden_views.garden_delete, name="garden_delete"),
    path("life-center/garden/pots/<int:pk>/photo/", garden_views.garden_photo, name="garden_photo"),
    path("life-center/garden/pots/<int:pk>/reminders/<slug:kind>/", garden_views.garden_reminder, name="garden_reminder"),
    path("life-center/garden/reminders/<int:pk>/record/", garden_views.garden_record, name="garden_record"),
    path("accounts/login/", views.login_view, name="login"), path("accounts/logout/", views.logout_view, name="logout"),
    path("", views.today, name="today"), path("blackboard/", views.blackboard_note_save, name="blackboard_note_save"), path("week/", views.week_plan, name="week"), path("week/plans/new/", views.weekly_focus_create, name="weekly_plan_create"), path("week/plans/<int:pk>/edit/", views.weekly_focus_edit, name="weekly_plan_edit"), path("week/plans/<int:pk>/delete/", views.weekly_focus_delete, name="weekly_plan_delete"), path("week/focus/<int:pk>/toggle/", views.weekly_focus_toggle, name="weekly_focus_toggle"), path("time-planning/", views.time_planning, name="time_planning"), path("calendar-events/new/", views.calendar_event_create, name="calendar_event_create"), path("calendar-events/<int:pk>/edit/", views.calendar_event_edit, name="calendar_event_edit"), path("calendar-events/<int:pk>/delete/", views.calendar_event_delete, name="calendar_event_delete"), path("calendar-events/<int:pk>/toggle/", views.calendar_event_toggle, name="calendar_event_toggle"), path("time-blocks/<int:pk>/edit/", views.time_block_edit, name="time_block_edit"), path("time-blocks/<int:pk>/quick-edit/", views.time_block_quick_edit, name="time_block_quick_edit"), path("time-blocks/<int:pk>/delete/", views.time_block_delete, name="time_block_delete"), path("tools/", RedirectView.as_view(pattern_name="life_center", permanent=False)),
    path("life-center/", views.life_center, name="life_center"), path("life-center/bb-smoking/", views.bb_smoking, name="bb_smoking"), path("life-center/bb-smoking/state/", views.bb_smoking_state, name="bb_smoking_state"), path("life-center/exercise-health/", views.exercise_health, name="exercise_health"), path("life-center/finance-records/", views.finance_records, name="finance_records"), path("life-center/finance-records/<str:kind>/<int:pk>/edit/", views.finance_record_edit, name="finance_record_edit"), path("life-center/finance-records/<str:kind>/<int:pk>/delete/", views.finance_record_delete, name="finance_record_delete"),
    path("tasks/", views.tasks, name="tasks"), path("tasks/<int:pk>/edit/", views.task_edit, name="task_edit"),
    path("tasks/<int:pk>/delete/", views.task_delete, name="task_delete"), path("tasks/<int:pk>/toggle/", views.task_toggle, name="task_toggle"),
    path("projects/", views.projects, name="projects"), path("projects/<int:pk>/edit/", views.project_edit, name="project_edit"), path("projects/<int:pk>/delete/", views.project_delete, name="project_delete"),
    path("habits/", views.habits, name="habits"), path("habits/<int:pk>/edit/", views.habit_edit, name="habit_edit"), path("habits/<int:pk>/delete/", views.habit_delete, name="habit_delete"), path("habits/<int:pk>/log/", views.habit_log, name="habit_log"), path("habits/<int:pk>/daily-note/", views.habit_daily_note, name="habit_daily_note"),
    path("reviews/", views.reviews, name="reviews"), path("reviews/daily/", views.daily_review, name="daily_review"), path("reviews/weekly/", views.weekly_review, name="weekly_review"),
    path("settings/", views.settings_page, name="settings"), path("settings/domains/", views.domains, name="domains"), path("settings/domains/<int:pk>/delete/", views.domain_delete, name="domain_delete"),
]
