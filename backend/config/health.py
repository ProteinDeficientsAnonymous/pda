from django.http import JsonResponse


def health_view(_request):
    # No DB query: Railway keeps polling after deploy and restarts the app when this fails.
    return JsonResponse({"status": "ok"})
