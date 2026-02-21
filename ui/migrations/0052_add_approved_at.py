from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('ui', '0051_charitystory_rejection_reason_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='charitystory',
            name='approved_at',
            field=models.DateTimeField(null=True, blank=True),
        ),
    ]
