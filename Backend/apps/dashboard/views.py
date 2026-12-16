"""Dashboard API view."""

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services


class DashboardView(APIView):
    """GET /api/dashboard/ -> aggregated dashboard for the authenticated user."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        payload = services.build_dashboard_payload(request.user, request=request)
        return Response(payload, status=status.HTTP_200_OK)
