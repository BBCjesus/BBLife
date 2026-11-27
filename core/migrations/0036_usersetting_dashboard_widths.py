from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0035_usersetting_reminder_days"),
    ]

    operations = [
        migrations.AddField(
            model_name="usersetting",
            name="dashboard_widths",
            field=models.TextField(blank=True, default=""),
        ),
    ]
