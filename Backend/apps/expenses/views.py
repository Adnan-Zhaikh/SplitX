"""
Expense API views.

Routes (mapped in ``urls.py``):

    GET    /api/expenses/                          expenses in my groups
    POST   /api/expenses/                          create expense + splits
    GET    /api/expenses/{id}/                     detail (group members)
    PATCH  /api/expenses/{id}/                     edit (creator/payer/admin)
    DELETE /api/expenses/{id}/                     delete (creator/payer/admin)
    GET    /api/groups/{group_id}/expenses/        expenses of one group

``get_queryset()`` only returns expenses whose group has the caller as an
active member, so non-members receive 404 (the existence of the expense/group
is not leaked).  Edit/delete rights (creator, payer, or group admin) are
enforced in ``apps.expenses.services`` and raise 403 ``expense_edit_forbidden``.
"""

from django.db.models import Prefetch
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from apps.groups.models import Group
from apps.groups.services import get_active_membership

from . import services
from .models import Expense, ExpenseSplit
from .serializers import ExpenseSerializer, ExpenseWriteSerializer


class ExpenseViewSet(ModelViewSet):
    """ModelViewSet backing every ``/api/expenses/*`` endpoint."""

    queryset = Expense.objects.all()
    serializer_class = ExpenseSerializer
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        # Unmapped methods (e.g. PUT) must return 405, not 403.
        if getattr(self, "action", None) is None:
            return []
        return [IsAuthenticated()]

    def get_queryset(self):
        """Expenses from groups where the requesting user is an active member."""
        user = self.request.user
        if not (user and user.is_authenticated):
            return Expense.objects.none()
        splits_qs = ExpenseSplit.objects.select_related("user").order_by("id")
        return (
            Expense.objects.filter(
                group__members__user=user, group__members__is_active=True
            )
            .select_related("group", "paid_by", "created_by", "receipt")
            .prefetch_related(Prefetch("splits", queryset=splits_qs))
            .distinct()
        )

    def _filter_by_group(self, queryset):
        raw = self.request.query_params.get("group") or self.request.query_params.get(
            "groupId"
        )
        if raw in (None, ""):
            return queryset
        try:
            group_id = int(raw)
        except (TypeError, ValueError):
            raise ValidationError({"group": ["Enter a valid integer."]}) from None
        return queryset.filter(group_id=group_id)

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------

    def list(self, request, *args, **kwargs):
        """GET /api/expenses/ (optional ``?group=<id>`` filter)."""
        queryset = self._filter_by_group(self.get_queryset())
        serializer = ExpenseSerializer(
            queryset, many=True, context={"request": request}
        )
        return Response(serializer.data, status=status.HTTP_200_OK)

    def create(self, request, *args, **kwargs):
        """POST /api/expenses/ -> 201 with the expense and its splits."""
        serializer = ExpenseWriteSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        expense = services.create_expense(user=request.user, data=serializer.validated_data)
        expense = self.get_queryset().get(pk=expense.pk)
        return Response(
            ExpenseSerializer(expense, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    def retrieve(self, request, *args, **kwargs):
        """GET /api/expenses/{id}/ -> 200 for active group members."""
        expense = self.get_object()
        return Response(
            ExpenseSerializer(expense, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )

    def partial_update(self, request, *args, **kwargs):
        """PATCH /api/expenses/{id}/ -> creator, payer or group admin only."""
        expense = self.get_object()
        serializer = ExpenseWriteSerializer(
            expense, data=request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        updated = services.update_expense(
            expense=expense, data=serializer.validated_data, user=request.user
        )
        updated = self.get_queryset().get(pk=updated.pk)
        return Response(
            ExpenseSerializer(updated, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )

    def destroy(self, request, *args, **kwargs):
        """DELETE /api/expenses/{id}/ -> 204 (creator, payer or admin)."""
        expense = self.get_object()
        services.delete_expense(expense=expense, user=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    # ------------------------------------------------------------------
    # Group expenses
    # ------------------------------------------------------------------

    def group_expenses(self, request, group_id=None):
        """GET /api/groups/{group_id}/expenses/ -> active members only."""
        try:
            group_pk = int(group_id)
        except (TypeError, ValueError):
            raise NotFound("Group not found.") from None
        group = Group.objects.filter(pk=group_pk).first()
        if group is None or get_active_membership(group, request.user) is None:
            raise NotFound("Group not found.")
        expenses = self.get_queryset().filter(group_id=group.pk)
        serializer = ExpenseSerializer(
            expenses, many=True, context={"request": request}
        )
        return Response(serializer.data, status=status.HTTP_200_OK)
