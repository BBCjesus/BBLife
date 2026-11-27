from django import forms
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .garden_catalog import PLANTS
from .models import GardenIssue, GardenIssueUpdate, GardenPot


class GardenIssueForm(forms.ModelForm):
    SOURCE_FIELDS = {
        "pot": "pot", "guide": "species", "search": "search_species", "custom": "custom_species",
    }
    source = forms.ChoiceField(
        label="植物来源", widget=forms.RadioSelect, choices=[
            ("pot", "我的小园"), ("guide", "植物百科"),
            ("search", "搜索植物"), ("custom", "手动填写"),
        ],
    )
    search_species = forms.ChoiceField(label="选择搜索结果", required=False)
    pot = forms.ModelChoiceField(label="从我的小园选择", queryset=GardenPot.objects.none(), required=False)
    species = forms.ChoiceField(label="从植物百科选择", required=False)
    custom_species = forms.CharField(label="手动填写植物品种", max_length=80, required=False)

    solution = forms.CharField(label="解决方案", required=False, max_length=4000, widget=forms.Textarea(attrs={"rows": 3}))
    observation = forms.CharField(label="跟踪观察", required=False, max_length=4000, widget=forms.Textarea(attrs={"rows": 3}))

    class Meta:
        model = GardenIssue
        fields = ("pot", "species", "custom_species", "title", "description", "status")
        labels = {"title": "问题标题", "description": "遇到的问题", "status": "解决进度"}
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, user, data=None, **kwargs):
        if data is not None:
            data = data.copy()
            active = self.SOURCE_FIELDS.get(data.get("source"))
            for field in self.SOURCE_FIELDS.values():
                if field != active:
                    data.pop(field, None)
        super().__init__(data, **kwargs)
        self.fields["pot"].queryset = GardenPot.objects.filter(user=user).defer("photo_data")
        self.fields["pot"].label_from_instance = lambda pot: (
            f"{pot.display_name} · {pot.location}" if pot.location else pot.display_name
        )
        choices = [("", "请选择")] + [
            (key, plant["name"]) for key, plant in PLANTS.items()
        ]

        self.fields["species"].choices = choices
        self.fields["search_species"].choices = choices

    def clean(self):
        data = super().clean()
        field = self.SOURCE_FIELDS.get(data.get("source"))
        if not field:
            return data
        if not data.get(field):
            if field not in self.errors:
                self.add_error(field, "请在当前方式下选择或填写植物。")
            return data
        pot = data.get("pot")
        if pot:
            self.instance.plant_name = PLANTS.get(pot.species, {}).get("name", pot.name or "未分类植物")
        elif field == "custom_species":
            self.instance.plant_name = data[field]
        else:
            self.instance.plant_name = PLANTS[data[field]]["name"]
        return data


class GardenIssueNoteForm(forms.ModelForm):
    class Meta:
        model = GardenIssueUpdate
        fields = ("note",)
        labels = {"note": "记录内容"}
        widgets = {"note": forms.Textarea(attrs={"rows": 4})}


GardenIssueNotes = forms.modelformset_factory(
    GardenIssueUpdate, form=GardenIssueNoteForm, extra=0, edit_only=True,
)


@login_required
def garden_issues(request):
    issues = GardenIssue.objects.filter(user=request.user)
    plants = list(issues.order_by("plant_name").values_list("plant_name", flat=True).distinct())
    selected_plant = request.GET.get("plant", "")
    selected_status = request.GET.get("status", "")
    group_by = "status" if request.GET.get("group") == "status" else "plant"
    if selected_plant in plants:
        issues = issues.filter(plant_name=selected_plant)
    else:
        selected_plant = ""
    if selected_status in GardenIssue.Status.values:
        issues = issues.filter(status=selected_status)
    else:
        selected_status = ""
    return render(request, "garden/issues.html", {
        "issues": issues.order_by("-status" if group_by == "status" else "plant_name", "-created_at", "-pk"),
        "plants": plants, "statuses": GardenIssue.Status.choices, "group_by": group_by,
        "selected_plant": selected_plant, "selected_status": selected_status, "tab": "issues",
    })


@login_required
def garden_issue_new(request):
    species = request.GET.get("species")
    initial = {"source": "guide", "species": species} if species in PLANTS else {}
    return _issue_card(request, GardenIssue(user=request.user), initial)


@login_required
def garden_issue_detail(request, pk):
    issue = get_object_or_404(
        GardenIssue.objects.select_related("pot").defer("pot__photo_data"), pk=pk, user=request.user,
    )
    updates = issue.updates.all()
    record_sections = [
        (label, [update for update in updates if update.kind == kind])
        for kind, label in GardenIssueUpdate.Kind.choices
    ]
    return render(request, "garden/issue_detail.html", {
        "issue": issue, "record_sections": record_sections, "tab": "issues",
    })


@login_required
def garden_issue_edit(request, pk, update_pk=None):
    issue = get_object_or_404(GardenIssue, pk=pk, user=request.user)
    if update_pk is not None:
        get_object_or_404(issue.updates, pk=update_pk)
        return redirect("garden_issue_edit", pk=pk)
    species = next((key for key, plant in PLANTS.items() if plant["name"] == issue.plant_name), None)
    if issue.pot_id:
        initial = {"source": "pot"}
    elif species:
        initial = {"source": "guide", "species": species}
    else:
        initial = {"source": "custom", "custom_species": issue.plant_name}
    return _issue_card(request, issue, initial)


@login_required
@require_POST
def garden_issue_delete(request, pk):
    issue = get_object_or_404(GardenIssue, pk=pk, user=request.user)
    issue.delete()
    return redirect("garden_issues")


def _issue_card(request, issue, initial):
    data = request.POST if request.method == "POST" else None
    form = GardenIssueForm(request.user, data, initial=initial, instance=issue)
    notes = GardenIssueNotes(data, queryset=issue.updates.all()) if issue.pk else None
    if data is not None:
        valid_card = form.is_valid()
        valid_notes = notes is None or notes.is_valid()
        if valid_card and valid_notes:
            with transaction.atomic():
                form.save()
                if notes is not None:
                    notes.save()
                for kind in GardenIssueUpdate.Kind.values:
                    if note := form.cleaned_data[kind]:
                        issue.updates.create(kind=kind, note=note, status=issue.status)
            return redirect("garden_issue_detail", pk=issue.pk)
    record_sections = [
        (label, form[kind], [note for note in notes.forms if note.instance.kind == kind] if notes else [])
        for kind, label in GardenIssueUpdate.Kind.choices
    ]
    return render(request, "garden/issue_new.html", {
        "form": form, "issue": issue, "notes": notes, "record_sections": record_sections, "tab": "issues",
        "plant_fields": [(source, form[field]) for source, field in form.SOURCE_FIELDS.items()],
    })
