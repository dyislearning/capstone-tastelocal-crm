# Generated manually for TasteLocal translation updates

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0002_add_review_token'),
    ]

    operations = [
        migrations.AddField(
            model_name='vendor',
            name='preferred_language',
            field=models.CharField(default='English', max_length=50),
        ),
        migrations.AddField(
            model_name='booking',
            name='translated_vendor_note',
            field=models.TextField(blank=True),
        ),
    ]