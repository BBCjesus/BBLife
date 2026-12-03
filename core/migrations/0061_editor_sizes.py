from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('core', '0060_user_appearance')]
    operations = [
        migrations.AddField(model_name='usersetting', name='editor_sizes',
                            field=models.JSONField(blank=True, default=dict)),
    ]
