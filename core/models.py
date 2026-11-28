from django.conf import settings
from django.db import models


class Domain(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="domains")
    name = models.CharField(max_length=80)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["user", "name"], name="uniq_domain_user_name")]
    def __str__(self): return self.name

class Project(models.Model):
    class Priority(models.TextChoices):
        LOW = "low", "低"
        NORMAL = "normal", "普通"
        HIGH = "high", "高"
        TOP = "top", "最重要"

    class Status(models.TextChoices):
        DOING = "doing", "进行中"
        DONE = "done", "已完成"
        CANCELLED = "cancelled", "已取消"
        PAUSED = "paused", "暂停"
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="projects")
    domain = models.ForeignKey(Domain, null=True, blank=True, on_delete=models.SET_NULL, related_name="projects")
    name = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    desired_outcome = models.TextField(blank=True)
    start_date = models.DateTimeField(null=True, blank=True)
    target_date = models.DateTimeField(null=True, blank=True)
    priority = models.CharField(max_length=8, choices=Priority.choices, default=Priority.NORMAL)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DOING)
    stage_goals = models.TextField(blank=True, help_text="每行一个阶段目标")
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-created_at"]
        verbose_name = "长期目标"
        verbose_name_plural = "长期目标"
    def __str__(self): return self.name

class Task(models.Model):
    class Priority(models.TextChoices):
        LOW = "low", "低"
        NORMAL = "normal", "普通"
        HIGH = "high", "高"
        TOP = "top", "最重要"
    class Status(models.TextChoices):
        DOING = "doing", "进行中"
        DONE = "done", "已完成"
        CANCELLED = "cancelled", "已取消"
        PAUSED = "paused", "暂停"
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tasks")
    project = models.ForeignKey(Project, null=True, blank=True, on_delete=models.SET_NULL, related_name="tasks", verbose_name="所属目标")
    weekly_plan = models.ForeignKey("WeeklyFocusTask", null=True, blank=True, on_delete=models.SET_NULL, related_name="tasks", verbose_name="所属周计划")
    domain = models.ForeignKey(Domain, null=True, blank=True, on_delete=models.SET_NULL, related_name="tasks")
    name = models.CharField(max_length=200)
    start_time = models.DateTimeField(null=True, blank=True, db_index=True)
    end_time = models.DateTimeField(null=True, blank=True)
    estimated_minutes = models.PositiveIntegerField(null=True, blank=True)
    actual_minutes = models.PositiveIntegerField(default=0)
    priority = models.CharField(max_length=8, choices=Priority.choices, default=Priority.NORMAL)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DOING)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        ordering = ["start_time", "-priority", "created_at"]
        verbose_name = "任务"
        verbose_name_plural = "任务"
    def __str__(self): return self.name

class TimeBlock(models.Model):
    class Period(models.TextChoices):
        MORNING = "morning", "早"
        NOON = "noon", "中"
        EVENING = "evening", "晚"
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="time_blocks")
    title = models.CharField(max_length=160)
    period = models.CharField(max_length=8, choices=Period.choices, default=Period.MORNING)
    start = models.TimeField(null=True, blank=True)
    end = models.TimeField(null=True, blank=True)
    end_next_day = models.BooleanField(default=False)
    notes = models.TextField(blank=True)
    class Meta: ordering = ["id"]

class CalendarEvent(models.Model):
    class Recurrence(models.TextChoices):
        NONE = "none", "不重复"
        WEEKLY = "weekly", "每周"
        MONTHLY = "monthly", "每月"

    class Status(models.TextChoices):
        DOING = "doing", "进行中"
        DONE = "done", "已完成"
        CANCELLED = "cancelled", "已取消"
        PAUSED = "paused", "暂停"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="calendar_events")
    title = models.CharField(max_length=180)
    event_date = models.DateField(db_index=True)
    start_time = models.TimeField(null=True, blank=True)
    priority = models.CharField(max_length=8, choices=Task.Priority.choices, default=Task.Priority.NORMAL)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DOING)
    recurrence = models.CharField(max_length=8, choices=Recurrence.choices, default=Recurrence.NONE)
    recurrence_day = models.PositiveSmallIntegerField(null=True, blank=True)
    series_id = models.UUIDField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["event_date", "start_time", "created_at"]
        constraints = [models.UniqueConstraint(fields=["user", "series_id", "event_date"], name="uniq_calendar_series_date")]
        verbose_name = "日历提醒"
        verbose_name_plural = "日历提醒"

    def __str__(self): return self.title


class Habit(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="habits")
    name = models.CharField(max_length=100)
    weekly_goal = models.PositiveSmallIntegerField(default=3)
    scheduled_time = models.TimeField(null=True, blank=True)
    duration_minutes = models.PositiveSmallIntegerField(null=True, blank=True)
    minimum_standard = models.CharField(max_length=80, blank=True)
    normal_standard = models.CharField(max_length=80, blank=True)
    full_standard = models.CharField(max_length=80, blank=True)
    extra_standard = models.CharField(max_length=80, blank=True)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["user", "name"], name="uniq_habit_user_name")]
    def __str__(self): return self.name

class HabitLog(models.Model):
    class Level(models.TextChoices):
        MINIMUM = "minimum", "最低标准"
        NORMAL = "normal", "正常标准"
        FULL = "full", "充分标准"
        EXTRA = "extra", "超常"
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="habit_logs")
    habit = models.ForeignKey(Habit, on_delete=models.CASCADE, related_name="logs")
    date = models.DateField(db_index=True)
    level = models.CharField(max_length=10, choices=Level.choices, default=Level.NORMAL)
    completed = models.BooleanField(default=True)
    notes = models.TextField(blank=True, verbose_name="收获与进度")
    note = models.CharField(max_length=240, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-date"]
        constraints = [models.UniqueConstraint(fields=["user", "habit", "date"], name="uniq_habit_log_user_day")]

class DailyReview(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="daily_reviews")
    date = models.DateField(db_index=True)
    completed = models.TextField(blank=True, verbose_name="今天真正完成了什么？")
    problem = models.TextField(blank=True, verbose_name="今天最大的问题是什么？")
    next_step = models.TextField(blank=True, verbose_name="明天最重要的下一步是什么？")
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ["-date"]
        constraints = [models.UniqueConstraint(fields=["user", "date"], name="uniq_daily_review_user_day")]

class WeeklyReview(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="weekly_reviews")
    week_start = models.DateField(db_index=True)
    focus = models.TextField(blank=True, verbose_name="本周重点")
    wins = models.TextField(blank=True, verbose_name="本周主要成果")
    delayed_tasks = models.TextField(blank=True, verbose_name="反复拖延的任务")
    overtime_tasks = models.TextField(blank=True, verbose_name="经常超时的任务")
    project_progress = models.TextField(blank=True, verbose_name="长期目标进度")
    habit_summary = models.TextField(blank=True, verbose_name="习惯完成情况")
    next_week = models.TextField(blank=True, verbose_name="下周最重要的两件事情")
    reflection = models.TextField(blank=True, verbose_name="本周反思")
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ["-week_start"]
        constraints = [models.UniqueConstraint(fields=["user", "week_start"], name="uniq_weekly_review_user_week")]

class WeeklyFocusTask(models.Model):
    class Priority(models.TextChoices):
        LOW = "low", "低"
        NORMAL = "normal", "普通"
        HIGH = "high", "高"
        TOP = "top", "最重要"
    class Status(models.TextChoices):
        DOING = "doing", "进行中"
        DONE = "done", "已完成"
        CANCELLED = "cancelled", "已取消"
        PAUSED = "paused", "暂停"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="weekly_focus_tasks")
    weekly_review = models.ForeignKey(WeeklyReview, on_delete=models.CASCADE, related_name="focus_tasks")
    project = models.ForeignKey(Project, null=True, blank=True, on_delete=models.SET_NULL, related_name="weekly_plans", verbose_name="所属目标")
    carried_from = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE, related_name="carried_copies")
    name = models.CharField(max_length=180)
    start_time = models.DateTimeField(null=True, blank=True)
    end_time = models.DateTimeField(null=True, blank=True)
    arrangement = models.TextField(blank=True)
    priority = models.CharField(max_length=8, choices=Priority.choices, default=Priority.NORMAL)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DOING)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["status", "created_at"]
        verbose_name = "周计划"
        verbose_name_plural = "周计划"
        constraints = [models.UniqueConstraint(fields=["carried_from"], condition=models.Q(carried_from__isnull=False), name="uniq_weekly_focus_carry_source")]
    def __str__(self): return self.name


class WeeklyFreeDay(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="weekly_free_days")
    week_start = models.DateField()
    date = models.DateField()
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "week_start"], name="uniq_weekly_free_day")]


class UserSetting(models.Model):
    class Theme(models.TextChoices):
        CHARCOAL = "charcoal", "深色 Charcoal"
        LIGHT = "light", "浅色"
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="life_setting")
    week_starts_monday = models.BooleanField(default=True)
    theme = models.CharField(max_length=12, choices=Theme.choices, default=Theme.CHARCOAL)
    navigation_order = models.CharField(max_length=255, blank=True)
    dashboard_order = models.CharField(max_length=255, blank=True)
    dashboard_visible = models.CharField(max_length=255, default="all", blank=True)
    dashboard_widths = models.TextField(blank=True, default="")
    reminder_days = models.PositiveSmallIntegerField(default=7)
    created_at = models.DateTimeField(auto_now_add=True)

class BlackboardNote(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blackboard_note")
    content = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "黑板"
        verbose_name_plural = "黑板"
