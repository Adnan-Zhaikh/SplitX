"""URL routes for the dashboard app. Included under ``/api/`` by ``config/urls.py``.

Endpoints:
    GET /api/dashboard/
"""

from django.urls import path

from .views import DashboardView

app_name = "dashboard"

urlpatterns = [
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
]
