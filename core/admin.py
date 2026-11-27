from django.contrib import admin
from .models import Domain, Project, Task, TimeBlock, CalendarEvent, TimeLog, Habit, HabitLog, DailyReview, WeeklyReview, PeriodReview, UserSetting, MealEntry, CustomExerciseType, ExerciseCategory, ExerciseLog

@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "start_time", "priority", "status")
    list_filter = ("status", "priority", "start_time")
    search_fields = ("name", "notes")

for model in (Domain, Project, TimeBlock, CalendarEvent, TimeLog, Habit, HabitLog, DailyReview, WeeklyReview, PeriodReview, UserSetting, MealEntry, CustomExerciseType, ExerciseCategory, ExerciseLog):
    admin.site.register(model)
