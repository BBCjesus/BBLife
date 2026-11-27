from django.contrib.auth.models import AnonymousUser
from core.models import UserSetting
from core.ui import NAV_ITEMS, normalize_order


def lifeos_theme(request):
    user = getattr(request, "user", None)
    if not user or isinstance(user, AnonymousUser) or not user.is_authenticated:
        setting = None
        theme = UserSetting.Theme.CHARCOAL
        saved_order = ""
    else:
        try:
            setting = user.life_setting
        except UserSetting.DoesNotExist:
            setting = None
        theme = setting.theme if setting else UserSetting.Theme.CHARCOAL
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
        elif key == "life_center":
            active = url_name in {"life_center", "exercise_health", "finance_records"} or url_name.startswith("garden_")
        elif key == "week":
            active = url_name == "week" or url_name.startswith("weekly_focus")
        else:
            active = url_name == key
        nav_items.append((key, label, icon, active))
    return {"lifeos_theme": theme, "nav_items": nav_items}
