from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import ReleaseEvidence


@receiver(post_delete, sender=ReleaseEvidence)
def delete_evidence_file(sender, instance, **kwargs):
    if instance.file:
        instance.file.delete(save=False)
