"""Server-only liveness route; never invokes business views or the ORM."""
from django.http import JsonResponse, HttpResponseForbidden
from django.urls import path
from .urls import urlpatterns as application_patterns


def health(request):
    return JsonResponse({'status': 'ok'})


def registration_disabled(request):
    return HttpResponseForbidden('Server accounts must be prepared offline.')


urlpatterns = [path('__health__/', health),
               path('accounts/first-account/', registration_disabled, name='first_account'),
               *application_patterns]
