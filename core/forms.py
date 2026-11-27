from datetime import timedelta
from django import forms
from django.utils import timezone
from .models import Task, Project, Habit, DailyReview, WeeklyReview, WeeklyFocusTask, Domain, TimeBlock, CalendarEvent, MealEntry, CustomExerciseType, ExerciseCategory, ExerciseLog, FinanceBalanceSnapshot, FinanceDebt, FinanceIncome, FinanceMonthlyExpense, FinanceNetWorth

from .rich_text import REVIEW_HTML_PREFIX, clean_review_value, review_rich_html, rich_text_to_plain

class StyledModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "input"

class TaskNameTextarea(forms.Textarea):
    def value_from_datadict(self, data, files, name):
        value = super().value_from_datadict(data, files, name)
        if value is None:
            return None
        return value.replace("\r\n", "\n").replace("\r", "\n")


class TaskForm(StyledModelForm):
    class Meta:
        model = Task
        fields = ["name", "weekly_plan", "project", "domain", "start_time", "end_time", "estimated_minutes", "actual_minutes", "priority", "status", "notes"]
        labels = {"name": "任务名称", "weekly_plan": "所属周计划（可选）", "project": "所属目标（可选）", "domain": "所属领域", "start_time": "开始时间（可选）", "end_time": "结束时间（可选）", "estimated_minutes": "预计耗时（分钟）", "actual_minutes": "实际耗时（分钟）", "priority": "优先级", "status": "状态", "notes": "备注"}
        widgets = {
            "name": TaskNameTextarea(attrs={"rows": 2, "data-task-name": ""}),
            "start_time": forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}),
            "end_time": forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }
    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["status"].required = False
        projects = Project.objects.filter(user=user)
        weekly_plans = WeeklyFocusTask.objects.filter(user=user, weekly_review__user=user)
        if not self.instance.pk:
            self.fields["status"].initial = Task.Status.DOING
            projects = projects.exclude(status=Project.Status.DONE)
            weekly_plans = weekly_plans.exclude(status=WeeklyFocusTask.Status.DONE)
        self.fields["project"].queryset = projects
        self.fields["project"].help_text = "任务可以同时关联周计划和长期目标；若周计划已关联目标，这里需选择同一个目标。"
        self.fields["domain"].queryset = Domain.objects.filter(user=user)
        self.fields["weekly_plan"].queryset = weekly_plans.select_related("weekly_review").order_by("-weekly_review__week_start", "name")
        self.fields["weekly_plan"].label_from_instance = lambda item: f"{item.weekly_review.week_start:%m-%d} · {item.name}" + (f" · {item.project.name}" if item.project_id else "")
        self.fields["weekly_plan"].help_text = "留空即可创建独立任务。"
        for name in ("start_time", "end_time"):
            self.fields[name].input_formats = ["%Y-%m-%dT%H:%M"]
            self.fields[name].help_text = "填写完整日期和时间；不安排具体时间可留空。"

    def clean(self):
        cleaned = super().clean()
        cleaned["status"] = cleaned.get("status") or Task.Status.DOING
        weekly_plan = cleaned.get("weekly_plan")
        project = cleaned.get("project")
        if weekly_plan and project and weekly_plan.project_id and weekly_plan.project_id != project.pk:
            self.add_error("project", "所选长期目标与周计划关联的目标不一致。")
        start, end = cleaned.get("start_time"), cleaned.get("end_time")
        if start and end and end <= start:
            self.add_error("end_time", "结束时间必须晚于开始时间。")
        return cleaned

class ProjectForm(StyledModelForm):
    class Meta:
        model = Project
        fields = ["name", "domain", "description", "desired_outcome", "start_date", "target_date", "priority", "status", "stage_goals", "notes"]
        labels = {"name": "长期目标名称", "domain": "所属领域", "description": "目标描述", "desired_outcome": "目标成果", "start_date": "开始日期与时间（可选）", "target_date": "目标日期与时间（可选）", "priority": "优先级", "status": "目标状态", "stage_goals": "阶段里程碑", "notes": "备注"}
        widgets = {"start_date": forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}), "target_date": forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}), "description": forms.Textarea(attrs={"rows": 3}), "desired_outcome": forms.Textarea(attrs={"rows": 3}), "stage_goals": forms.Textarea(attrs={"rows": 3}), "notes": forms.Textarea(attrs={"rows": 2})}
    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["priority"].required = False
        self.fields["status"].required = False
        if not self.instance.pk:
            self.fields["priority"].initial = Project.Priority.NORMAL
            self.fields["status"].initial = Project.Status.DOING
        self.fields["domain"].queryset = Domain.objects.filter(user=user)
        for name in ("start_date", "target_date"):
            self.fields[name].input_formats = ["%Y-%m-%dT%H:%M"]

    def clean_status(self):
        return self.cleaned_data.get("status") or Project.Status.DOING

    def clean_priority(self):
        return self.cleaned_data.get("priority") or Project.Priority.NORMAL

class HabitForm(StyledModelForm):
    class Meta:
        model = Habit
        fields = ["name", "weekly_goal", "scheduled_time", "duration_minutes", "active"]
        labels = {"name": "习惯名称", "weekly_goal": "每周目标次数", "scheduled_time": "固定时间", "duration_minutes": "持续时间（分钟）", "active": "启用中（取消勾选可暂停）"}
        widgets = {"scheduled_time": forms.TimeInput(attrs={"type": "time"})}

class HabitCreateForm(StyledModelForm):
    class Meta:
        model = Habit
        fields = ["name", "weekly_goal", "scheduled_time", "duration_minutes", "active"]
        labels = {"name": "习惯名称", "weekly_goal": "每周目标次数", "scheduled_time": "固定时间", "duration_minutes": "持续时间（分钟）", "active": "创建后立即启用"}
        widgets = {"scheduled_time": forms.TimeInput(attrs={"type": "time"})}

class ReviewTextarea(forms.Textarea):
    rich_text_prefix = REVIEW_HTML_PREFIX

    def format_value(self, value):
        html = review_rich_html(value or "")
        return super().format_value(value if html is None else rich_text_to_plain(html))


class ReviewForm(StyledModelForm):
    def clean(self):
        cleaned = super().clean()
        for name, value in cleaned.items():
            cleaned[name] = clean_review_value(value)
        return cleaned


class DailyReviewForm(ReviewForm):
    class Meta:
        model = DailyReview
        fields = ["completed", "problem", "next_step"]
        widgets = {name: ReviewTextarea(attrs={"rows": 10, "data-review-size": f"daily-{name}"}) for name in ("completed", "problem", "next_step")}

class WeeklyReviewForm(ReviewForm):
    class Meta:
        model = WeeklyReview
        fields = ["wins", "habit_summary", "project_progress", "reflection", "next_week"]
        labels = {
            "wins": "本周任务完成情况",
            "habit_summary": "本周兴趣执行情况",
            "project_progress": "长期目标进度",
            "reflection": "本周反思",
            "next_week": "下周任务",
        }
        widgets = {name: ReviewTextarea(attrs={"rows": 8, "data-review-size": f"weekly-{name}"}) for name in ("wins", "habit_summary", "project_progress", "reflection", "next_week")}

class DomainForm(StyledModelForm):
    class Meta:
        model = Domain
        fields = ["name", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}

class TimeBlockForm(StyledModelForm):
    class Meta:
        model = TimeBlock
        fields = ["title", "period", "start", "end", "end_next_day", "notes"]
        labels = {"title": "固定事项", "period": "时段", "start": "开始时间（可选）", "end": "结束时间（可选）", "end_next_day": "结束于次日", "notes": "备注"}
        widgets = {"start": forms.TimeInput(attrs={"type": "time"}), "end": forms.TimeInput(attrs={"type": "time"}), "notes": forms.Textarea(attrs={"rows": 2})}
        help_texts = {"end_next_day": "例如 22:00 到第二天 00:30：结束时间填 00:30，并勾选此项。"}
    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("start"), cleaned.get("end")
        next_day = cleaned.get("end_next_day")
        if next_day and (not start or not end):
            self.add_error("end_next_day", "跨日安排需要填写开始和结束时间。")
        elif start and end and next_day and end >= start:
            self.add_error("end", "次日结束时间应早于开始时间。")
        elif start and end and not next_day and end <= start:
            self.add_error("end", "若结束时间在第二天，请勾选“结束于次日”。")
        return cleaned

class CalendarEventForm(StyledModelForm):
    class Meta:
        model = CalendarEvent
        fields = ["title", "event_date", "start_time", "recurrence", "priority", "status", "notes"]
        labels = {"title": "事件名称", "event_date": "到期日期", "start_time": "时间（可选）", "recurrence": "周期", "priority": "优先级", "status": "状态", "notes": "备注"}
        widgets = {"event_date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}), "start_time": forms.TimeInput(attrs={"type": "time"}), "notes": forms.Textarea(attrs={"rows": 4, "placeholder": "补充事件说明或提醒内容"})}
        help_texts = {"recurrence": "到期日期是第一次提醒；每周按同一星期、每月按同一日重复。每月 29～31 日遇到短月份时，改为当月最后一天。"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["priority"].required = False
        self.fields["status"].required = False
        self.fields["recurrence"].required = False
        if not self.instance.pk:
            self.fields["priority"].initial = Task.Priority.NORMAL
            self.fields["status"].initial = CalendarEvent.Status.DOING

    def clean_priority(self):
        return self.cleaned_data.get("priority") or Task.Priority.NORMAL

    def clean_status(self):
        return self.cleaned_data.get("status") or CalendarEvent.Status.DOING

    def clean_recurrence(self):
        return self.cleaned_data.get("recurrence") or CalendarEvent.Recurrence.NONE

class WeeklyFocusTaskForm(StyledModelForm):
    class Meta:
        model = WeeklyFocusTask
        fields = ["name", "project", "start_time", "end_time", "arrangement", "priority", "status"]
        labels = {"name": "计划名称", "project": "所属目标（可选）", "start_time": "开始时间（可选）", "end_time": "结束时间（可选）", "arrangement": "安排内容", "priority": "优先级", "status": "状态"}
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "例如：完成目标阶段方案"}),
            "start_time": forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}),
            "end_time": forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}),
            "arrangement": forms.Textarea(attrs={"rows": 4, "placeholder": "记录本周计划安排或执行说明"}),
        }

    def __init__(self, *args, week_start, user, infer_week_from_start=False, **kwargs):
        self.week_start = week_start
        self.infer_week_from_start = infer_week_from_start
        super().__init__(*args, **kwargs)
        self.fields["status"].required = False
        self.fields["project"].queryset = Project.objects.filter(user=user)
        self.fields["project"].help_text = "可将这条周计划归入一个长期目标。"
        for name in ("start_time", "end_time"):
            self.fields[name].input_formats = ["%Y-%m-%dT%H:%M"]
            self.fields[name].help_text = "填写完整日期和时间；不安排具体时间可留空。"
        if infer_week_from_start:
            self.fields["start_time"].help_text = "填写后按开始日期归入对应周；留空则归入当前查看的周。"
        if not self.instance.pk:
            self.fields["priority"].initial = WeeklyFocusTask.Priority.NORMAL
            self.fields["status"].initial = WeeklyFocusTask.Status.DOING

    def clean(self):
        cleaned = super().clean()
        cleaned["status"] = cleaned.get("status") or WeeklyFocusTask.Status.DOING
        start, end = cleaned.get("start_time"), cleaned.get("end_time")
        if self.infer_week_from_start and start:
            start_day = timezone.localtime(start).date() if timezone.is_aware(start) else start.date()
            self.week_start = start_day - timedelta(days=start_day.weekday())
        week_end = self.week_start + timedelta(days=6)
        for field_name, value in (("start_time", start), ("end_time", end)):
            if value:
                local_day = timezone.localtime(value).date() if timezone.is_aware(value) else value.date()
                if not self.week_start <= local_day <= week_end:
                    self.add_error(field_name, "开始和结束日期必须在该周计划所属周内。")
        if start and end and end <= start:
            self.add_error("end_time", "结束时间必须晚于开始时间。")
        return cleaned

class MealEntryForm(StyledModelForm):
    class Meta:
        model = MealEntry
        fields = ["meal_time", "food"]
        labels = {"meal_time": "用餐时间", "food": "饮食记录"}
        widgets = {"meal_time": forms.TimeInput(format="%H:%M", attrs={"type": "time"}), "food": forms.Textarea(attrs={"rows": 2, "placeholder": "记录吃了什么"})}

class ExerciseCategoryForm(StyledModelForm):
    class Meta:
        model = ExerciseCategory
        fields = ["kind", "custom_type", "name"]
        labels = {"kind": "运动大类", "custom_type": "自定义大类", "name": "二级分类"}
        widgets = {"kind": forms.HiddenInput(), "custom_type": forms.Select(attrs={"class": "input"}), "name": forms.TextInput(attrs={"placeholder": "例如：自行车、胸、肩"})}

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["custom_type"].queryset = CustomExerciseType.objects.filter(user=user)
        self.fields["custom_type"].required = False

    def clean(self):
        cleaned = super().clean()
        kind, custom_type = cleaned.get("kind"), cleaned.get("custom_type")
        if kind == ExerciseCategory.Kind.CUSTOM and not custom_type:
            self.add_error("custom_type", "请先选择或创建一个自定义运动大类。")
        if kind != ExerciseCategory.Kind.CUSTOM and custom_type:
            self.add_error("custom_type", "有氧和无氧分类不需要选择自定义大类。")
        return cleaned

class CustomExerciseTypeForm(StyledModelForm):
    class Meta:
        model = CustomExerciseType
        fields = ["name"]
        labels = {"name": "自定义运动大类名称"}
        widgets = {"name": forms.TextInput(attrs={"placeholder": "例如：HIIT"})}

class ExerciseLogForm(StyledModelForm):
    kind = forms.ChoiceField(
        label="运动大类",
        choices=ExerciseCategory.Kind.choices,
        widget=forms.Select(attrs={"class": "input", "data-exercise-kind": ""}),
    )

    class Meta:
        model = ExerciseLog
        fields = ["kind", "category", "notes"]
        labels = {"category": "运动分类", "notes": "运动细节"}
        widgets = {
            "category": forms.Select(attrs={"class": "input", "data-exercise-category": ""}),
            "notes": forms.TextInput(attrs={"placeholder": "例如：骑了30分钟自行车 / 20kg哑铃推胸"}),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        categories = ExerciseCategory.objects.filter(user=user)
        self.fields["category"].queryset = categories
        self.fields["category"].choices = [("", "先选择运动分类")] + [
            (str(item.pk), item.name) for item in categories
        ]
        custom_types = CustomExerciseType.objects.filter(user=user)
        self.fields["kind"].choices = list(ExerciseCategory.Kind.choices[:2]) + [
            (f"custom:{item.pk}", item.name) for item in custom_types
        ] + [("create_custom", "＋ 自定义运动大类（前往创建）")]
        if not self.is_bound:
            initial_kind = ExerciseCategory.Kind.AEROBIC
            if self.instance.pk and self.instance.category_id:
                category = self.instance.category
                initial_kind = f"custom:{category.custom_type_id}" if category.custom_type_id else category.kind
            self.fields["kind"].initial = initial_kind
        self.fields["category"].choices = [("", "先选择运动分类")] + [
            (str(item.pk), item.name) for item in categories
        ]

    def clean(self):
        cleaned = super().clean()
        category, kind = cleaned.get("category"), cleaned.get("kind")
        if kind == "create_custom":
            self.add_error("kind", "请先创建自定义运动大类，再选择它记录运动。")
        valid_category = False
        if category and kind in (ExerciseCategory.Kind.AEROBIC, ExerciseCategory.Kind.ANAEROBIC):
            valid_category = category.kind == kind and category.custom_type_id is None
        elif category and kind and kind.startswith("custom:"):
            try:
                custom_type_id = int(kind.split(":", 1)[1])
            except ValueError:
                custom_type_id = None
            valid_category = category.kind == ExerciseCategory.Kind.CUSTOM and category.custom_type_id == custom_type_id
        if category and not valid_category:
            self.add_error("category", "所选分类与运动大类不匹配。")
        return cleaned


class FinanceBalanceForm(StyledModelForm):
    class Meta:
        model = FinanceBalanceSnapshot
        fields = ["date", "industrial_bank", "construction_bank", "stocks", "binance", "other", "notes"]
        labels = {"date": "日期", "industrial_bank": "工商", "construction_bank": "建行", "stocks": "股票", "binance": "币安", "other": "其他", "notes": "备注"}
        widgets = {"date": forms.DateInput(attrs={"type": "date"}), "notes": forms.Textarea(attrs={"rows": 2})}


class FinanceDebtForm(StyledModelForm):
    class Meta:
        model = FinanceDebt
        fields = ["date", "creditor", "amount", "interest_rate", "due_date", "notes"]
        labels = {"date": "日期", "creditor": "债主", "amount": "金额", "interest_rate": "利率（%）", "due_date": "到期日", "notes": "备注"}
        widgets = {"date": forms.DateInput(attrs={"type": "date"}), "due_date": forms.DateInput(attrs={"type": "date"}), "notes": forms.Textarea(attrs={"rows": 2})}


class FinanceIncomeForm(StyledModelForm):
    class Meta:
        model = FinanceIncome
        fields = ["date", "work", "side_business", "game", "notes"]
        labels = {"date": "日期", "work": "工作", "side_business": "副业", "game": "游戏", "notes": "备注"}
        widgets = {"date": forms.DateInput(attrs={"type": "date"}), "notes": forms.Textarea(attrs={"rows": 2})}


class FinanceExpenseForm(StyledModelForm):
    class Meta:
        model = FinanceMonthlyExpense
        fields = ["month", "tobacco", "dining", "housing", "vehicle", "shopping", "other", "notes"]
        labels = {"month": "月份日期", "tobacco": "烟", "dining": "餐饮", "housing": "房屋", "vehicle": "车辆", "shopping": "购物", "other": "其他", "notes": "备注"}
        widgets = {"month": forms.DateInput(attrs={"type": "date"}), "notes": forms.Textarea(attrs={"rows": 2})}


class FinanceNetWorthForm(StyledModelForm):
    date = forms.DateField(label="统计日期", help_text="净资产按该日期可用的资金快照减去最新欠款快照自动计算。", widget=forms.DateInput(attrs={"type": "date"}))

    class Meta:
        model = FinanceNetWorth
        fields = ["date", "notes"]
        labels = {"notes": "备注"}
        widgets = {"notes": forms.Textarea(attrs={"rows": 2})}
