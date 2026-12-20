"""Run explicit release checks with synthetic configuration and in-memory test DB."""
import argparse
import json
import os
from pathlib import Path
import sys

SOURCE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SOURCE))
sys.dont_write_bytecode = True

from config.environment import KEYS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    parser.add_argument('tests', nargs='+', help='Explicit unittest/Django labels')
    args = parser.parse_args()
    for key in KEYS | {'BBLIFE_ENV_FILE', 'DJANGO_SETTINGS_MODULE', 'PYTHONPATH', 'PYTHONHOME'}:
        os.environ.pop(key, None)
    os.environ.update(DJANGO_SECRET_KEY='synthetic-release-check-only', DJANGO_SETTINGS_MODULE='config.settings',
                      PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8')
    # Child workers use this same isolated runtime, never a developer venv.
    os.environ['PYTHONPATH'] = str(Path(sys.executable).parent / 'Lib/site-packages')
    import django
    from django.conf import settings
    settings.DATABASES['default']['NAME'] = ':memory:'
    settings.DATABASES['default'].setdefault('TEST', {})['NAME'] = ':memory:'
    django.setup()
    from django.test.runner import DiscoverRunner
    runner = DiscoverRunner(verbosity=1, interactive=False)
    count = runner.build_suite(args.tests).countTestCases()
    failures = runner.run_tests(args.tests)
    report = {'python': sys.version.split()[0], 'django': django.get_version(), 'tests': count,
              'failures': failures, 'labels': args.tests, 'synthetic_data_only': True, 'production_accessed': False}
    from scripts.build_windows_source_payload import source_fingerprint
    report['source_fingerprint'] = source_fingerprint()
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return bool(failures)


if __name__ == '__main__': raise SystemExit(main())
