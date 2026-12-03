"""Application identity; development builds are not public release artifacts."""
import re

VERSION = '1.0.0-dev'


def version_tuple(value):
    match = re.fullmatch(r'(\d+)\.(\d+)\.(\d+)(-dev)?', value)
    if not match:
        raise ValueError('不支持此软件版本标识。')
    return (*map(int, match.group(1, 2, 3)), not bool(match[4]))
