from django.contrib import admin
from .models import Domain, Project, Task, TimeBlock, CalendarEvent, Habit, HabitLog, DailyReview, WeeklyReview, UserSetting

@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "start_time", "priority", "status")
    list_filter = ("status", "priority", "start_time")
    search_fields = ("name", "notes")

for model in (Domain, Project, TimeBlock, CalendarEvent, Habit, HabitLog, DailyReview, WeeklyReview, UserSetting):
    admin.site.register(model)
