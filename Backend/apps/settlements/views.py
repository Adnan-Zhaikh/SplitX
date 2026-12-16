"""
Settlement API views.

Routes (mapped in ``urls.py``):

    GET  /api/settlements/summary/       balance summary (optional ?group=<id>)
    GET  /api/settlements/balances/      per-member balances (optional ?group=<id>)
    GET  /api/settlements/suggestions/   optimised suggested transfers (?group optional)
    POST /api/settlements/record/        record a payment (transactional)
    GET  /api/settlements/history/       settlement history (?group, ?status optional)
    GET  /api/settlements/{id}/          settlement detail
    POST /api/settlements/{id}/complete/ complete a pending settlement (workflow)
    POST /api/settlements/{id}/cancel/   cancel a pending settlement

Read endpoints are scoped to groups where the caller has an active membership:
filtering by a group the caller cannot access returns 404 and settlement
records from other groups are invisible (404), so existence is never leaked.
"""

from django.db.models import Q
from rest_framework import status, viewsets
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.groups.models import Group
from apps.groups.services import get_active_membership

from . import services
from .models import Settlement
from .serializers import (
    SettlementRecordSerializer,
    SettlementSerializer,
    serialize_group_balances_payload,
    serialize_group_suggestions_payload,
    serialize_summary_payload,
)


class SettlementViewSet(viewsets.ViewSet):
    """ViewSet backing every ``/api/settlements/*`` endpoint."""

    permission_classes = [IsAuthenticated]
    serializer_class = SettlementSerializer

    def get_permissions(self):
        # Unmapped methods (e.g. PUT) must return 405, not 401/403.
        if getattr(self, "action", None) is None:
            return []
        return [IsAuthenticated()]

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _filter_group(self, request):
        """Resolve the optional ``?group=`` / ``?groupId=`` filter.

        Returns the group when the caller is an active member; returns ``None``
        when no filter was supplied.  A non-existent or inaccessible group is
        reported as 404 so group existence is not leaked.
        """
        raw = request.query_params.get("group") or request.query_params.get(
            "groupId"
        )
        if raw in (None, ""):
            return None
        try:
            group_id = int(raw)
        except (TypeError, ValueError):
            raise ValidationError({"group": ["Enter a valid integer."]}) from None
        group = Group.objects.filter(pk=group_id).first()
        if group is None or get_active_membership(group, request.user) is None:
            raise NotFound("Group not found.")
        return group

    def _history_queryset(self, user):
        return (
            Settlement.objects.filter(
                group__members__user=user,
                group__members__is_active=True,
            )
            .select_related("group", "paid_by", "paid_to")
            .distinct()
        )

    # ------------------------------------------------------------------
    # Read endpoints
    # ------------------------------------------------------------------

    def summary(self, request):
        """GET /api/settlements/summary/ -> balances summary for the caller."""
        group = self._filter_group(request)
        summary = services.compute_summary(request.user, group=group)
        return Response(
            serialize_summary_payload(summary, request=request),
            status=status.HTTP_200_OK,
        )

    def balances(self, request):
        """GET /api/settlements/balances/ -> per-member balances per group."""
        group = self._filter_group(request)
        if group is not None:
            ledger = services.build_group_ledger(group)
            return Response(
                serialize_group_balances_payload(
                    group, request.user, request=request, ledger=ledger
                ),
                status=status.HTTP_200_OK,
            )

        groups = services.get_user_active_groups(request.user)
        payload = [
            serialize_group_balances_payload(active_group, request.user, request=request)
            for active_group in groups
        ]
        return Response({"groups": payload}, status=status.HTTP_200_OK)

    def suggestions(self, request):
        """GET /api/settlements/suggestions/ -> optimised suggested transfers.

        Suggestions are computed on the fly and are never persisted; they do
        not count as payments until recorded and completed.
        """
        group = self._filter_group(request)
        if group is not None:
            ledger = services.build_group_ledger(group)
            return Response(
                serialize_group_suggestions_payload(
                    group, request=request, ledger=ledger
                ),
                status=status.HTTP_200_OK,
            )

        groups = services.get_user_active_groups(request.user)
        payload = [
            serialize_group_suggestions_payload(
                active_group, request=request
            )
            for active_group in groups
        ]
        return Response({"groups": payload}, status=status.HTTP_200_OK)

    def history(self, request):
        """GET /api/settlements/history/ -> settlements visible to the caller.

        Optional filters: ``?group=<id>`` / ``?groupId=<id>`` and
        ``?status=pending|completed|cancelled``.
        """
        group = self._filter_group(request)
        queryset = self._history_queryset(request.user)
        if group is not None:
            queryset = queryset.filter(group=group)

        raw_status = request.query_params.get("status")
        if raw_status not in (None, ""):
            normalized = raw_status.strip().lower()
            if normalized not in Settlement.Status.values:
                raise ValidationError(
                    {
                        "status": [
                            f"Unsupported status. Choose one of: {', '.join(Settlement.Status.values)}."
                        ]
                    }
                )
            queryset = queryset.filter(status=normalized)

        queryset = queryset.order_by("-created_at", "-id")
        serializer = SettlementSerializer(
            queryset, many=True, context={"request": request}
        )
        return Response(serializer.data, status=status.HTTP_200_OK)

    def retrieve(self, request, pk=None):
        """GET /api/settlements/{id}/ -> settlement detail for active members."""
        settlement = services.get_settlement_for_user(request.user, pk)
        return Response(
            SettlementSerializer(settlement, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )

    # ------------------------------------------------------------------
    # Write endpoints
    # ------------------------------------------------------------------

    def record(self, request):
        """POST /api/settlements/record/ -> 201 with the recorded settlement."""
        serializer = SettlementRecordSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        settlement = services.record_settlement(
            user=request.user, data=serializer.validated_data
        )
        settlement = (
            Settlement.objects.select_related("group", "paid_by", "paid_to")
            .get(pk=settlement.pk)
        )
        return Response(
            SettlementSerializer(settlement, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    def complete(self, request, pk=None):
        """POST /api/settlements/{id}/complete/ -> complete a pending payment."""
        settlement = services.get_settlement_for_user(request.user, pk)
        updated = services.complete_settlement(user=request.user, settlement=settlement)
        return Response(
            SettlementSerializer(updated, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )

    def cancel(self, request, pk=None):
        """POST /api/settlements/{id}/cancel/ -> cancel a pending payment."""
        settlement = services.get_settlement_for_user(request.user, pk)
        updated = services.cancel_settlement(user=request.user, settlement=settlement)
        return Response(
            SettlementSerializer(updated, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )
