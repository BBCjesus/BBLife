"""Source preservation and escaping for the paragraph Markdown editor."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .blackboard_format import MARKDOWN_PREFIX
from .models import BlackboardNote


class BlackboardMarkdownTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='markdown-owner')
        self.client.force_login(self.user)

    def test_highlight_colors_survive_save_and_reload(self):
        for color in ('yellow', 'red', 'pink', 'green', 'blue'):
            raw = MARKDOWN_PREFIX + f'==高亮文字=={{{color}}}'
            self.assertEqual(self.client.post(reverse('blackboard_note_save'), {'content': raw}).status_code, 302)
            self.assertEqual(BlackboardNote.objects.get().content, raw)
            self.assertEqual(self.client.get(reverse('today')).context['blackboard_editor_content'], raw)

    def test_red_legacy_highlight_is_preserved_and_unknown_colors_stay_restricted(self):
        from .rich_text import sanitize_rich_text
        self.assertEqual(sanitize_rich_text('<mark data-highlight="red">文字</mark>'), '<mark data-highlight="red">文字</mark>')
        self.assertEqual(sanitize_rich_text('<mark data-highlight="invalid">文字</mark>'), '<mark data-highlight="yellow">文字</mark>')

    def test_source_markers_and_spaces_survive_save_and_reload(self):
        raw = '## 标题\n\n中文**重点**  \n\n```\n**原文**\n```\n'
        response = self.client.post(reverse('blackboard_note_save'), {'content': MARKDOWN_PREFIX + raw}, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(BlackboardNote.objects.get().content, MARKDOWN_PREFIX + raw)
        page = self.client.get(reverse('today'))
        self.assertEqual(page.context['blackboard_editor_content'], MARKDOWN_PREFIX + raw)

    def test_empty_numbered_items_survive_save_and_reload(self):
        raw = MARKDOWN_PREFIX + '1. \n2. item\n3. '
        response = self.client.post(reverse('blackboard_note_save'), {'content': raw}, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(BlackboardNote.objects.get().content, raw)
        self.assertEqual(self.client.get(reverse('today')).context['blackboard_editor_content'], raw)

    def test_markdown_html_is_escaped_in_the_page(self):
        raw = '<img src=x onerror=alert(1)>\n<script>alert(2)</script>'
        self.client.post(reverse('blackboard_note_save'), {'content': MARKDOWN_PREFIX + raw})
        page = self.client.get(reverse('today'))
        self.assertNotContains(page, '<script>alert(2)</script>')
        self.assertContains(page, '&lt;script&gt;alert(2)&lt;/script&gt;')

    def test_empty_markdown_clears_note_and_legacy_html_is_unchanged(self):
        old = '<h2>原有标题</h2><p><strong>重点</strong></p>'
        self.client.post(reverse('blackboard_note_save'), {'content': old})
        self.assertEqual(BlackboardNote.objects.get().content, old)
        self.client.get(reverse('today'))
        self.assertEqual(BlackboardNote.objects.get().content, old)
        self.client.post(reverse('blackboard_note_save'), {'content': MARKDOWN_PREFIX + '\n  '})
        self.assertFalse(BlackboardNote.objects.exists())
