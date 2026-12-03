from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('core', '0059_retire_domains')]

    operations = [
        migrations.AddField(model_name='usersetting', name='display_name', field=models.CharField(max_length=24, blank=True, default='')),
        migrations.AddField(model_name='usersetting', name='dashboard_tagline', field=models.CharField(max_length=80, blank=True, default='')),
        migrations.AddField(model_name='usersetting', name='brand_icon', field=models.TextField(blank=True, default='')),
        migrations.AddField(model_name='usersetting', name='habit_icon', field=models.TextField(blank=True, default='')),
    ]
