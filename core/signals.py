from django.contrib.auth import get_user_model
from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Domain, Habit, UserSetting

DOMAINS = [
    ("技术与创造", "AI动画、AI工具、网站开发、自动化。"),
    ("经济与事业", "宏观经济、投资研究、个人事业。"),
    ("知识与认知", "历史、哲学、科学、阅读。"),
    ("身体与生活", "健身、吉他、做饭、娱乐。"),
]
HABITS = [
    ("健身", 3, "10分钟", "40分钟", "60分钟"),
    ("吉他", 4, "5分钟", "30分钟", "60分钟"),
    ("阅读", 5, "2页", "20分钟", "40分钟"),
    ("每日计划", 5, "基本计划", "正常计划", "详细计划"),
    ("每日复盘", 5, "简短记录", "完整复盘", "深度复盘"),
]

@receiver(post_save, sender=get_user_model())
def initialize_user_workspace(sender, instance, created, **kwargs):
    # Seed once for privileged account creation; never on ordinary logins.
    if created and instance.is_superuser:
        for name, description in DOMAINS:
            Domain.objects.get_or_create(user=instance, name=name, defaults={"description": description})
        extra = {"健身": "60分钟以上", "吉他": "60分钟以上", "阅读": "40分钟以上", "每日计划": "在详细计划基础上完成", "每日复盘": "深度复盘并落实改进"}
        for name, goal, minimum, normal, full in HABITS:
            Habit.objects.get_or_create(user=instance, name=name, defaults={"weekly_goal": goal, "minimum_standard": minimum, "normal_standard": normal, "full_standard": full, "extra_standard": extra[name]})
        UserSetting.objects.get_or_create(user=instance)
