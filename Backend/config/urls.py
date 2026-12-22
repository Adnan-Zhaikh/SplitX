"""
Root URL configuration for the SplitX backend.

All API routes live under ``/api/``.  Each app exposes its own ``urls.py`` and
is included here.

Included route groups:
  * ``apps.accounts.urls``     -> /api/auth/...
  * ``apps.groups.urls``       -> /api/groups/...
  * ``apps.invitations.urls``  -> /api/invitations/...
  * ``apps.expenses.urls``     -> /api/expenses/..., /api/groups/{id}/expenses/
  * ``apps.receipts.urls``     -> /api/receipts/...
  * ``apps.settlements.urls``  -> /api/settlements/...
  * ``apps.dashboard.urls``    -> /api/dashboard/
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve as serve_media

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("apps.accounts.urls")),
    path("api/", include("apps.groups.urls")),
    path("api/", include("apps.invitations.urls")),
    path("api/", include("apps.expenses.urls")),
    path("api/", include("apps.receipts.urls")),
    path("api/", include("apps.settlements.urls")),
    path("api/", include("apps.dashboard.urls")),
]

# Serve uploaded media (profile pictures, group images, receipts).  Without
# this, every avatar/receipt URL the API returns would 404 in production.
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
elif getattr(settings, "SERVE_MEDIA", False):
    urlpatterns += [
        re_path(
            rf"^{settings.MEDIA_URL.lstrip('/')}(?P<path>.*)$",
            serve_media,
            {"document_root": settings.MEDIA_ROOT},
        ),
    ]
