# ── Add these to your core/views.py ──────────────────────────────────────
# The service worker MUST be served from the root path (/service-worker.js)
# so it can control all pages. Add this view and url pattern.

from django.http import HttpResponse
from django.views.decorators.cache import never_cache

@never_cache
def service_worker(request):
    """
    Serve the service worker JS from root scope.
    MUST be at / (not /static/) for it to control all pages.
    """
    import os
    sw_path = os.path.join(os.path.dirname(__file__), '..', 'static', 'js', 'service-worker.js')
    sw_path = os.path.normpath(sw_path)
    try:
        with open(sw_path, 'r') as f:
            content = f.read()
    except FileNotFoundError:
        # Fallback: minimal service worker
        content = "// Service worker placeholder"
    return HttpResponse(
        content,
        content_type='application/javascript',
        headers={
            'Service-Worker-Allowed': '/',
            'Cache-Control': 'no-cache, no-store, must-revalidate',
        }
    )

# ── Add to your urls.py (root urls.py, not app urls.py) ───────────────────
# from core.views import service_worker
#
# urlpatterns = [
#     path('service-worker.js', service_worker, name='service_worker'),
#     path('manifest.json',
#          django.views.static.serve,
#          {'document_root': settings.STATIC_ROOT, 'path': 'manifest.json'}),
#     # ... your existing urls
# ]
