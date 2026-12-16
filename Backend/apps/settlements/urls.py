"""
URL routes for the settlements app. Included under ``/api/`` by ``config/urls.py``.

Endpoints:
    GET  /api/settlements/summary/
    GET  /api/settlements/balances/
    GET  /api/settlements/suggestions/
    POST /api/settlements/record/
    GET  /api/settlements/history/
    GET  /api/settlements/{id}/
    POST /api/settlements/{id}/complete/
    POST /api/settlements/{id}/cancel/
"""

from django.urls import path

from .views import SettlementViewSet

app_name = "settlements"

urlpatterns = [
    path(
        "settlements/summary/",
        SettlementViewSet.as_view({"get": "summary"}),
        name="settlement-summary",
    ),
    path(
        "settlements/balances/",
        SettlementViewSet.as_view({"get": "balances"}),
        name="settlement-balances",
    ),
    path(
        "settlements/suggestions/",
        SettlementViewSet.as_view({"get": "suggestions"}),
        name="settlement-suggestions",
    ),
    path(
        "settlements/record/",
        SettlementViewSet.as_view({"post": "record"}),
        name="settlement-record",
    ),
    path(
        "settlements/history/",
        SettlementViewSet.as_view({"get": "history"}),
        name="settlement-history",
    ),
    path(
        "settlements/<int:pk>/",
        SettlementViewSet.as_view({"get": "retrieve"}),
        name="settlement-detail",
    ),
    path(
        "settlements/<int:pk>/complete/",
        SettlementViewSet.as_view({"post": "complete"}),
        name="settlement-complete",
    ),
    path(
        "settlements/<int:pk>/cancel/",
        SettlementViewSet.as_view({"post": "cancel"}),
        name="settlement-cancel",
    ),
]
