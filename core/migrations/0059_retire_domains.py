from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [('core', '0058_retire_legacy_domains')]

    operations = [
        migrations.RemoveField(model_name='project', name='domain'),
        migrations.RemoveField(model_name='task', name='domain'),
        migrations.DeleteModel(name='Domain'),
    ]
