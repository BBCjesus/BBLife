from django.contrib.auth.models import AnonymousUser
from core.models import UserSetting
from core.ui import NAV_ITEMS, normalize_order


def lifeos_theme(request):
    user = getattr(request, "user", None)
    if not user or isinstance(user, AnonymousUser) or not user.is_authenticated:
        setting = None
        theme = UserSetting.Theme.LIGHT
        saved_order = ""
    else:
        try:
            setting = user.life_setting
        except UserSetting.DoesNotExist:
            setting = None
        theme = setting.theme if setting else UserSetting.Theme.LIGHT
        saved_order = setting.navigation_order if setting else ""
    nav_order = normalize_order(saved_order, NAV_ITEMS)
    nav_by_id = {item[0]: item for item in NAV_ITEMS}
    url_name = request.resolver_match.url_name if request.resolver_match else ""
    nav_items = []
    for item_id in nav_order:
        key, label, icon = nav_by_id[item_id]
        if key == "time_planning":
            active = url_name == "time_planning" or "time_block" in url_name
        elif key == "tasks":
            active = "task" in url_name
        elif key == "projects":
            active = "project" in url_name
        elif key == "habits":
            active = "habit" in url_name
        elif key == "reviews":
            active = "review" in url_name
        elif key == "week":
            active = url_name == "week" or url_name.startswith("weekly_focus")
        else:
            active = url_name == key
        nav_items.append((key, label, icon, active))
    return {"editor_sizes": setting.editor_sizes if setting else {}, "lifeos_theme": theme, "nav_items": nav_items,
            "appearance_name": setting.display_name if setting and setting.display_name else 'BB Life',
            "appearance_tagline": setting.dashboard_tagline if setting and setting.dashboard_tagline else '今天，向前一步。',
            "appearance_subtitle": setting.dashboard_subtitle if setting and setting.dashboard_subtitle else '专注当下最重要的事情',
            "appearance_show_weekday": setting.show_weekday if setting else True,
            "show_bookmark_tip": bool(user and user.is_authenticated and (not setting or not setting.bookmark_tip_dismissed)),
            "appearance_brand_icon": setting.brand_icon if setting else '',
            "appearance_habit_icon": setting.habit_icon if setting else '',
            "appearance_avatar_icon": setting.avatar_icon if setting else ''}
