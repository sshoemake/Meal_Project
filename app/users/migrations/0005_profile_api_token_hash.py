from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("users", "0004_profile_theme")]

    operations = [
        migrations.AddField(
            model_name="profile",
            name="api_token_hash",
            field=models.CharField(
                blank=True,
                editable=False,
                max_length=64,
                null=True,
                unique=True,
            ),
        ),
    ]
