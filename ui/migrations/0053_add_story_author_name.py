from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('ui', '0052_add_approved_at'),
    ]

    operations = [
        migrations.AddField(
            model_name='charitystory',
            name='story_author_name',
            field=models.CharField(max_length=100, null=True, blank=True),
        ),
    ]
