from django.urls import path
from .views import (
    generate_jmx,
    health_check,
    jmx_history,
    jmx_history_content,
    jmx_history_detail,
)

urlpatterns = [
    path("health/", health_check, name="health_check"),
    path("generate-jmx/", generate_jmx, name="generate_jmx"),
    path("history/", jmx_history, name="jmx_history"),
    path("history/<int:history_id>/", jmx_history_detail, name="jmx_history_detail"),
    path("history/<int:history_id>/jmx/", jmx_history_content, name="jmx_history_content"),
]
