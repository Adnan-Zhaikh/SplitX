"""
Root URL configuration for the SplitX backend.

All API routes live under ``/api/``.  Each app exposes its own ``urls.py`` and
is included here; later tasks add their includes (e.g. ``apps.expenses.urls``,
``apps.receipts.urls``, ``apps.settlements.urls``) the same way.

Included route groups:
  * ``apps.accounts.urls``     -> /api/auth/...
  * ``apps.groups.urls``       -> /api/groups/...
  * ``apps.invitations.urls``  -> /api/invitations/...
  * ``apps.expenses.urls``     -> /api/expenses/..., /api/groups/{id}/expenses/
  * ``apps.receipts.urls``     -> /api/receipts/...
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("apps.accounts.urls")),
    path("api/", include("apps.groups.urls")),
    path("api/", include("apps.invitations.urls")),
    path("api/", include("apps.expenses.urls")),
    path("api/", include("apps.receipts.urls")),
]

# Serve uploaded media (profile pictures, later receipts) during development.
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
