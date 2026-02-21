# ui/apps.py
from django.apps import AppConfig
from django.db.models.signals import post_migrate

class BlogConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ui"

class UiConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ui"

    def ready(self):
        # Import receivers so post_migrate handlers are registered
        from .models import charity_default_blog_master_data, donor_default_blog_master_data  # noqa: F401

