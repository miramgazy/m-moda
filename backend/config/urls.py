from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.db import connection
from django.urls import include, path
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@api_view(['GET'])
@permission_classes([AllowAny])
def health_check(request):
    db_ok = True
    db_error = None
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
    except Exception as exc:
        db_ok = False
        db_error = str(exc)

    payload = {
        'status': 'ok' if db_ok else 'degraded',
        'database': 'connected' if db_ok else 'error',
    }
    if db_error:
        payload['detail'] = db_error
    return Response(payload, status=200 if db_ok else 503)


urlpatterns = [
    path('administrator/', admin.site.urls),
    path('api/health/', health_check, name='health-check'),
    path('api/', include('catalog.urls')),
    path('api/', include('accounts.urls')),
    path('api/', include('orders.urls')),
    path('api/', include('telegram_bot.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
