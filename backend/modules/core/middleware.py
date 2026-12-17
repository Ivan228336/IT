from django.conf import settings
from django.http import HttpResponse
from django.utils.cache import patch_vary_headers


class CorsMiddleware:
    """CORS для фронтенда: запросы с разрешённых Origin из CORS_ALLOWED_ORIGINS."""

    ALLOWED_METHODS = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
    ALLOWED_HEADERS = "Authorization, Content-Type, Accept, X-Requested-With"
    MAX_AGE = "86400"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        origin = request.headers.get("Origin")
        allowed_origins = getattr(settings, "CORS_ALLOWED_ORIGINS", [])
        allowed = bool(origin) and origin in allowed_origins

        # Preflight-запрос браузера обрабатываем без вызова view
        if allowed and request.method == "OPTIONS" and "HTTP_ACCESS_CONTROL_REQUEST_METHOD" in request.META:
            response = HttpResponse(status=204)
            response["Access-Control-Allow-Methods"] = self.ALLOWED_METHODS
            requested_headers = request.headers.get("Access-Control-Request-Headers")
            response["Access-Control-Allow-Headers"] = requested_headers or self.ALLOWED_HEADERS
            response["Access-Control-Max-Age"] = self.MAX_AGE
        else:
            response = self.get_response(request)

        if allowed:
            response["Access-Control-Allow-Origin"] = origin
            patch_vary_headers(response, ["Origin"])

        return response
