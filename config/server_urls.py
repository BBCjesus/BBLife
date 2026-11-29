"""Server-only liveness route; never invokes business views or the ORM."""
from django.http import JsonResponse
from django.urls import path
from .urls import urlpatterns as application_patterns


def health(request):
    return JsonResponse({'status': 'ok'})


urlpatterns = [path('__health__/', health), *application_patterns]
