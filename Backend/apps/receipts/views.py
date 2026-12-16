"""
Receipt scanner API views.

Routes (mapped in ``urls.py``):

    POST /api/receipts/scan/            upload + OCR a receipt (group members)
    GET  /api/receipts/                 receipts in my groups (?group=<id>)
    GET  /api/receipts/{id}/            receipt detail (group members)
    POST /api/receipts/{id}/confirm/    save reviewed values + confirm receipt

``get_queryset()`` limits every read/confirm to receipts whose group has the
caller as an active member, so other users receive 404 and never see receipt
images or OCR data.  Scanning validates membership in the service layer.
"""

from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from . import services
from .models import Receipt
from .serializers import (
    ReceiptConfirmSerializer,
    ReceiptScanSerializer,
    ReceiptSerializer,
)


class ReceiptViewSet(ModelViewSet):
    """ModelViewSet backing every ``/api/receipts/*`` endpoint."""

    queryset = Receipt.objects.all()
    serializer_class = ReceiptSerializer
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        # Unmapped methods (e.g. PUT/DELETE) must return 405, not 403.
        if getattr(self, "action", None) is None:
            return []
        return [IsAuthenticated()]

    def get_queryset(self):
        """Receipts belonging to groups where the caller is an active member."""
        user = self.request.user
        if not (user and user.is_authenticated):
            return Receipt.objects.none()
        return (
            Receipt.objects.filter(
                group__members__user=user, group__members__is_active=True
            )
            .select_related("group", "uploaded_by")
            .prefetch_related("expenses")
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

    def _serialize(self, receipt, request):
        return ReceiptSerializer(receipt, context={"request": request}).data

    # ------------------------------------------------------------------
    # Endpoints
    # ------------------------------------------------------------------

    def scan(self, request, *args, **kwargs):
        """POST /api/receipts/scan/ -> 201 with OCR draft values."""
        serializer = ReceiptScanSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        receipt = services.create_and_scan_receipt(
            user=request.user,
            group=serializer.validated_data["group"],
            image=serializer.validated_data["image"],
        )
        receipt = self.get_queryset().get(pk=receipt.pk)
        return Response(
            self._serialize(receipt, request),
            status=status.HTTP_201_CREATED,
        )

    def list(self, request, *args, **kwargs):
        """GET /api/receipts/ (optional ``?group=<id>`` filter)."""
        queryset = self._filter_by_group(self.get_queryset())
        serializer = ReceiptSerializer(queryset, many=True, context={"request": request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    def retrieve(self, request, *args, **kwargs):
        """GET /api/receipts/{id}/ -> 200 for active group members."""
        receipt = self.get_object()
        return Response(
            self._serialize(receipt, request),
            status=status.HTTP_200_OK,
        )

    def confirm(self, request, *args, **kwargs):
        """POST /api/receipts/{id}/confirm/ -> 200 with the confirmed receipt.

        The payload may contain reviewed/corrected ``merchant_name``,
        ``receipt_date`` and ``extracted_total`` (all optional).  Confirming
        only finalises the receipt; it does not create an expense.
        """
        receipt = self.get_object()
        serializer = ReceiptConfirmSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        updated = services.confirm_receipt(
            receipt=receipt, user=request.user, data=serializer.validated_data
        )
        updated = self.get_queryset().get(pk=updated.pk)
        return Response(
            self._serialize(updated, request),
            status=status.HTTP_200_OK,
        )
