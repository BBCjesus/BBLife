"""Private HTTP liveness and SQLite readiness routes for server deployments."""
from contextlib import closing
from pathlib import Path
import sqlite3

from django.conf import settings
from django.http import HttpResponseForbidden, JsonResponse
from django.urls import path
from django.views.decorators.http import require_safe

from .urls import urlpatterns as application_patterns


def health(request):
    return JsonResponse({'status': 'ok'})


@require_safe
def readiness(request):
    database = Path(settings.DATABASES['default']['NAME'])
    headers = {'Cache-Control': 'no-store'}
    try:
        with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True, timeout=0.5)) as connection:
            connection.execute('SELECT 1 FROM auth_user LIMIT 1').fetchone()
    except sqlite3.Error:
        return JsonResponse({'status': 'unavailable'}, status=503, headers=headers)
    return JsonResponse({'status': 'ok'}, headers=headers)


def registration_disabled(request):
    return HttpResponseForbidden('Server accounts must be prepared offline.')


urlpatterns = [path('__health__/', health),
               path('__ready__/', readiness),
               path('accounts/first-account/', registration_disabled, name='first_account'),
               *application_patterns]
