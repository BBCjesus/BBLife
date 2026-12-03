"""Retired endpoint: stale pages must not persist browser drafts on the server."""
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST


@login_required
@require_POST
def browser_backup(request):
    return JsonResponse({'ok': False, 'error': 'browser_backup_retired'}, status=410)
