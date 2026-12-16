"""
URL routes for the expenses app. Included under ``/api/`` by ``config/urls.py``.

Endpoints:
    GET    /api/expenses/
    POST   /api/expenses/
    GET    /api/expenses/{id}/
    PATCH  /api/expenses/{id}/
    DELETE /api/expenses/{id}/
    GET    /api/groups/{group_id}/expenses/
"""

from django.urls import path

from .views import ExpenseViewSet

app_name = "expenses"

urlpatterns = [
    path(
        "expenses/",
        ExpenseViewSet.as_view({"get": "list", "post": "create"}),
        name="expense-list",
    ),
    path(
        "expenses/<int:pk>/",
        ExpenseViewSet.as_view(
            {"get": "retrieve", "patch": "partial_update", "delete": "destroy"}
        ),
        name="expense-detail",
    ),
    path(
        "groups/<int:group_id>/expenses/",
        ExpenseViewSet.as_view({"get": "group_expenses"}),
        name="group-expenses",
    ),
]
