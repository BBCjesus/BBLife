import re
from django import forms
from django.utils import timezone
from .forms import StyledModelForm, ReviewTextarea
from .rich_text import clean_review_value
from .models import FatLossPlan, FatLossWeek


class FatLossPlanForm(StyledModelForm):
    goal_name = forms.CharField(label="长期目标名称", max_length=160, initial="100 天减脂计划")

    class Meta:
        model = FatLossPlan
        fields = ["goal_name", "start_date", "initial_weight", "target_weight"]
        widgets = {"start_date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})}

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["start_date"].initial = timezone.localdate()
        for name in ("initial_weight", "target_weight"):
            self.fields[name].min_value = 1
            self.fields[name].widget.attrs["min"] = 1
        if self.instance.pk and self.instance.project_id:
            self.fields["goal_name"].initial = self.instance.project.name

    def clean(self):
        data = super().clean()
        for name in ("initial_weight", "target_weight"):
            if data.get(name) is not None and data[name] <= 0:
                self.add_error(name, "请输入大于 0 的数值。")
        if data.get("target_weight") and data.get("initial_weight") and data["target_weight"] >= data["initial_weight"]:
            self.add_error("target_weight", "减脂计划的目标体重应低于起始体重。")
        return data


class KilogramField(forms.DecimalField):
    def to_python(self, value):
        if isinstance(value, str):
            value = re.sub(r"\s*(kg|公斤|千克)\s*$", "", value.strip(), flags=re.IGNORECASE)
        return super().to_python(value)


class FatLossWeekForm(StyledModelForm):
    diet_plan = forms.CharField(label="正常日", required=False, widget=ReviewTextarea(attrs={"rows": 4, "data-review-size": "fat-loss-diet"}))

    diet_low = forms.CharField(label="低碳日", required=False, widget=ReviewTextarea(attrs={"rows": 4, "data-review-size": "fat-loss-diet-low"}))
    diet_high = forms.CharField(label="高碳日", required=False, widget=ReviewTextarea(attrs={"rows": 4, "data-review-size": "fat-loss-diet-high"}))
    diet_free = forms.CharField(label="放纵日", required=False, widget=ReviewTextarea(attrs={"rows": 4, "data-review-size": "fat-loss-diet-free"}))

    def clean_diet_plan(self):
        return clean_review_value(self.cleaned_data["diet_plan"])

    target_weight = KilogramField(label="本周目标体重（kg）", required=False, max_digits=5, decimal_places=1, widget=forms.TextInput(attrs={"inputmode": "decimal"}), error_messages={"invalid": "请输入体重数字，可带 kg 或公斤，例如 78kg。"})

    class Meta:
        model = FatLossWeek
        fields = ["target_weight", "diet_plan", "diet_low", "diet_high", "diet_free", "anaerobic_target", "anaerobic_projects", "aerobic_target", "aerobic_projects"]
        widgets = {"target_weight": forms.TextInput(attrs={"inputmode": "decimal"}), "diet_plan": forms.Textarea(attrs={"rows": 4, "placeholder": "例如：工作日自己做饭，按计划安排三餐"}), "anaerobic_projects": forms.Textarea(attrs={"rows": 2}), "aerobic_projects": forms.Textarea(attrs={"rows": 2})}

    def clean(self):
        data = super().clean()
        for name in ("diet_low", "diet_high", "diet_free"):
            data[name] = clean_review_value(data.get(name, ""))
        if data.get("target_weight") is not None and data["target_weight"] <= 0:
            self.add_error("target_weight", "请输入大于 0 的体重。")
        for name in ("anaerobic_target", "aerobic_target"):
            if data.get(name) is not None and not 0 <= data[name] <= 7:
                self.add_error(name, "每类每天最多打卡一次，每周目标可设为 0–7 次。")
        return data


class FatLossReviewForm(StyledModelForm):
    review_weight = KilogramField(label="体重（kg）", required=False, max_digits=5, decimal_places=1, widget=forms.TextInput(attrs={"inputmode": "decimal"}), error_messages={"invalid": "请输入体重数字，可带 kg 或公斤，例如 78kg。"})

    class Meta:
        model = FatLossWeek
        fields = ["review_weight", "exercise_review", "diet_review", "adjustment"]
        widgets = {"review_weight": forms.TextInput(attrs={"inputmode": "decimal"}), **{name: forms.Textarea(attrs={"rows": 2}) for name in ("exercise_review", "diet_review", "adjustment")}}

    def clean_review_weight(self):
        value = self.cleaned_data.get("review_weight")
        if value is not None and value <= 0:
            raise forms.ValidationError("请输入大于 0 的体重。")
        return value
