from decimal import Decimal

from modules.product.models import Deal, Product, Transaction, Wallet
from modules.product.tests.base import BaseAPITestCase


class DealBaseTestCase(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.author = self.create_user("author@example.com")
        self.buyer = self.create_user("buyer@example.com")
        self.stranger = self.create_user("stranger@example.com")
        self.arbitrator = self.create_user("arb@example.com", role="Arbitrator")
        self.moderator = self.create_user("mod@example.com", role="Moderator")
        self.staff = self.create_user("staff@example.com", is_staff=True)
        self.product = self.create_product(self.author, price="100.00")


class DealCreateTests(DealBaseTestCase):
    def test_create_requires_auth(self):
        resp = self.api_post("/api/deals/", {"product_id": self.product.id})
        self.assertEqual(resp.status_code, 401)

    def test_create_product_not_found(self):
        resp = self.api_post("/api/deals/", {"product_id": 999999}, user=self.buyer)
        self.assertEqual(resp.status_code, 404)

    def test_create_validation(self):
        self.assertEqual(self.api_post("/api/deals/", {}, user=self.buyer).status_code, 422)
        self.assertEqual(self.api_post("/api/deals/", {"product_id": "abc"}, user=self.buyer).status_code, 422)

    def test_create_pending_product(self):
        product = self.create_product(self.author, status=Product.ModerationStatus.PENDING)
        self.set_balance(self.buyer, "500.00")
        resp = self.api_post("/api/deals/", {"product_id": product.id}, user=self.buyer)
        self.assertEqual(resp.status_code, 400)
        self.assertIn("недоступен", resp.json()["detail"])
        self.assertFalse(Deal.objects.exists())
        self.assertEqual(self.get_balance(self.buyer), Decimal("500.00"))

    def test_create_own_product(self):
        self.set_balance(self.author, "500.00")
        resp = self.api_post("/api/deals/", {"product_id": self.product.id}, user=self.author)
        self.assertEqual(resp.status_code, 400)
        self.assertIn("собственный", resp.json()["detail"])

    def test_create_insufficient_funds(self):
        self.set_balance(self.buyer, "99.99")
        resp = self.api_post("/api/deals/", {"product_id": self.product.id}, user=self.buyer)
        self.assertEqual(resp.status_code, 400)
        self.assertIn("Недостаточно", resp.json()["detail"])
        self.assertFalse(Deal.objects.exists())
        self.assertFalse(Transaction.objects.filter(user=self.buyer).exists())
        self.assertEqual(self.get_balance(self.buyer), Decimal("99.99"))

    def test_create_no_wallet(self):
        resp = self.api_post("/api/deals/", {"product_id": self.product.id}, user=self.buyer)
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(Deal.objects.exists())

    def test_create_success(self):
        self.set_balance(self.buyer, "1000.00")
        resp = self.api_post("/api/deals/", {"product_id": self.product.id}, user=self.buyer)
        self.assertEqual(resp.status_code, 201, resp.content)
        data = resp.json()
        self.assertEqual(data["product"]["id"], self.product.id)
        self.assertEqual(data["product"]["title"], self.product.title)
        self.assertEqual(Decimal(data["amount"]), Decimal("100.00"))
        self.assertEqual(data["buyer"]["id"], self.buyer.id)
        self.assertEqual(data["buyer"]["email"], self.buyer.email)
        self.assertEqual(data["seller"]["id"], self.author.id)
        self.assertEqual(data["status"], "AWAITING_CONFIRMATION")
        self.assertEqual(data["status_display"], "Ожидает подтверждения покупателем")
        self.assertEqual(data["buyer_comment"], "")
        self.assertEqual(data["arbitrator_decision"], "")
        self.assertEqual(data["arbitrator_comment"], "")
        self.assertIsNone(data["resolved_at"])

        deal = Deal.objects.get(id=data["id"])
        self.assertEqual(deal.amount, Decimal("100.00"))
        self.assertEqual(self.get_balance(self.buyer), Decimal("900.00"))
        self.assertEqual(self.get_balance(self.author), Decimal("0.00"))

        tx = Transaction.objects.get(user=self.buyer, deal=deal)
        self.assertEqual(tx.type, Transaction.Type.ESCROW_HOLD)
        self.assertEqual(tx.amount, Decimal("-100.00"))
        self.assertIn(self.product.title, tx.comment)

    def test_create_exact_balance(self):
        self.set_balance(self.buyer, "100.00")
        resp = self.api_post("/api/deals/", {"product_id": self.product.id}, user=self.buyer)
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(self.get_balance(self.buyer), Decimal("0.00"))

    def test_duplicate_active_deal(self):
        self.set_balance(self.buyer, "1000.00")
        self.api_post("/api/deals/", {"product_id": self.product.id}, user=self.buyer)
        resp = self.api_post("/api/deals/", {"product_id": self.product.id}, user=self.buyer)
        self.assertEqual(resp.status_code, 400)
        self.assertIn("уже", resp.json()["detail"])
        self.assertEqual(Deal.objects.count(), 1)
        self.assertEqual(self.get_balance(self.buyer), Decimal("900.00"))

    def test_duplicate_disputed_deal(self):
        deal = self.make_deal(self.buyer, self.product)
        deal.dispute("Спор")
        resp = self.api_post("/api/deals/", {"product_id": self.product.id}, user=self.buyer)
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(Deal.objects.count(), 1)

    def test_duplicate_completed_deal(self):
        deal = self.make_deal(self.buyer, self.product)
        deal.confirm()
        resp = self.api_post("/api/deals/", {"product_id": self.product.id}, user=self.buyer)
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(Deal.objects.count(), 1)

    def test_can_rebuy_after_refund(self):
        deal = self.make_deal(self.buyer, self.product)
        deal.dispute("Спор")
        deal.resolve(Deal.ArbitratorDecision.REFUND, "Возврат", self.arbitrator)

        resp = self.api_post("/api/deals/", {"product_id": self.product.id}, user=self.buyer)
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Deal.objects.count(), 2)


class DealListTests(DealBaseTestCase):
    def setUp(self):
        super().setUp()
        self.author2 = self.create_user("author2@example.com")
        self.second_product = self.create_product(self.author, price="50.00", title="Второй")
        self.third_product = self.create_product(self.author2, price="70.00", title="Третий")
        # Покупатель покупает продукт автора
        self.deal_buy = self.make_deal(self.buyer, self.product)
        # Посторонний покупает второй продукт автора — автор здесь продавец
        self.deal_sell = self.make_deal(self.stranger, self.second_product, funds="500.00")
        # Автор покупает продукт другого автора
        self.deal_author_buy = self.make_deal(self.author, self.third_product, funds="500.00")

    def test_list_requires_auth(self):
        self.assertEqual(self.api_get("/api/deals/").status_code, 401)

    def test_list_buyer_and_seller(self):
        data = self.api_get("/api/deals/", user=self.buyer).json()
        self.assertEqual(data["pagination"]["total_items"], 1)
        self.assertEqual(data["items"][0]["id"], self.deal_buy.id)

        data = self.api_get("/api/deals/", user=self.author).json()
        self.assertEqual(
            {item["id"] for item in data["items"]},
            {self.deal_buy.id, self.deal_sell.id, self.deal_author_buy.id},
        )

        data = self.api_get("/api/deals/", user=self.stranger).json()
        self.assertEqual([i["id"] for i in data["items"]], [self.deal_sell.id])

    def test_list_role_filters(self):
        buyer_deals = self.api_get("/api/deals/", user=self.author, data={"role": "buyer"}).json()
        self.assertEqual([i["id"] for i in buyer_deals["items"]], [self.deal_author_buy.id])

        seller_deals = self.api_get("/api/deals/", user=self.author, data={"role": "seller"}).json()
        self.assertEqual(
            {i["id"] for i in seller_deals["items"]},
            {self.deal_buy.id, self.deal_sell.id},
        )

        all_deals = self.api_get("/api/deals/", user=self.author).json()
        self.assertEqual(all_deals["pagination"]["total_items"], 3)

        resp = self.api_get("/api/deals/", user=self.author, data={"role": "admin"})
        self.assertEqual(resp.status_code, 422)

    def test_list_status_filter(self):
        data = self.api_get("/api/deals/", user=self.buyer, data={"status": "COMPLETED"}).json()
        self.assertEqual(data["pagination"]["total_items"], 0)
        data = self.api_get("/api/deals/", user=self.buyer, data={"status": "AWAITING_CONFIRMATION"}).json()
        self.assertEqual(data["pagination"]["total_items"], 1)

    def test_list_pagination(self):
        data = self.api_get("/api/deals/", user=self.author, data={"limit": 1, "offset": 0}).json()
        self.assertEqual(data["pagination"]["total_items"], 3)
        self.assertEqual(len(data["items"]), 1)


class DealDetailTests(DealBaseTestCase):
    def setUp(self):
        super().setUp()
        self.deal = self.make_deal(self.buyer, self.product)

    def test_detail_requires_auth(self):
        self.assertEqual(self.api_get(f"/api/deals/{self.deal.id}/").status_code, 401)

    def test_detail_not_found(self):
        self.assertEqual(self.api_get("/api/deals/999999/", user=self.buyer).status_code, 404)

    def test_detail_access_matrix(self):
        url = f"/api/deals/{self.deal.id}/"
        for user in (self.buyer, self.author, self.arbitrator, self.moderator, self.staff):
            resp = self.api_get(url, user=user)
            self.assertEqual(resp.status_code, 200, user.email)
            self.assertEqual(resp.json()["id"], self.deal.id)
        resp = self.api_get(url, user=self.stranger)
        self.assertEqual(resp.status_code, 403)


class DealConfirmTests(DealBaseTestCase):
    def setUp(self):
        super().setUp()
        self.deal = self.make_deal(self.buyer, self.product)

    def url(self):
        return f"/api/deals/{self.deal.id}/confirm/"

    def test_confirm_requires_auth(self):
        self.assertEqual(self.api_post(self.url()).status_code, 401)

    def test_confirm_not_found(self):
        self.assertEqual(self.api_post("/api/deals/999999/confirm/", user=self.buyer).status_code, 404)

    def test_confirm_forbidden_not_buyer(self):
        for user in (self.author, self.stranger):
            resp = self.api_post(self.url(), user=user)
            self.assertEqual(resp.status_code, 403, user.email)

    def test_confirm_success(self):
        resp = self.api_post(self.url(), user=self.buyer)
        self.assertEqual(resp.status_code, 200, resp.content)
        data = resp.json()
        self.assertEqual(data["status"], "COMPLETED")
        self.assertEqual(data["status_display"], "Завершена")

        self.deal.refresh_from_db()
        self.assertEqual(self.deal.status, Deal.Status.COMPLETED)
        self.assertTrue(self.deal.is_paid)

        self.assertEqual(self.get_balance(self.buyer), Decimal("900.00"))
        self.assertEqual(self.get_balance(self.author), Decimal("100.00"))
        tx = Transaction.objects.get(user=self.author, deal=self.deal)
        self.assertEqual(tx.type, Transaction.Type.PAYOUT)
        self.assertEqual(tx.amount, Decimal("100.00"))
        self.assertIn(self.product.title, tx.comment)

        # Покупатель получил доступ к файлу
        download = self.api_get(f"/api/product/id/{self.product.id}/download/", user=self.buyer)
        self.assertEqual(download.status_code, 200)
        b"".join(download.streaming_content)

    def test_confirm_twice(self):
        self.api_post(self.url(), user=self.buyer)
        resp = self.api_post(self.url(), user=self.buyer)
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(self.get_balance(self.author), Decimal("100.00"))

    def test_confirm_after_dispute(self):
        self.deal.dispute("Спор")
        resp = self.api_post(self.url(), user=self.buyer)
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(self.get_balance(self.author), Decimal("0.00"))


class DealDisputeTests(DealBaseTestCase):
    def setUp(self):
        super().setUp()
        self.deal = self.make_deal(self.buyer, self.product)

    def url(self):
        return f"/api/deals/{self.deal.id}/dispute/"

    def test_dispute_requires_auth(self):
        self.assertEqual(self.api_post(self.url(), {"comment": "Спор"}).status_code, 401)

    def test_dispute_not_found(self):
        resp = self.api_post("/api/deals/999999/dispute/", {"comment": "Спор"}, user=self.buyer)
        self.assertEqual(resp.status_code, 404)

    def test_dispute_forbidden_not_buyer(self):
        for user in (self.author, self.stranger):
            resp = self.api_post(self.url(), {"comment": "Спор"}, user=user)
            self.assertEqual(resp.status_code, 403, user.email)

    def test_dispute_validation(self):
        self.assertEqual(self.api_post(self.url(), {}, user=self.buyer).status_code, 422)
        for comment in ("", "   "):
            resp = self.api_post(self.url(), {"comment": comment}, user=self.buyer)
            self.assertEqual(resp.status_code, 400)
        self.deal.refresh_from_db()
        self.assertEqual(self.deal.status, Deal.Status.AWAITING_CONFIRMATION)

    def test_dispute_success(self):
        resp = self.api_post(self.url(), {"comment": "  Не подошло описание  "}, user=self.buyer)
        self.assertEqual(resp.status_code, 200, resp.content)
        data = resp.json()
        self.assertEqual(data["status"], "DISPUTED")
        self.assertEqual(data["buyer_comment"], "Не подошло описание")
        self.assertEqual(data["arbitrator_comment"], "")
        self.assertIsNone(data["resolved_at"])

        self.deal.refresh_from_db()
        self.assertEqual(self.deal.status, Deal.Status.DISPUTED)
        self.assertEqual(self.deal.buyer_comment, "Не подошло описание")
        self.assertEqual(self.get_balance(self.author), Decimal("0.00"))

        # Во время спора доступ к файлу закрыт
        download = self.api_get(f"/api/product/id/{self.product.id}/download/", user=self.buyer)
        self.assertEqual(download.status_code, 403)

    def test_dispute_twice(self):
        self.api_post(self.url(), {"comment": "Спор"}, user=self.buyer)
        resp = self.api_post(self.url(), {"comment": "Ещё раз"}, user=self.buyer)
        self.assertEqual(resp.status_code, 400)

    def test_dispute_after_completed(self):
        self.deal.confirm()
        resp = self.api_post(self.url(), {"comment": "Спор"}, user=self.buyer)
        self.assertEqual(resp.status_code, 400)


class DisputeListTests(DealBaseTestCase):
    def setUp(self):
        super().setUp()
        self.deal1 = self.make_deal(self.buyer, self.product)
        second_product = self.create_product(self.author, price="20.00", title="Второй")
        self.deal2 = self.make_deal(self.buyer, second_product)
        self.deal1.dispute("Первый")
        self.deal2.dispute("Второй")

    def test_requires_auth(self):
        self.assertEqual(self.api_get("/api/deals/disputes/").status_code, 401)

    def test_forbidden_for_non_arbitrator(self):
        for user in (self.buyer, self.author, self.moderator, self.staff):
            resp = self.api_get("/api/deals/disputes/", user=user)
            self.assertEqual(resp.status_code, 403, user.email)

    def test_arbitrator_sees_only_disputed_oldest_first(self):
        completed = self.make_deal(self.stranger, self.create_product(self.author, price="10.00"))
        completed.confirm()

        resp = self.api_get("/api/deals/disputes/", user=self.arbitrator)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["pagination"]["total_items"], 2)
        ids = [item["id"] for item in data["items"]]
        self.assertEqual(ids, [self.deal1.id, self.deal2.id])

        resolved = self.api_post(
            f"/api/deals/{self.deal1.id}/resolve/",
            {"decision": "REFUND", "comment": "Возврат"},
            user=self.arbitrator,
        )
        self.assertEqual(resolved.status_code, 200)
        data = self.api_get("/api/deals/disputes/", user=self.arbitrator).json()
        self.assertEqual([item["id"] for item in data["items"]], [self.deal2.id])

    def test_pagination(self):
        data = self.api_get("/api/deals/disputes/", user=self.arbitrator, data={"limit": 1, "offset": 0}).json()
        self.assertEqual(data["pagination"]["total_items"], 2)
        self.assertEqual(len(data["items"]), 1)


class DealResolveTests(DealBaseTestCase):
    def setUp(self):
        super().setUp()
        self.deal = self.make_deal(self.buyer, self.product)
        self.deal.dispute("Не подошло описание")

    def url(self):
        return f"/api/deals/{self.deal.id}/resolve/"

    def test_resolve_requires_auth(self):
        resp = self.api_post(self.url(), {"decision": "REFUND", "comment": "Возврат"})
        self.assertEqual(resp.status_code, 401)

    def test_resolve_forbidden(self):
        for user in (self.buyer, self.author, self.moderator, self.staff):
            resp = self.api_post(self.url(), {"decision": "REFUND", "comment": "Возврат"}, user=user)
            self.assertEqual(resp.status_code, 403, user.email)
        self.deal.refresh_from_db()
        self.assertEqual(self.deal.status, Deal.Status.DISPUTED)

    def test_resolve_not_found(self):
        resp = self.api_post("/api/deals/999999/resolve/", {"decision": "REFUND", "comment": "x"}, user=self.arbitrator)
        self.assertEqual(resp.status_code, 404)

    def test_resolve_validation(self):
        resp = self.api_post(self.url(), {"decision": "UNKNOWN", "comment": "x"}, user=self.arbitrator)
        self.assertEqual(resp.status_code, 422)
        resp = self.api_post(self.url(), {"decision": "REFUND"}, user=self.arbitrator)
        self.assertEqual(resp.status_code, 422)
        for comment in ("", "   "):
            resp = self.api_post(self.url(), {"decision": "REFUND", "comment": comment}, user=self.arbitrator)
            self.assertEqual(resp.status_code, 400)
        self.deal.refresh_from_db()
        self.assertEqual(self.deal.status, Deal.Status.DISPUTED)

    def test_resolve_only_disputed(self):
        pending = self.make_deal(self.stranger, self.create_product(self.author, price="30.00"))
        resp = self.api_post(
            f"/api/deals/{pending.id}/resolve/",
            {"decision": "REFUND", "comment": "Возврат"},
            user=self.arbitrator,
        )
        self.assertEqual(resp.status_code, 400)
        pending.refresh_from_db()
        self.assertEqual(pending.status, Deal.Status.AWAITING_CONFIRMATION)

    def test_resolve_refund(self):
        resp = self.api_post(
            self.url(), {"decision": "REFUND", "comment": "  Товар не соответствует  "}, user=self.arbitrator
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        data = resp.json()
        self.assertEqual(data["status"], "REFUNDED")
        self.assertEqual(data["arbitrator_decision"], "REFUND")
        self.assertEqual(data["arbitrator_comment"], "Товар не соответствует")
        self.assertIsNotNone(data["resolved_at"])

        self.deal.refresh_from_db()
        self.assertEqual(self.deal.resolved_by, self.arbitrator)
        self.assertEqual(self.deal.status, Deal.Status.REFUNDED)
        self.assertEqual(self.get_balance(self.buyer), Decimal("1000.00"))
        self.assertEqual(self.get_balance(self.author), Decimal("0.00"))

        tx = Transaction.objects.get(user=self.buyer, deal=self.deal, type=Transaction.Type.ESCROW_REFUND)
        self.assertEqual(tx.amount, Decimal("100.00"))

        # Доступа к файлу нет, повторное решение невозможно
        download = self.api_get(f"/api/product/id/{self.product.id}/download/", user=self.buyer)
        self.assertEqual(download.status_code, 403)
        again = self.api_post(
            self.url(), {"decision": "SELLER", "comment": "Передумал"}, user=self.arbitrator
        )
        self.assertEqual(again.status_code, 400)
        self.assertEqual(self.get_balance(self.author), Decimal("0.00"))

        # Комментарий арбитра виден покупателю в сделке
        detail = self.api_get(f"/api/deals/{self.deal.id}/", user=self.buyer).json()
        self.assertEqual(detail["arbitrator_comment"], "Товар не соответствует")
        self.assertEqual(Decimal(self.api_get("/api/wallet/", user=self.buyer).json()["frozen"]), Decimal("0.00"))

    def test_resolve_seller(self):
        resp = self.api_post(
            self.url(), {"decision": "SELLER", "comment": "Описание соответствует"}, user=self.arbitrator
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        data = resp.json()
        self.assertEqual(data["status"], "RESOLVED_SELLER")
        self.assertEqual(data["status_display"], "Спор решён в пользу автора")
        self.assertEqual(data["arbitrator_decision"], "SELLER")
        self.assertEqual(data["arbitrator_comment"], "Описание соответствует")
        self.assertIsNotNone(data["resolved_at"])

        self.assertEqual(self.get_balance(self.buyer), Decimal("900.00"))
        self.assertEqual(self.get_balance(self.author), Decimal("100.00"))
        tx = Transaction.objects.get(user=self.author, deal=self.deal, type=Transaction.Type.PAYOUT)
        self.assertEqual(tx.amount, Decimal("100.00"))
        self.assertFalse(
            Transaction.objects.filter(user=self.buyer, deal=self.deal, type=Transaction.Type.ESCROW_REFUND).exists()
        )

        download = self.api_get(f"/api/product/id/{self.product.id}/download/", user=self.buyer)
        self.assertEqual(download.status_code, 200)
        b"".join(download.streaming_content)
