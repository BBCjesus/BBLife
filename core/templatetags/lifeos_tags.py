from django import template
from core.rich_text import review_rich_html, rich_text_to_plain
register = template.Library()

@register.filter
def get_item(mapping, key):
    return mapping.get(key, 0)


@register.filter
def review_excerpt(value):
    html = review_rich_html(value or "")
    return value if html is None else " ".join(rich_text_to_plain(html).split())


@register.filter
def review_editor_html(value):
    return review_rich_html(value or "") or ""
