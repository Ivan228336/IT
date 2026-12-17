from django.test import SimpleTestCase, override_settings

ORIGIN = "http://localhost:4200"


@override_settings(CORS_ALLOWED_ORIGINS=[ORIGIN])
class CorsMiddlewareTests(SimpleTestCase):
    def test_response_has_cors_headers_for_allowed_origin(self):
        response = self.client.get("/api/health/", HTTP_ORIGIN=ORIGIN)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Access-Control-Allow-Origin"], ORIGIN)
        self.assertIn("Origin", response["Vary"])

    def test_no_cors_headers_for_foreign_origin(self):
        response = self.client.get("/api/health/", HTTP_ORIGIN="http://evil.example")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("Access-Control-Allow-Origin", response)

    def test_preflight_returns_204_without_view(self):
        response = self.client.options(
            "/api/wallet/",
            HTTP_ORIGIN=ORIGIN,
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS="authorization, content-type",
        )
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response["Access-Control-Allow-Origin"], ORIGIN)
        self.assertIn("POST", response["Access-Control-Allow-Methods"])
        self.assertEqual(response["Access-Control-Allow-Headers"], "authorization, content-type")

    def test_preflight_foreign_origin_is_not_allowed(self):
        response = self.client.options(
            "/api/wallet/",
            HTTP_ORIGIN="http://evil.example",
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
        )
        self.assertNotEqual(response.status_code, 204)
        self.assertNotIn("Access-Control-Allow-Origin", response)

    def test_cors_headers_added_to_error_response(self):
        response = self.client.get("/api/wallet/", HTTP_ORIGIN=ORIGIN)
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response["Access-Control-Allow-Origin"], ORIGIN)
