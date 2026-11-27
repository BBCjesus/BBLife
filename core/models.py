from django.conf import settings
from django.db import models

from .garden_catalog import PLANTS

class FatLossPlan(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="fat_loss_plan")
    project = models.ForeignKey("Project", null=True, blank=True, on_delete=models.SET_NULL, related_name="fat_loss_plans")
    habits = models.ManyToManyField("Habit", blank=True, related_name="fat_loss_plans")
    start_date = models.DateField(verbose_name="开始日期")
    initial_weight = models.DecimalField(max_digits=5, decimal_places=1, verbose_name="起始体重（kg）")
    target_weight = models.DecimalField(max_digits=5, decimal_places=1, verbose_name="目标体重（kg）")
    diet_strategy = models.TextField(blank=True, verbose_name="饮食策略")
    exercise_strategy = models.TextField(blank=True, verbose_name="运动策略")

class FatLossMeasurement(models.Model):
    plan = models.ForeignKey(FatLossPlan, on_delete=models.CASCADE, related_name="measurements")
    date = models.DateField(verbose_name="记录日期")
    weight = models.DecimalField(max_digits=5, decimal_places=1, verbose_name="体重（kg）")
    waist = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True, verbose_name="腰围（cm，可选）")

    class Meta:
        ordering = ["date"]
        constraints = [models.UniqueConstraint(fields=["plan", "date"], name="uniq_fat_loss_measurement_day")]

class FatLossWeek(models.Model):
    plan = models.ForeignKey(FatLossPlan, on_delete=models.CASCADE, related_name="health_weeks")
    week_start = models.DateField()
    target_weight = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True, verbose_name="本周目标体重（kg）")
    diet_plan = models.TextField(blank=True, verbose_name="本周饮食安排")
    diet_low = models.TextField(blank=True, verbose_name="低碳日")
    diet_high = models.TextField(blank=True, verbose_name="高碳日")
    diet_free = models.TextField(blank=True, verbose_name="放纵日")
    anaerobic_target = models.PositiveSmallIntegerField(default=3, verbose_name="本周无氧目标（次）")
    anaerobic_projects = models.TextField(blank=True, verbose_name="本周无氧项目")
    aerobic_target = models.PositiveSmallIntegerField(default=1, verbose_name="本周有氧目标（次）")
    aerobic_projects = models.TextField(blank=True, verbose_name="本周有氧项目")
    review_weight = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True, verbose_name="体重（kg）")
    exercise_review = models.TextField(blank=True, verbose_name="运动完成情况")
    diet_review = models.TextField(blank=True, verbose_name="饮食完成情况")
    adjustment = models.TextField(blank=True, verbose_name="调整")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["plan", "week_start"], name="uniq_fat_loss_week")]

class FatLossDay(models.Model):
    class DietType(models.TextChoices):
        LOW = "low", "低碳日"
        HIGH = "high", "高碳日"
        NORMAL = "normal", "正常日"
        FREE = "free", "放纵日"

    week = models.ForeignKey(FatLossWeek, on_delete=models.CASCADE, related_name="days")
    date = models.DateField()
    diet_type = models.CharField(max_length=8, choices=DietType.choices, blank=True)
    diet = models.TextField(blank=True, verbose_name="饮食安排／实际记录")
    exercise = models.TextField(blank=True, verbose_name="运动安排／实际记录")
    diet_done = models.BooleanField(default=False, verbose_name="饮食按计划完成")
    anaerobic_done = models.BooleanField(default=False, verbose_name="无氧完成 1 次")
    aerobic_done = models.BooleanField(default=False, verbose_name="有氧完成 1 次")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["week", "date"], name="uniq_fat_loss_day")]

class SmokingRoomState(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="smoking_room_state")
    data = models.JSONField(default=dict)
    revision = models.PositiveIntegerField(default=1)
    updated_at = models.DateTimeField(auto_now=True)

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

class TimeLog(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="time_logs")
    task = models.ForeignKey(Task, null=True, blank=True, on_delete=models.SET_NULL, related_name="time_logs")
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    minutes = models.PositiveIntegerField(default=0)
    note = models.CharField(max_length=240, blank=True)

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

class PeriodReview(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="period_reviews")
    title = models.CharField(max_length=120)
    start_date = models.DateField()
    end_date = models.DateField()
    content = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta: ordering = ["-end_date"]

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
    tool_order = models.CharField(max_length=255, blank=True)
    reminder_days = models.PositiveSmallIntegerField(default=7)
    created_at = models.DateTimeField(auto_now_add=True)

class BlackboardNote(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blackboard_note")
    content = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "黑板"
        verbose_name_plural = "黑板"

class MealEntry(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="meal_entries")
    date = models.DateField(db_index=True)
    meal_number = models.PositiveSmallIntegerField()
    meal_time = models.TimeField(null=True, blank=True)
    food = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["meal_number"]
        constraints = [models.UniqueConstraint(fields=["user", "date", "meal_number"], name="uniq_meal_user_day_slot")]

class CustomExerciseType(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="custom_exercise_types")
    name = models.CharField(max_length=80)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["user", "name"], name="uniq_custom_exercise_type_user_name")]

    def __str__(self): return self.name

class ExerciseCategory(models.Model):
    class Kind(models.TextChoices):
        AEROBIC = "aerobic", "有氧"
        ANAEROBIC = "anaerobic", "无氧"
        CUSTOM = "custom", "自定义分类"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="exercise_categories")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    custom_type = models.ForeignKey(CustomExerciseType, null=True, blank=True, on_delete=models.CASCADE, related_name="categories")
    name = models.CharField(max_length=80)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["kind", "name"]
        constraints = [
            models.UniqueConstraint(fields=["user", "kind", "name"], condition=models.Q(custom_type__isnull=True), name="uniq_exercise_category_user_kind_name"),
            models.UniqueConstraint(fields=["user", "custom_type", "name"], condition=models.Q(custom_type__isnull=False), name="uniq_custom_exercise_category_user_type_name"),
        ]

    def __str__(self): return self.name

class ExerciseLog(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="exercise_logs")
    date = models.DateField(db_index=True)
    category = models.ForeignKey(ExerciseCategory, null=True, blank=True, on_delete=models.SET_NULL, related_name="logs")
    category_name_snapshot = models.CharField(max_length=80, blank=True)
    category_type_snapshot = models.CharField(max_length=80, blank=True)
    duration_minutes = models.PositiveSmallIntegerField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def save(self, *args, **kwargs):
        if self.category_id:
            category = self.category if "category" in self._state.fields_cache else ExerciseCategory.objects.select_related("custom_type").get(pk=self.category_id)
            self.category_name_snapshot = category.name
            self.category_type_snapshot = category.custom_type.name if category.custom_type_id else category.get_kind_display()
        super().save(*args, **kwargs)


class FinanceBalanceSnapshot(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="finance_balances")
    date = models.DateField(db_index=True)
    industrial_bank = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name="工商")
    construction_bank = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name="建行")
    stocks = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name="股票")
    binance = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name="币安")
    other = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name="其他")
    notes = models.TextField(blank=True, verbose_name="备注")
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def total(self):
        return self.industrial_bank + self.construction_bank + self.stocks + self.binance + self.other

    class Meta:
        ordering = ["-date", "-created_at"]
        verbose_name = "资金记录"
        verbose_name_plural = "资金记录"


class FinanceDebt(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="finance_debts")
    date = models.DateField(db_index=True)
    creditor = models.CharField(max_length=100, verbose_name="债主")
    amount = models.DecimalField(max_digits=14, decimal_places=2, verbose_name="金额")
    interest_rate = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True, verbose_name="利率（%）")
    due_date = models.DateField(null=True, blank=True, verbose_name="到期日")
    notes = models.TextField(blank=True, verbose_name="备注")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "due_date", "creditor"]
        verbose_name = "负债记录"
        verbose_name_plural = "负债记录"


class FinanceIncome(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="finance_incomes")
    date = models.DateField(db_index=True)
    work = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name="工作")
    side_business = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name="副业")
    game = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name="游戏")
    notes = models.TextField(blank=True, verbose_name="备注")
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def total(self):
        return self.work + self.side_business + self.game

    class Meta:
        ordering = ["-date", "-created_at"]
        verbose_name = "收入记录"
        verbose_name_plural = "收入记录"


class FinanceMonthlyExpense(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="finance_monthly_expenses")
    month = models.DateField(db_index=True, verbose_name="月份")
    tobacco = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name="烟")
    dining = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name="餐饮")
    housing = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name="房屋")
    vehicle = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name="车辆")
    shopping = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name="购物")
    other = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name="其他")
    notes = models.TextField(blank=True, verbose_name="备注")
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def total(self):
        return self.tobacco + self.dining + self.housing + self.vehicle + self.shopping + self.other

    class Meta:
        ordering = ["-month", "-created_at"]
        verbose_name = "月开销记录"
        verbose_name_plural = "月开销记录"


class FinanceNetWorth(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="finance_net_worth_records")
    date = models.DateField(db_index=True)
    notes = models.TextField(blank=True, verbose_name="备注")
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def funds(self):
        snapshot = FinanceBalanceSnapshot.objects.filter(user=self.user, date__lte=self.date).first()
        return snapshot.total if snapshot else 0

    @property
    def debts(self):
        latest_date = FinanceDebt.objects.filter(user=self.user, date__lte=self.date).aggregate(latest=models.Max("date"))["latest"]
        if latest_date is None:
            return 0
        return FinanceDebt.objects.filter(user=self.user, date=latest_date).aggregate(total=models.Sum("amount"))["total"] or 0

    @property
    def net_worth(self):
        return self.funds - self.debts

    class Meta:
        ordering = ["-date", "-created_at"]
        verbose_name = "净资产记录"
        verbose_name_plural = "净资产记录"

class GardenPot(models.Model):
    class Method(models.TextChoices):
        SOIL = "soil", "土培 / 介质"
        WATER = "water", "水培"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="garden_pots")
    species = models.CharField(max_length=24)
    name = models.CharField(max_length=80, blank=True)
    location = models.CharField(max_length=80, blank=True)
    method = models.CharField(max_length=8, choices=Method.choices, default=Method.SOIL)
    notes = models.TextField(blank=True, max_length=1000)
    photo_type = models.CharField(max_length=16, blank=True)
    photo_data = models.BinaryField(null=True, editable=False)

    @property
    def display_name(self):
        return self.name or PLANTS.get(self.species, {}).get("name", "未命名植物")

    class Meta:
        ordering = ["id"]


class GardenCare(models.Model):
    class Kind(models.TextChoices):
        WATER = "water", "浇水"
        FEED = "feed", "施肥"
        REFRESH = "refresh", "换水"

    pot = models.ForeignKey(GardenPot, on_delete=models.CASCADE, related_name="reminders")
    kind = models.CharField(max_length=8, choices=Kind.choices)
    days = models.PositiveSmallIntegerField()
    due = models.DateField()
    revision = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["pot", "kind"], name="unique_garden_pot_care")]


class GardenLog(models.Model):
    class Action(models.TextChoices):
        DONE = "done", "已完成"
        LATER = "later", "明天再看"
        SKIP = "skip", "跳过本次"

    pot = models.ForeignKey(GardenPot, on_delete=models.CASCADE, related_name="care_logs")
    kind = models.CharField(max_length=8, choices=GardenCare.Kind.choices)
    action = models.CharField(max_length=8, choices=Action.choices)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-recorded_at", "-pk"]


class NotesLibrary(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notes_library")
    content = models.JSONField(default=dict)
    revision = models.CharField(max_length=36, blank=True, default="")


class GardenIssue(models.Model):
    class Status(models.TextChoices):
        TRACKING = "tracking", "跟踪中"
        RESOLVED = "resolved", "已解决"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    pot = models.ForeignKey(GardenPot, on_delete=models.SET_NULL, null=True, blank=True)
    plant_name = models.CharField(max_length=80)
    title = models.CharField(max_length=120)
    description = models.TextField(max_length=4000)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.TRACKING)
    created_at = models.DateTimeField(auto_now_add=True)


class GardenIssueUpdate(models.Model):
    class Kind(models.TextChoices):
        SOLUTION = "solution", "解决方案"
        OBSERVATION = "observation", "跟踪观察"

    kind = models.CharField(max_length=11, choices=Kind.choices, default=Kind.OBSERVATION)
    issue = models.ForeignKey(GardenIssue, on_delete=models.CASCADE, related_name="updates")
    note = models.TextField(max_length=4000)
    status = models.CharField(max_length=8, choices=GardenIssue.Status.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]
