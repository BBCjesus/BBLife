NAV_ITEMS = [
    ("today", "今日工作台", "◷"),
    ("week", "周计划", "▦"),
    ("time_planning", "时间规划", "◷"),
    ("tasks", "任务中心", "☷"),
    ("projects", "长期目标", "▱"),
    ("habits", "我的习惯", "◉"),
    ("life_center", "生活中心", "⌂"),
    ("reviews", "复盘中心", "↗"),
]

DASHBOARD_ITEMS = [
    ("stats", "今日进度、习惯与复盘"),
    ("weekly", "周计划（本周计划与完成情况）"),
    ("priority", "今日优先"),
    ("tasks", "今日任务"),
    ("upcoming_tasks", "后续任务"),
    ("projects", "长期目标（进行中的目标）"),
    ("fat_loss", "100 天减脂计划"),
    ("habits", "今日习惯"),
    ("time_planning", "时间规划"),
    ("reminders", "日历提醒"),
    ("blackboard", "黑板（随手记）"),
]

def normalize_order(value, items):
    """Keep valid unique saved IDs, then append any newly introduced items."""
    allowed = [item[0] for item in items]
    if isinstance(value, str):
        submitted = value.split(",")
    elif isinstance(value, (list, tuple)):
        submitted = value
    else:
        submitted = []
    ordered = []
    for item_id in submitted:
        item_id = str(item_id).strip()
        if item_id in allowed and item_id not in ordered:
            ordered.append(item_id)
    return ordered + [item_id for item_id in allowed if item_id not in ordered]


def normalize_selection(value, items):
    """Return valid unique selected IDs without adding unchecked items."""
    allowed = [item[0] for item in items]
    if isinstance(value, str):
        submitted = value.split(",")
    elif isinstance(value, (list, tuple)):
        submitted = value
    else:
        submitted = []
    selected = []
    for item_id in submitted:
        item_id = str(item_id).strip()
        if item_id in allowed and item_id not in selected:
            selected.append(item_id)
    return selected


def visible_ids(value, items):
    if value == "all":
        return [item[0] for item in items]
    return normalize_selection(value, items)
