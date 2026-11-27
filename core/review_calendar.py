"""Shared day/week navigation for review editors."""
import calendar
from datetime import date, timedelta
from urllib.parse import urlencode
from django.urls import reverse
from django.utils import timezone
from .models import DailyReview, WeeklyReview
from .rich_text import review_rich_html, rich_text_to_plain


def review_calendar(request, selected):
    try:
        month = date.fromisoformat(request.GET.get("review_month", selected.strftime("%Y-%m")) + "-01")
    except ValueError:
        month = selected.replace(day=1)
    # Keep month navigation inside the range needed for ordinary review records.
    if not 2 <= month.year <= 9998:
        month = selected.replace(day=1)
    weeks = calendar.Calendar(firstweekday=0).monthdatescalendar(month.year, month.month)
    def has_content(entry, fields):
        for field in fields:
            value = getattr(entry, field)
            html = review_rich_html(value)
            if (rich_text_to_plain(html) if html is not None else value).strip():
                return True
        return False
    daily_written = {entry.date for entry in DailyReview.objects.filter(user=request.user, date__range=(weeks[0][0], weeks[-1][-1])) if has_content(entry, ("completed", "problem", "next_step"))}
    weekly_written = {entry.week_start for entry in WeeklyReview.objects.filter(user=request.user, week_start__range=(weeks[0][0], weeks[-1][0])) if has_content(entry, ("focus", "wins", "delayed_tasks", "overtime_tasks", "project_progress", "habit_summary", "next_week", "reflection"))}
    rows = []
    today = timezone.localdate()
    terms = {key: request.GET[key] for key in ("daily_q", "weekly_q") if request.GET.get(key)}
    for days in weeks:
        monday = days[0]
        iso = monday.isocalendar()
        rows.append({"number": iso.week, "week_url": reverse("weekly_review") + "?" + urlencode({**terms, "week": monday.isoformat()}),
            "written": monday in weekly_written, "selected": monday <= selected <= days[-1],
            "label": f"{iso.year}年第{iso.week}周 · {monday:%m月%d日}至{days[-1]:%m月%d日}",
            "days": [{"date": day, "written": day in daily_written, "selected": day == selected, "today": day == today, "in_month": day.month == month.month,
                "url": reverse("daily_review") + "?" + urlencode({**terms, "date": day.isoformat()})} for day in days]})
    query = request.GET.dict()
    def month_url(day):
        return request.path + "?" + urlencode({**query, "review_month": day.strftime("%Y-%m")})
    next_month = (month.replace(day=28) + timedelta(days=4)).replace(day=1)
    return {"review_calendar_month": month, "review_calendar_rows": rows,
        "review_calendar_previous": month_url(month - timedelta(days=1)), "review_calendar_next": month_url(next_month),
        "review_calendar_open": bool(request.GET.get("review_month"))}
