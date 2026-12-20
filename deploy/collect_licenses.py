"""Copy licenses from the installed Linux runtime into the offline static payload."""
from importlib.metadata import distribution
from pathlib import Path
import shutil
import sysconfig

target = Path('/app/static/core/licenses')
shutil.copyfile(Path(sysconfig.get_path('stdlib')) / 'LICENSE.txt', target / 'python.txt')
for name in ('gunicorn', 'packaging'):
    dist = distribution(name)
    licenses = [item for item in dist.files if item.name.startswith('LICENSE')]
    if not licenses:
        raise RuntimeError('Installed package license missing: ' + name)
    (target / (name + '.txt')).write_text('\n\n'.join(
        dist.locate_file(item).read_text(encoding='utf-8') for item in sorted(licenses)), encoding='utf-8')
