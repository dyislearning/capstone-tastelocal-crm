from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import Review


@receiver(post_save, sender=Review)
@receiver(post_delete, sender=Review)
def update_vendor_rating(sender, instance, **kwargs):
    if instance.vendor_id:
        instance.vendor.recalculate_rating()