from django.contrib import admin

from .models import JmxHistory


@admin.register(JmxHistory)
class JmxHistoryAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "source_filename",
        "jmx_filename",
        "payload_format",
        "apis_count",
        "created_at",
    )
    search_fields = ("name", "source_filename", "jmx_filename")
    list_filter = ("payload_format", "created_at")
