from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('core', '0061_editor_sizes')]
    operations = [
        migrations.AlterField(model_name='usersetting', name='theme', field=models.CharField(choices=[('charcoal', '深色 Charcoal'), ('light', '浅色')], default='light', max_length=12)),
        migrations.AddField(model_name='usersetting', name='dashboard_subtitle', field=models.CharField(blank=True, default='', max_length=80)),
        migrations.AddField(model_name='usersetting', name='show_weekday', field=models.BooleanField(default=True)),
        migrations.AddField(model_name='usersetting', name='bookmark_tip_dismissed', field=models.BooleanField(default=False)),
    ]
