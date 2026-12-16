"""
URL routes for the invitations app.  Included under ``/api/`` by ``config/urls.py``.

Endpoints:
    POST /api/invitations/
    GET  /api/invitations/{token}/
    POST /api/invitations/{token}/accept/
    POST /api/invitations/{id}/cancel/
"""

from django.urls import path

from .views import InvitationViewSet

app_name = "invitations"

urlpatterns = [
    path(
        "invitations/",
        InvitationViewSet.as_view({"post": "create"}),
        name="invitation-create",
    ),
    path(
        "invitations/<str:token>/",
        InvitationViewSet.as_view({"get": "retrieve"}),
        name="invitation-detail",
    ),
    path(
        "invitations/<str:token>/accept/",
        InvitationViewSet.as_view({"post": "accept"}),
        name="invitation-accept",
    ),
    path(
        "invitations/<int:pk>/cancel/",
        InvitationViewSet.as_view({"post": "cancel"}),
        name="invitation-cancel",
    ),
]
