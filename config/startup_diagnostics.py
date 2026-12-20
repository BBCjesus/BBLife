"""Startup evidence without exception text, locals, config values or user data."""
import json
from pathlib import Path
import platform
import sys
import traceback

from .instance import reject_links


def record_failure(root, stage, error):
    try:
        path = Path(root) / 'logs/startup-diagnostic.json'
        reject_links(path)
        record = {'stage': stage, 'exception_type': type(error).__name__, 'architecture': platform.machine(),
                  'python': platform.python_version(),
                  'frames': [{'file': frame.filename, 'line': frame.lineno, 'function': frame.name}
                             for frame in traceback.extract_tb(error.__traceback__)]}
        module = sys.modules.get('django.contrib.admin.sites')
        if module is not None:
            proxy = getattr(module, 'site', None)
            wrapped = object.__getattribute__(proxy, '_wrapped') if proxy is not None else None
            record['admin'] = {'module': module.__file__, 'proxy_type': type(proxy).__name__,
                               'wrapped_type': type(wrapped).__name__,
                               'wrapped_class_is_default_adminsite': type(wrapped) is getattr(module, 'AdminSite', None),
                               'functional_module': getattr(sys.modules.get('django.utils.functional'), '__file__', None)}
        path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        return path
    except (OSError, ValueError, TypeError):
        return None
