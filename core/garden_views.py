from datetime import timedelta

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import F
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.timezone import localdate
from django.views.decorators.http import require_POST

from .garden_catalog import PLANTS, SEASONS, care_options
from .models import GardenCare, GardenLog, GardenPot


class GardenForm(forms.ModelForm):
    species = forms.ChoiceField(label="品种", choices=[(key, plant["name"]) for key, plant in PLANTS.items()] + [("other", "其他植物")])
    photo = forms.FileField(label="我的实拍照", required=False, help_text="支持 JPG、PNG、WebP，最大 2 MB。")
    clear_photo = forms.BooleanField(label="移除现有实拍照", required=False)

    class Meta:
        model = GardenPot
        fields = ("species", "name", "location", "method", "notes")
        labels = {"name": "这盆的名字（选填）", "location": "摆放位置", "method": "种植方式", "notes": "养护备注"}
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, species="mint", **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["species"].initial = species
        if not self.instance.photo_data:
            self.fields.pop("clear_photo")

    def clean_photo(self):
        photo = self.cleaned_data["photo"]
        if not photo:
            return None
        if photo.size > 2 * 1024 * 1024:
            raise forms.ValidationError("照片不能超过 2 MB。")
        data = photo.read()
        if data.startswith(b"\xff\xd8\xff"):
            return ("image/jpeg", data)
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            return ("image/png", data)
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return ("image/webp", data)
        raise forms.ValidationError("请选择 JPG、PNG 或 WebP 照片。")

    def clean(self):
        data = super().clean()
        if data.get("method") == "water" and data.get("species") not in {"scallion", "other"}:
            self.add_error("method", "这个品种的养护指南适用于土培或栽培介质。")
        return data


class ReminderForm(forms.Form):
    days = forms.IntegerField(label="检查间隔（天）", min_value=0, max_value=365, help_text="填 0 可关闭。")
    due = forms.DateField(label="下次检查", required=False, widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))


def _pot(user, pk):
    return get_object_or_404(GardenPot.objects.defer("photo_data"), pk=pk, user=user)


def _catalog():
    return [{"key": key, **plant} for key, plant in PLANTS.items()]


@login_required
def garden_home(request):
    tab = request.GET.get("tab", "today")
    if tab not in {"today", "pots", "guide"}:
        tab = "today"
    today = localdate()
    season = (today.month % 12) // 3
    pots = GardenPot.objects.filter(user=request.user).defer("photo_data").prefetch_related("reminders")
    for pot in pots:
        pot.guide = PLANTS.get(pot.species)
    reminders = []
    for pot in pots:
        options = care_options(pot.species, pot.method)
        for reminder in pot.reminders.all():
            if reminder.kind in options and reminder.due <= today:
                reminder.pot = pot
                reminder.title, reminder.tip, _ = options[reminder.kind]
                reminders.append(reminder)
    reminders.sort(key=lambda item: (item.due, item.pk))
    return render(request, "garden/home.html", {
        "tab": tab, "pots": pots, "reminders": reminders, "catalog": _catalog(),
        "today": today, "season": SEASONS[season],
        "season_tips": [(plant["name"], plant["seasons"][season]) for plant in PLANTS.values()],
    })


@login_required
def garden_guide(request, species):
    if species not in PLANTS:
        raise Http404
    plant = PLANTS[species]
    return render(request, "garden/guide.html", {
        "plant": {"key": species, **plant}, "seasons": zip(SEASONS, plant["seasons"]),
    })


@login_required
def garden_pot(request, pk):
    pot = _pot(request.user, pk)
    existing = {item.kind: item for item in pot.reminders.all()}
    reminders = []
    for kind, (title, tip, days) in care_options(pot.species, pot.method).items():
        item = existing.get(kind)
        reminders.append({
            "kind": kind, "title": title, "tip": tip, "item": item, "suggested": days,
            "form": ReminderForm(initial={"days": item.days if item else 0, "due": item.due if item else None}),
        })
    return render(request, "garden/pot.html", {
        "pot": pot, "guide": PLANTS.get(pot.species), "reminders": reminders,
        "logs": pot.care_logs.all()[:30],
    })


@login_required
def garden_edit(request, pk=None):
    pot = get_object_or_404(GardenPot, pk=pk, user=request.user) if pk else GardenPot(user=request.user)
    old_species, old_method = pot.species, pot.method
    initial = request.GET.get("species", "mint")
    form = GardenForm(request.POST or None, request.FILES or None, instance=pot, species=initial)
    if request.method == "POST" and form.is_valid():
        pot = form.save(commit=False)
        if form.cleaned_data["photo"]:
            pot.photo_type, pot.photo_data = form.cleaned_data["photo"]
        elif form.cleaned_data.get("clear_photo"):
            pot.photo_type, pot.photo_data = "", None
        options = care_options(pot.species, pot.method)
        with transaction.atomic():
            pot.save()
            if pk:
                pot.reminders.exclude(kind__in=options).delete()
                if (old_species, old_method) != (pot.species, pot.method):
                    pot.reminders.filter(kind="feed").delete()
            if not pk or old_method != pot.method:
                kind = "refresh" if pot.method == "water" else "water"
                days = options[kind][2]
                if days:
                    pot.reminders.get_or_create(kind=kind, defaults={"days": days, "due": localdate()})
        messages.success(request, "花盆已保存。")
        return redirect("garden_pot", pk=pot.pk)
    return render(request, "garden/edit.html", {"form": form, "pot": pot})


@login_required
@require_POST
def garden_delete(request, pk):
    _pot(request.user, pk).delete()
    messages.success(request, "已移走这盆植物。")
    return redirect(f"{reverse('garden_home')}?tab=pots")


@login_required
def garden_photo(request, pk):
    pot = get_object_or_404(GardenPot, pk=pk, user=request.user, photo_data__isnull=False)
    response = HttpResponse(bytes(pot.photo_data), content_type=pot.photo_type)
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@login_required
@require_POST
def garden_reminder(request, pk, kind):
    pot = _pot(request.user, pk)
    if kind not in care_options(pot.species, pot.method):
        raise Http404
    form = ReminderForm(request.POST)
    if form.is_valid():
        days = form.cleaned_data["days"]
        if days:
            pot.reminders.update_or_create(kind=kind, defaults={
                "days": days, "due": form.cleaned_data["due"] or localdate(),
                "revision": F("revision") + 1,
            }, create_defaults={"days": days, "due": form.cleaned_data["due"] or localdate()})
        else:
            pot.reminders.filter(kind=kind).delete()
        messages.success(request, "提醒已保存。")
    else:
        messages.error(request, "请填写 0 至 365 天的间隔以及有效日期。")
    return redirect("garden_pot", pk=pk)


@login_required
@require_POST
def garden_record(request, pk):
    reminder = get_object_or_404(GardenCare.objects.select_related("pot"), pk=pk, pot__user=request.user)
    action = request.POST.get("action")
    today = localdate()
    if action not in GardenLog.Action.values or reminder.due > today:
        return redirect("garden_home")
    if request.POST.get("revision") != str(reminder.revision):
        return redirect("garden_home")
    delay = 1 if action == GardenLog.Action.LATER else reminder.days
    with transaction.atomic():
        changed = GardenCare.objects.filter(pk=pk, revision=reminder.revision).update(
            due=today + timedelta(days=delay), revision=F("revision") + 1,
        )
        if changed:
            GardenLog.objects.create(pot_id=reminder.pot_id, kind=reminder.kind, action=action)
    return redirect("garden_home")

