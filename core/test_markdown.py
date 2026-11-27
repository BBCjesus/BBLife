from django.test import SimpleTestCase
from .rich_text import sanitize_rich_text, review_rich_html, REVIEW_HTML_PREFIX


class HighlightPersistenceTests(SimpleTestCase):
    def test_highlight_colors_and_bold_survive_sanitizing(self):
        for color in ("yellow", "green", "blue", "pink"):
            html = f'<p><mark data-highlight="{color}"><strong>重点</strong></mark></p>'
            self.assertEqual(sanitize_rich_text(html), html)
            self.assertEqual(review_rich_html(REVIEW_HTML_PREFIX + html), html)

    def test_highlight_rejects_arbitrary_attributes_and_colors(self):
        html = '<mark data-highlight="red" onclick="bad()" style="color:red">文字</mark>'
        self.assertEqual(sanitize_rich_text(html), '<mark data-highlight="yellow">文字</mark>')
