from django.conf import settings
from django.db import models


class Backup(models.Model):
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    filename = models.CharField(max_length=255)
    size_mb = models.FloatField(default=0)
    status = models.CharField(max_length=30, default='created')  # created | synced_yandex_disk | restored
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
