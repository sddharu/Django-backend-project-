from django.db.models.signals import post_save
from django.dispatch import receiver
from django.db import transaction
from .models import DonorProfile

@receiver(post_save, sender=DonorProfile)
def generate_donor_id(sender, instance, created, **kwargs):
    if created and not instance.donor_id:
        with transaction.atomic():
            last = (
                DonorProfile.objects
                .select_for_update()
                .order_by("-id")
                .first()
            )

            next_number = 1
            if last and last.donor_id:
                next_number = int(last.donor_id.split("-")[1]) + 1

            instance.donor_id = f"DNL-{next_number:03d}"
            instance.save()
