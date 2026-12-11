"""URL configuration. Accounts' client API lives under /api/v1/ (plus the
app-level session/me endpoints it ships at the same prefix), its admin API
under /api/v1/admin/ -- both copied verbatim, see the plan's transplant
notes. Documents is client-only, under /documents/api/client/v1/."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import HttpResponse
from django.urls import include, path

import accounts.urls
import documents.urls


def healthz(request):
    """ALB/EB target-group health check -- no DB/auth dependency."""
    return HttpResponse("ok")


urlpatterns = [
    path("healthz/", healthz),
    path("admin/", admin.site.urls),
    path("api/v1/admin/", include(accounts.urls.admin_urlpatterns)),
    path("api/v1/", include("accounts.urls")),
    path("documents/", include("documents.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
