"""Versioned plain Markdown for reversible blackboard editing; legacy HTML stays readable."""

MARKDOWN_PREFIX = '<!--bblife-blackboard-markdown:1-->\n'


def markdown_value(content):
    if not content.startswith(MARKDOWN_PREFIX):
        return None
    source = content[len(MARKDOWN_PREFIX):].replace('\r\n', '\n').replace('\r', '\n')
    return MARKDOWN_PREFIX + source if source.strip() else ''
