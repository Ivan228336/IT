from modules.product.models import Product
from modules.product.tests.base import BaseAPITestCase


class ModerationTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.author = self.create_user("author@example.com")
        self.moderator = self.create_user("mod@example.com", role="Moderator")
        self.admin = self.create_user("admin@example.com", role="Admin")
        self.superuser = self.create_user("root@example.com", is_superuser=True, is_staff=True)
        self.pending = self.create_product(self.author, status=Product.ModerationStatus.PENDING, title="Ожидает")
        self.approved = self.create_product(self.author, status=Product.ModerationStatus.APPROVED, title="Одобрен")
        self.rejected = self.create_product(
            self.author, status=Product.ModerationStatus.REJECTED, title="Отклонён", moderation_comment="Старая причина"
        )

    def test_list_requires_auth(self):
        self.assertEqual(self.api_get("/api/product/moderation/").status_code, 401)

    def test_list_forbidden_for_non_moderator(self):
        self.assertEqual(self.api_get("/api/product/moderation/", user=self.author).status_code, 403)

    def test_list_default_pending(self):
        for user in (self.moderator, self.admin, self.superuser):
            resp = self.api_get("/api/product/moderation/", user=user)
            self.assertEqual(resp.status_code, 200, user.email)
            data = resp.json()
            self.assertEqual(data["pagination"]["total_items"], 1)
            self.assertEqual(data["items"][0]["id"], self.pending.id)
            self.assertIsNotNone(data["items"][0]["file"])

    def test_list_filter_status(self):
        resp = self.api_get("/api/product/moderation/", user=self.moderator, data={"moderation_status": "REJECTED"})
        data = resp.json()
        self.assertEqual(data["pagination"]["total_items"], 1)
        self.assertEqual(data["items"][0]["id"], self.rejected.id)

        resp = self.api_get("/api/product/moderation/", user=self.moderator, data={"moderation_status": "APPROVED"})
        self.assertEqual(resp.json()["items"][0]["id"], self.approved.id)

    def test_list_pagination(self):
        self.create_product(self.author, status=Product.ModerationStatus.PENDING, title="Второй")
        data = self.api_get("/api/product/moderation/", user=self.moderator, data={"limit": 1, "offset": 0}).json()
        self.assertEqual(data["pagination"]["total_items"], 2)
        self.assertEqual(len(data["items"]), 1)

    def test_moderate_requires_auth(self):
        url = f"/api/product/id/{self.pending.id}/moderate/"
        self.assertEqual(self.api_post(url, {"moderation_status": "APPROVED"}).status_code, 401)

    def test_moderate_forbidden_for_non_moderator(self):
        url = f"/api/product/id/{self.pending.id}/moderate/"
        resp = self.api_post(url, {"moderation_status": "APPROVED"}, user=self.author)
        self.assertEqual(resp.status_code, 403)
        self.pending.refresh_from_db()
        self.assertEqual(self.pending.moderation_status, Product.ModerationStatus.PENDING)

    def test_moderate_not_found(self):
        resp = self.api_post("/api/product/id/999999/moderate/", {"moderation_status": "APPROVED"}, user=self.moderator)
        self.assertEqual(resp.status_code, 404)

    def test_moderate_validation(self):
        url = f"/api/product/id/{self.pending.id}/moderate/"
        resp = self.api_post(url, {"moderation_status": "PENDING"}, user=self.moderator)
        self.assertEqual(resp.status_code, 422)
        resp = self.api_post(url, {}, user=self.moderator)
        self.assertEqual(resp.status_code, 422)

    def test_moderate_approve(self):
        url = f"/api/product/id/{self.pending.id}/moderate/"
        resp = self.api_post(url, {"moderation_status": "APPROVED", "comment": " Всё хорошо "}, user=self.moderator)
        self.assertEqual(resp.status_code, 200, resp.content)
        data = resp.json()
        self.assertEqual(data["moderation_status"], "APPROVED")
        self.assertEqual(data["moderation_comment"], "Всё хорошо")
        self.assertIsNotNone(data["moderated_at"])

        self.pending.refresh_from_db()
        self.assertEqual(self.pending.moderation_status, Product.ModerationStatus.APPROVED)
        self.assertIsNotNone(self.pending.moderated_at)

        catalog = self.api_get("/api/product/all/").json()
        self.assertIn(self.pending.id, {item["id"] for item in catalog["items"]})

    def test_moderate_reject_requires_comment(self):
        url = f"/api/product/id/{self.pending.id}/moderate/"
        for payload in (
            {"moderation_status": "REJECTED"},
            {"moderation_status": "REJECTED", "comment": "   "},
        ):
            resp = self.api_post(url, payload, user=self.moderator)
            self.assertEqual(resp.status_code, 400)
        self.pending.refresh_from_db()
        self.assertEqual(self.pending.moderation_status, Product.ModerationStatus.PENDING)

    def test_moderate_reject(self):
        url = f"/api/product/id/{self.pending.id}/moderate/"
        resp = self.api_post(
            url, {"moderation_status": "REJECTED", "comment": "Нарушены авторские права"}, user=self.moderator
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["moderation_status"], "REJECTED")
        self.assertEqual(data["moderation_comment"], "Нарушены авторские права")
        self.assertIsNotNone(data["moderated_at"])

        catalog = self.api_get("/api/product/all/").json()
        self.assertNotIn(self.pending.id, {item["id"] for item in catalog["items"]})

        # Автор видит причину отказа в своих продуктах
        my = self.api_get("/api/product/my/", user=self.author, data={"moderation_status": "REJECTED"}).json()
        found = next(item for item in my["items"] if item["id"] == self.pending.id)
        self.assertEqual(found["moderation_comment"], "Нарушены авторские права")

    def test_admin_and_superuser_can_moderate(self):
        second = self.create_product(self.author, status=Product.ModerationStatus.PENDING, title="Второй")
        self.assertEqual(
            self.api_post(
                f"/api/product/id/{second.id}/moderate/", {"moderation_status": "APPROVED"}, user=self.admin
            ).status_code,
            200,
        )
        third = self.create_product(self.author, status=Product.ModerationStatus.PENDING, title="Третий")
        self.assertEqual(
            self.api_post(
                f"/api/product/id/{third.id}/moderate/", {"moderation_status": "APPROVED"}, user=self.superuser
            ).status_code,
            200,
        )
