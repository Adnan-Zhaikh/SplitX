"""
URL routes for the receipts app. Included under ``/api/`` by ``config/urls.py``.

Endpoints:
    POST /api/receipts/scan/
    GET  /api/receipts/
    GET  /api/receipts/{id}/
    POST /api/receipts/{id}/confirm/
"""

from django.urls import path

from .views import ReceiptViewSet

app_name = "receipts"

urlpatterns = [
    path(
        "receipts/scan/",
        ReceiptViewSet.as_view({"post": "scan"}),
        name="receipt-scan",
    ),
    path(
        "receipts/",
        ReceiptViewSet.as_view({"get": "list"}),
        name="receipt-list",
    ),
    path(
        "receipts/<int:pk>/",
        ReceiptViewSet.as_view({"get": "retrieve"}),
        name="receipt-detail",
    ),
    path(
        "receipts/<int:pk>/confirm/",
        ReceiptViewSet.as_view({"post": "confirm"}),
        name="receipt-confirm",
    ),
]
