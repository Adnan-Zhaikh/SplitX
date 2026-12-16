"""
URL routes for the groups app.  Included under ``/api/`` by ``config/urls.py``.

Endpoints:
    GET    /api/groups/
    POST   /api/groups/
    GET    /api/groups/{id}/
    PATCH  /api/groups/{id}/
    DELETE /api/groups/{id}/
    GET    /api/groups/{id}/members/
    POST   /api/groups/{id}/members/
    DELETE /api/groups/{id}/members/{user_id}/
"""

from django.urls import path

from .views import GroupViewSet

app_name = "groups"

urlpatterns = [
    path(
        "groups/",
        GroupViewSet.as_view({"get": "list", "post": "create"}),
        name="group-list",
    ),
    path(
        "groups/<int:pk>/",
        GroupViewSet.as_view(
            {"get": "retrieve", "patch": "partial_update", "delete": "destroy"}
        ),
        name="group-detail",
    ),
    path(
        "groups/<int:pk>/members/",
        GroupViewSet.as_view({"get": "members", "post": "add_member"}),
        name="group-members",
    ),
    path(
        "groups/<int:pk>/members/<int:user_id>/",
        GroupViewSet.as_view({"delete": "remove_member"}),
        name="group-member-detail",
    ),
]
