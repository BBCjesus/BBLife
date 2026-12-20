from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('core', '0062_windows_preferences')]
    operations = [migrations.AddField(model_name='usersetting', name='avatar_icon', field=models.TextField(blank=True, default=''))]
