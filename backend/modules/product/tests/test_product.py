from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from modules.product.models import Deal, Product, Transaction
from modules.product.tests.base import BaseAPITestCase, image_upload


class ProductCatalogTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.author = self.create_user("author@example.com")
        self.other = self.create_user("other@example.com")
        self.approved = self.create_product(self.author, title="Одобренный", price="100.00")
        self.approved.tags.set([self.tag])
        self.approved2 = self.create_product(
            self.author, title="Курс Python", price="250.50", category=self.category2, with_file=False
        )
        self.approved2.tags.set([self.tag2])
        self.pending = self.create_product(self.author, status=Product.ModerationStatus.PENDING, title="На модерации")
        self.rejected = self.create_product(self.author, status=Product.ModerationStatus.REJECTED, title="Отклонённый")
        self.draft = self.create_product(author=self.other, status=Product.ModerationStatus.DRAFT, title="Черновик")

    def test_catalog_returns_only_approved(self):
        resp = self.api_get("/api/product/all/")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["pagination"]["total_items"], 2)
        ids = {item["id"] for item in data["items"]}
        self.assertEqual(ids, {self.approved.id, self.approved2.id})
        for item in data["items"]:
            self.assertNotIn("moderation_status", item)
            self.assertIn("category", item)
            self.assertIn("author", item)

    def test_catalog_filters(self):
        resp = self.api_get("/api/product/all/", data={"search": "python"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["pagination"]["total_items"], 1)
        self.assertEqual(resp.json()["items"][0]["id"], self.approved2.id)

        resp = self.api_get("/api/product/all/", data={"category_id": self.category2.id})
        self.assertEqual([i["id"] for i in resp.json()["items"]], [self.approved2.id])

        resp = self.api_get("/api/product/all/", data={"author_id": self.other.id})
        self.assertEqual(resp.json()["pagination"]["total_items"], 0)

        resp = self.api_get("/api/product/all/", data={"price_min": "150"})
        self.assertEqual([i["id"] for i in resp.json()["items"]], [self.approved2.id])

        resp = self.api_get("/api/product/all/", data={"price_max": "150"})
        self.assertEqual([i["id"] for i in resp.json()["items"]], [self.approved.id])

        resp = self.api_get("/api/product/all/", data={"tag_id": self.tag2.id})
        self.assertEqual([i["id"] for i in resp.json()["items"]], [self.approved2.id])

    def test_catalog_pagination(self):
        resp = self.api_get("/api/product/all/", data={"limit": 1, "offset": 0})
        data = resp.json()
        self.assertEqual(data["pagination"]["total_items"], 2)
        self.assertEqual(data["pagination"]["limit"], 1)
        self.assertEqual(len(data["items"]), 1)

        resp = self.api_get("/api/product/all/", data={"limit": 1, "offset": 1})
        self.assertEqual(len(resp.json()["items"]), 1)
        self.assertNotEqual(resp.json()["items"][0]["id"], data["items"][0]["id"])

        resp = self.api_get("/api/product/all/", data={"limit": 0})
        self.assertEqual(resp.status_code, 422)
        resp = self.api_get("/api/product/all/", data={"offset": -1})
        self.assertEqual(resp.status_code, 422)

    def test_categories_and_tags_public(self):
        resp = self.api_get("/api/product/categories/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual({c["name"] for c in resp.json()}, {"Книги", "Курсы"})

        resp = self.api_get("/api/product/tags/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual({t["name"] for t in resp.json()}, {"python", "django"})

    def test_detail_approved_public_and_file_hidden(self):
        resp = self.api_get(f"/api/product/id/{self.approved.id}/")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["title"], "Одобренный")
        self.assertEqual(data["price"], "100.00")
        self.assertIsNone(data["file"])
        self.assertEqual(data["moderation_status"], "APPROVED")
        self.assertEqual([t["name"] for t in data["tags"]], ["python"])

    def test_detail_approved_author_sees_file(self):
        resp = self.api_get(f"/api/product/id/{self.approved.id}/", user=self.author)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["file"].endswith("demo.txt"))

    def test_detail_pending_visibility(self):
        url = f"/api/product/id/{self.pending.id}/"
        self.assertEqual(self.api_get(url).status_code, 404)
        self.assertEqual(self.api_get(url, user=self.other).status_code, 404)

        resp = self.api_get(url, user=self.author)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["moderation_status"], "PENDING")
        self.assertIsNotNone(resp.json()["file"])

    def test_detail_pending_moderator_sees(self):
        moderator = self.create_user("mod@example.com", role="Moderator")
        resp = self.api_get(f"/api/product/id/{self.pending.id}/", user=moderator)
        self.assertEqual(resp.status_code, 200)

    def test_detail_not_found(self):
        self.assertEqual(self.api_get("/api/product/id/999999/").status_code, 404)

    def test_catalog_and_detail_show_image(self):
        product = self.create_product(self.author, title="С обложкой")
        product.image = image_upload()
        product.save()

        item = self.api_get("/api/product/all/", data={"search": "обложк"}).json()["items"][0]
        self.assertTrue(item["image"].endswith("cover.png"))

        without_image = self.api_get("/api/product/all/", data={"search": "Курс Python"}).json()["items"][0]
        self.assertIsNone(without_image["image"])

        detail = self.api_get(f"/api/product/id/{product.id}/").json()
        self.assertTrue(detail["image"].endswith("cover.png"))


class ProductCreateTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.author = self.create_user("author@example.com")
        self.other = self.create_user("other@example.com")
        self.url = "/api/product/"

    def test_create_requires_auth(self):
        self.assertEqual(self.api_post_multipart(self.url, {"title": "x"}).status_code, 401)

    def test_create_success_with_file_and_tags(self):
        upload = SimpleUploadedFile("guide.txt", b"file body", content_type="text/plain")
        resp = self.api_post_multipart(
            self.url,
            {
                "title": "Новый продукт",
                "description": "Описание",
                "price": "199.99",
                "category_id": self.category.id,
                "tags": [self.tag.id, self.tag2.id],
                "file": upload,
            },
            user=self.author,
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        data = resp.json()
        self.assertEqual(data["title"], "Новый продукт")
        self.assertEqual(data["moderation_status"], "PENDING")
        self.assertIsNotNone(data["file"])
        self.assertEqual(data["price"], "199.99")
        self.assertEqual({t["id"] for t in data["tags"]}, {self.tag.id, self.tag2.id})

        product = Product.objects.get(id=data["id"])
        self.assertEqual(product.author, self.author)
        self.assertEqual(product.moderation_status, Product.ModerationStatus.PENDING)
        self.assertTrue(product.file.name.endswith(".txt"))
        self.assertEqual(product.tags.count(), 2)

    def test_create_without_file(self):
        resp = self.api_post_multipart(
            self.url,
            {
                "title": "Без файла",
                "description": "Описание",
                "price": "10.00",
                "category_id": self.category.id,
            },
            user=self.author,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIsNone(resp.json()["file"])
        self.assertIsNone(resp.json()["image"])
        self.assertEqual(resp.json()["tags"], [])

    def test_create_with_image(self):
        resp = self.api_post_multipart(
            self.url,
            {
                "title": "С картинкой",
                "description": "Описание",
                "price": "10.00",
                "category_id": self.category.id,
                "image": image_upload(),
            },
            user=self.author,
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        data = resp.json()
        self.assertTrue(data["image"].endswith("cover.png"))
        self.assertEqual(data["moderation_status"], "PENDING")
        product = Product.objects.get(id=data["id"])
        self.assertTrue(product.image.name.endswith(".png"))

    def test_create_invalid_image(self):
        upload = SimpleUploadedFile("bad.png", b"not an image", content_type="image/png")
        resp = self.api_post_multipart(
            self.url,
            {
                "title": "Плохая картинка",
                "description": "Описание",
                "price": "10.00",
                "category_id": self.category.id,
                "image": upload,
            },
            user=self.author,
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("изображением", resp.json()["detail"])
        self.assertFalse(Product.objects.filter(title="Плохая картинка").exists())

    def test_create_invalid_category(self):
        resp = self.api_post_multipart(
            self.url,
            {"title": "T", "description": "D", "price": "10.00", "category_id": 999999},
            user=self.author,
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("Категория", resp.json()["detail"])

    def test_create_invalid_tags(self):
        resp = self.api_post_multipart(
            self.url,
            {
                "title": "T",
                "description": "D",
                "price": "10.00",
                "category_id": self.category.id,
                "tags": [999999],
            },
            user=self.author,
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("тег", resp.json()["detail"].lower())

    def test_create_validation_errors(self):
        for fields in (
            {"title": "T", "description": "D", "price": "0", "category_id": self.category.id},
            {"title": "T", "description": "D", "price": "-5", "category_id": self.category.id},
            {"title": "T", "description": "D", "price": "abc", "category_id": self.category.id},
            {"title": "", "description": "D", "price": "10", "category_id": self.category.id},
            {"title": "T", "price": "10", "category_id": self.category.id},
        ):
            resp = self.api_post_multipart(self.url, fields, user=self.author)
            self.assertEqual(resp.status_code, 422, fields)


class ProductUpdateTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.author = self.create_user("author@example.com")
        self.other = self.create_user("other@example.com")
        self.product = self.create_product(self.author, status=Product.ModerationStatus.PENDING)

    def test_update_requires_auth(self):
        resp = self.api_patch(f"/api/product/{self.product.id}/", {"title": "New"})
        self.assertEqual(resp.status_code, 401)

    def test_update_not_found(self):
        resp = self.api_patch("/api/product/999999/", {"title": "New"}, user=self.author)
        self.assertEqual(resp.status_code, 404)

    def test_update_forbidden_for_non_author(self):
        resp = self.api_patch(f"/api/product/{self.product.id}/", {"title": "New"}, user=self.other)
        self.assertEqual(resp.status_code, 403)

    def test_update_fields_and_tags(self):
        resp = self.api_patch(
            f"/api/product/{self.product.id}/",
            {
                "title": "Новое название",
                "description": "Новое описание",
                "price": "55.50",
                "category_id": self.category2.id,
                "tags": [self.tag.id],
            },
            user=self.author,
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        data = resp.json()
        self.assertEqual(data["title"], "Новое название")
        self.assertEqual(data["description"], "Новое описание")
        self.assertEqual(data["price"], "55.50")
        self.assertEqual(data["category"]["id"], self.category2.id)
        self.assertEqual([t["id"] for t in data["tags"]], [self.tag.id])
        self.assertEqual(data["moderation_status"], "PENDING")

    def test_update_invalid_category_and_tags(self):
        resp = self.api_patch(
            f"/api/product/{self.product.id}/", {"category_id": 999999}, user=self.author
        )
        self.assertEqual(resp.status_code, 400)
        resp = self.api_patch(f"/api/product/{self.product.id}/", {"tags": [999999]}, user=self.author)
        self.assertEqual(resp.status_code, 400)
        resp = self.api_patch(f"/api/product/{self.product.id}/", {"price": "0"}, user=self.author)
        self.assertEqual(resp.status_code, 422)

    def test_update_approved_resets_to_pending(self):
        self.product.moderation_status = Product.ModerationStatus.APPROVED
        self.product.moderation_comment = "Всё хорошо"
        self.product.moderated_at = timezone.now()
        self.product.save()

        resp = self.api_patch(f"/api/product/{self.product.id}/", {"title": "Правка"}, user=self.author)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["moderation_status"], "PENDING")
        self.assertEqual(resp.json()["moderation_comment"], "")
        self.assertIsNone(resp.json()["moderated_at"])

        self.product.refresh_from_db()
        self.assertEqual(self.product.moderation_status, Product.ModerationStatus.PENDING)
        self.assertIsNone(self.product.moderated_at)

    def test_update_rejected_resets_to_pending(self):
        self.product.moderation_status = Product.ModerationStatus.REJECTED
        self.product.moderation_comment = "Плохо"
        self.product.save()

        resp = self.api_patch(f"/api/product/{self.product.id}/", {"description": "Исправлено"}, user=self.author)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["moderation_status"], "PENDING")
        self.assertEqual(resp.json()["moderation_comment"], "")

    def test_empty_update_keeps_status(self):
        self.product.moderation_status = Product.ModerationStatus.APPROVED
        self.product.save()
        resp = self.api_patch(f"/api/product/{self.product.id}/", {}, user=self.author)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["moderation_status"], "APPROVED")


class ProductFileTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.author = self.create_user("author@example.com")
        self.other = self.create_user("other@example.com")
        self.product = self.create_product(self.author, status=Product.ModerationStatus.APPROVED)

    def test_update_file_requires_auth(self):
        upload = SimpleUploadedFile("new.txt", b"new")
        resp = self.api_patch_multipart(f"/api/product/{self.product.id}/file/", {"file": upload})
        self.assertEqual(resp.status_code, 401)

    def test_update_file_forbidden(self):
        upload = SimpleUploadedFile("new.txt", b"new")
        resp = self.api_patch_multipart(f"/api/product/{self.product.id}/file/", {"file": upload}, user=self.other)
        self.assertEqual(resp.status_code, 403)

    def test_update_file_not_found(self):
        upload = SimpleUploadedFile("new.txt", b"new")
        resp = self.api_patch_multipart("/api/product/999999/file/", {"file": upload}, user=self.author)
        self.assertEqual(resp.status_code, 404)

    def test_update_file_success_resets_moderation(self):
        upload = SimpleUploadedFile("new.txt", b"new content")
        resp = self.api_patch_multipart(
            f"/api/product/{self.product.id}/file/", {"file": upload}, user=self.author
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        data = resp.json()
        self.assertIsNotNone(data["file"])
        self.assertTrue(data["file"].endswith("new.txt"))
        self.assertEqual(data["moderation_status"], "PENDING")

    def test_update_file_missing(self):
        resp = self.api_patch_multipart(f"/api/product/{self.product.id}/file/", {}, user=self.author)
        self.assertEqual(resp.status_code, 422)


class ProductImageTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.author = self.create_user("author@example.com")
        self.other = self.create_user("other@example.com")
        self.product = self.create_product(self.author, status=Product.ModerationStatus.APPROVED)

    def test_update_image_requires_auth(self):
        resp = self.api_patch_multipart(f"/api/product/{self.product.id}/image/", {"image": image_upload()})
        self.assertEqual(resp.status_code, 401)

    def test_update_image_forbidden(self):
        resp = self.api_patch_multipart(
            f"/api/product/{self.product.id}/image/", {"image": image_upload()}, user=self.other
        )
        self.assertEqual(resp.status_code, 403)

    def test_update_image_not_found(self):
        resp = self.api_patch_multipart("/api/product/999999/image/", {"image": image_upload()}, user=self.author)
        self.assertEqual(resp.status_code, 404)

    def test_update_image_success_resets_moderation(self):
        resp = self.api_patch_multipart(
            f"/api/product/{self.product.id}/image/", {"image": image_upload("new_cover.png")}, user=self.author
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        data = resp.json()
        self.assertTrue(data["image"].endswith("new_cover.png"))
        self.assertEqual(data["moderation_status"], "PENDING")
        self.product.refresh_from_db()
        self.assertTrue(self.product.image.name.endswith("new_cover.png"))
        self.assertEqual(self.product.moderation_status, Product.ModerationStatus.PENDING)

    def test_update_image_missing(self):
        resp = self.api_patch_multipart(f"/api/product/{self.product.id}/image/", {}, user=self.author)
        self.assertEqual(resp.status_code, 422)

    def test_update_image_invalid(self):
        upload = SimpleUploadedFile("bad.png", b"not an image", content_type="image/png")
        resp = self.api_patch_multipart(
            f"/api/product/{self.product.id}/image/", {"image": upload}, user=self.author
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("изображением", resp.json()["detail"])
        self.product.refresh_from_db()
        self.assertEqual(self.product.moderation_status, Product.ModerationStatus.APPROVED)


class ProductDeleteTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.author = self.create_user("author@example.com")
        self.other = self.create_user("other@example.com")
        self.product = self.create_product(self.author, status=Product.ModerationStatus.PENDING)

    def test_delete_requires_auth(self):
        self.assertEqual(self.api_delete(f"/api/product/{self.product.id}/").status_code, 401)

    def test_delete_not_found(self):
        self.assertEqual(self.api_delete("/api/product/999999/", user=self.author).status_code, 404)

    def test_delete_forbidden(self):
        self.assertEqual(
            self.api_delete(f"/api/product/{self.product.id}/", user=self.other).status_code, 403
        )

    def test_delete_success(self):
        resp = self.api_delete(f"/api/product/{self.product.id}/", user=self.author)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["success"])
        self.assertFalse(Product.objects.filter(id=self.product.id).exists())

    def test_delete_blocked_when_deals_exist(self):
        product = self.create_product(self.author)
        self.make_deal(self.other, product)
        resp = self.api_delete(f"/api/product/{product.id}/", user=self.author)
        self.assertEqual(resp.status_code, 400)
        self.assertTrue(Product.objects.filter(id=product.id).exists())


class MyProductsTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.author = self.create_user("author@example.com")
        self.other = self.create_user("other@example.com")
        self.p1 = self.create_product(self.author, status=Product.ModerationStatus.PENDING, title="P1")
        self.p2 = self.create_product(
            self.author, status=Product.ModerationStatus.REJECTED, title="P2", moderation_comment="Нужны правки"
        )
        self.p3 = self.create_product(self.author, status=Product.ModerationStatus.APPROVED, title="P3")
        self.foreign = self.create_product(self.other, status=Product.ModerationStatus.APPROVED, title="Чужой")

    def test_my_requires_auth(self):
        self.assertEqual(self.api_get("/api/product/my/").status_code, 401)

    def test_my_returns_only_own(self):
        resp = self.api_get("/api/product/my/", user=self.author)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["pagination"]["total_items"], 3)
        self.assertEqual({i["id"] for i in data["items"]}, {self.p1.id, self.p2.id, self.p3.id})
        rejected = next(i for i in data["items"] if i["id"] == self.p2.id)
        self.assertEqual(rejected["moderation_comment"], "Нужны правки")

    def test_my_filter_by_status(self):
        resp = self.api_get("/api/product/my/", user=self.author, data={"moderation_status": "REJECTED"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["pagination"]["total_items"], 1)
        self.assertEqual(data["items"][0]["id"], self.p2.id)

    def test_my_pagination(self):
        resp = self.api_get("/api/product/my/", user=self.author, data={"limit": 2, "offset": 0})
        self.assertEqual(len(resp.json()["items"]), 2)
        self.assertEqual(resp.json()["pagination"]["total_items"], 3)
        resp = self.api_get("/api/product/my/", user=self.author, data={"limit": 2, "offset": 2})
        self.assertEqual(len(resp.json()["items"]), 1)

    def test_my_without_products(self):
        stranger = self.create_user("stranger@example.com")
        resp = self.api_get("/api/product/my/", user=stranger)
        self.assertEqual(resp.json()["pagination"]["total_items"], 0)


class ProductDownloadTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.author = self.create_user("author@example.com")
        self.buyer = self.create_user("buyer@example.com")
        self.other = self.create_user("other@example.com")
        self.moderator = self.create_user("mod@example.com", role="Moderator")
        self.arbitrator = self.create_user("arb@example.com", role="Arbitrator")
        self.product = self.create_product(self.author)

    def read_response(self, resp):
        return b"".join(resp.streaming_content)

    def test_download_requires_auth(self):
        resp = self.api_get(f"/api/product/id/{self.product.id}/download/")
        self.assertEqual(resp.status_code, 401)

    def test_download_not_found(self):
        resp = self.api_get("/api/product/id/999999/download/", user=self.buyer)
        self.assertEqual(resp.status_code, 404)

    def test_download_without_file(self):
        product = self.create_product(self.author, with_file=False)
        resp = self.api_get(f"/api/product/id/{product.id}/download/", user=self.author)
        self.assertEqual(resp.status_code, 404)

    def test_download_author_and_moderation(self):
        for user in (self.author, self.moderator, self.arbitrator):
            resp = self.api_get(f"/api/product/id/{self.product.id}/download/", user=user)
            self.assertEqual(resp.status_code, 200, user.email)
            self.assertEqual(self.read_response(resp), b"secret product content")

    def test_download_denied_without_purchase(self):
        resp = self.api_get(f"/api/product/id/{self.product.id}/download/", user=self.buyer)
        self.assertEqual(resp.status_code, 403)

    def test_download_denied_while_deal_awaits_or_disputed(self):
        deal = self.make_deal(self.buyer, self.product)
        resp = self.api_get(f"/api/product/id/{self.product.id}/download/", user=self.buyer)
        self.assertEqual(resp.status_code, 403)

        deal.dispute("Не подошло")
        resp = self.api_get(f"/api/product/id/{self.product.id}/download/", user=self.buyer)
        self.assertEqual(resp.status_code, 403)

    def test_download_allowed_after_confirm(self):
        deal = self.make_deal(self.buyer, self.product)
        deal.confirm()
        resp = self.api_get(f"/api/product/id/{self.product.id}/download/", user=self.buyer)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.read_response(resp), b"secret product content")

    def test_download_allowed_after_seller_decision(self):
        deal = self.make_deal(self.buyer, self.product)
        deal.dispute("Спор")
        deal.resolve(Deal.ArbitratorDecision.SELLER, "Автор прав", self.arbitrator)
        resp = self.api_get(f"/api/product/id/{self.product.id}/download/", user=self.buyer)
        self.assertEqual(resp.status_code, 200)
        self.read_response(resp)

    def test_download_denied_after_refund(self):
        deal = self.make_deal(self.buyer, self.product)
        deal.dispute("Спор")
        deal.resolve(Deal.ArbitratorDecision.REFUND, "Возврат", self.arbitrator)
        resp = self.api_get(f"/api/product/id/{self.product.id}/download/", user=self.buyer)
        self.assertEqual(resp.status_code, 403)

    def test_download_pending_hidden_from_stranger(self):
        product = self.create_product(self.author, status=Product.ModerationStatus.PENDING)
        resp = self.api_get(f"/api/product/id/{product.id}/download/", user=self.other)
        self.assertEqual(resp.status_code, 404)
        resp = self.api_get(f"/api/product/id/{product.id}/download/", user=self.moderator)
        self.assertEqual(resp.status_code, 200)
        self.read_response(resp)
