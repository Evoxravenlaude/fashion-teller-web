from django.http import JsonResponse
from django.urls import include, path

from core.views_extra import health

urlpatterns = [
    path('', health),                                          # what is connected; also at /api/v1/health/
    path('healthz', lambda r: JsonResponse({'ok': True})),     # for a host's own "is the process up" probe: asks nothing of the database
    path('api/v1/', include('core.urls')),
]
