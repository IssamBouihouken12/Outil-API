from django.db import models


class JmxHistory(models.Model):
    name = models.CharField(max_length=255)
    source_filename = models.CharField(max_length=255, blank=True)
    jmx_filename = models.CharField(max_length=255, blank=True)
    download_url = models.CharField(max_length=500, blank=True)
    payload_format = models.CharField(max_length=20, default="json")
    apis_count = models.PositiveIntegerField(default=0)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name
