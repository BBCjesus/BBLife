import re
from html import escape, unescape
from html.parser import HTMLParser

from django.utils.html import strip_tags

REVIEW_HTML_PREFIX = "<!--lifeos-review-html-->"


class _RichTextSanitizer(HTMLParser):
    allowed_tags = {"mark", "p", "div", "br", "strong", "b", "em", "i", "u", "s", "ul", "ol", "li", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "pre", "code", "hr", "a", "table", "thead", "tbody", "tr", "th", "td"}
    void_tags = {"br", "hr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag not in self.allowed_tags:
            return
        if tag == "mark":
            color = dict(attrs).get("data-highlight", "yellow")
            if color not in {"yellow", "red", "green", "blue", "pink"}:
                color = "yellow"
            self.parts.append(f'<mark data-highlight="{color}">')
        elif tag == "a":
            href = dict(attrs).get("href") or ""
            if href.lower().startswith(("https://", "http://")):
                self.parts.append(f'<a href="{escape(href, quote=True)}" target="_blank" rel="noopener noreferrer">')
            else:
                self.parts.append("<a>")
        else:
            self.parts.append(f"<{tag}>")

    def handle_endtag(self, tag):
        if tag in self.allowed_tags and tag not in self.void_tags:
            self.parts.append(f"</{tag}>")

    def handle_data(self, data):
        self.parts.append(escape(data))

    def handle_entityref(self, name):
        self.parts.append(f"&amp;{escape(name)};")

    def handle_charref(self, name):
        self.parts.append(f"&amp;#{escape(name)};")

    def handle_comment(self, data):
        return


def sanitize_rich_text(content):
    sanitizer = _RichTextSanitizer()
    sanitizer.feed(content)
    sanitizer.close()
    return "".join(sanitizer.parts)


def review_rich_html(value):
    if value.startswith(REVIEW_HTML_PREFIX):
        return sanitize_rich_text(value[len(REVIEW_HTML_PREFIX):])
    return None


def rich_text_to_plain(html):
    with_breaks = re.sub(r"<(?:br|hr)>|</(?:p|div|li|h[1-6]|blockquote|pre|td|th|tr)>", "\n", html)
    return unescape(strip_tags(with_breaks)).strip()


def clean_review_value(value):
    html = review_rich_html(value)
    if html is None:
        return value
    if rich_text_to_plain(html) or "<hr>" in html:
        return REVIEW_HTML_PREFIX + html
    return ""
