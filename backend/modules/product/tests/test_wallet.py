from decimal import Decimal

from modules.product.models import Deal, Transaction, Wallet
from modules.product.tests.base import BaseAPITestCase


class WalletTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.user = self.create_user("user@example.com")
        self.other = self.create_user("other@example.com")

    def test_endpoints_require_auth(self):
        self.assertEqual(self.api_get("/api/wallet/").status_code, 401)
        self.assertEqual(self.api_post("/api/wallet/deposit/", {"amount": "10.00"}).status_code, 401)
        self.assertEqual(self.api_get("/api/wallet/transactions/").status_code, 401)

    def test_wallet_empty(self):
        resp = self.api_get("/api/wallet/", user=self.user)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(Decimal(data["balance"]), Decimal("0.00"))
        self.assertEqual(Decimal(data["frozen"]), Decimal("0.00"))
        self.assertTrue(Wallet.objects.filter(user=self.user).exists())

    def test_deposit(self):
        resp = self.api_post("/api/wallet/deposit/", {"amount": "500.50"}, user=self.user)
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(Decimal(resp.json()["balance"]), Decimal("500.50"))
        self.assertEqual(Decimal(resp.json()["frozen"]), Decimal("0.00"))

        self.assertEqual(self.get_balance(self.user), Decimal("500.50"))
        tx = Transaction.objects.get(user=self.user)
        self.assertEqual(tx.type, Transaction.Type.DEPOSIT)
        self.assertEqual(tx.amount, Decimal("500.50"))
        self.assertEqual(tx.comment, "Пополнение счёта")
        self.assertIsNone(tx.deal)

    def test_deposit_accumulates(self):
        self.api_post("/api/wallet/deposit/", {"amount": "100.00"}, user=self.user)
        resp = self.api_post("/api/wallet/deposit/", {"amount": "50.25"}, user=self.user)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Decimal(resp.json()["balance"]), Decimal("150.25"))
        self.assertEqual(Transaction.objects.filter(user=self.user).count(), 2)

    def test_deposit_validation(self):
        for payload in (
            {"amount": "0"},
            {"amount": "-10.00"},
            {"amount": "10.555"},
            {"amount": "abc"},
            {},
        ):
            resp = self.api_post("/api/wallet/deposit/", payload, user=self.user)
            self.assertEqual(resp.status_code, 422, payload)
        self.assertFalse(Transaction.objects.exists())

    def test_transactions_list(self):
        self.api_post("/api/wallet/deposit/", {"amount": "100.00"}, user=self.user)
        self.api_post("/api/wallet/deposit/", {"amount": "200.00"}, user=self.user)
        self.api_post("/api/wallet/deposit/", {"amount": "999.00"}, user=self.other)

        resp = self.api_get("/api/wallet/transactions/", user=self.user)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["pagination"]["total_items"], 2)
        amounts = [Decimal(item["amount"]) for item in data["items"]]
        self.assertEqual(amounts, [Decimal("200.00"), Decimal("100.00")])
        first = data["items"][0]
        self.assertEqual(first["type"], "DEPOSIT")
        self.assertEqual(first["type_display"], "Пополнение счёта")
        self.assertEqual(first["comment"], "Пополнение счёта")
        self.assertIsNone(first["deal_id"])
        self.assertIn("created_at", first)

    def test_transactions_pagination(self):
        for _ in range(3):
            self.api_post("/api/wallet/deposit/", {"amount": "10.00"}, user=self.user)
        resp = self.api_get("/api/wallet/transactions/", user=self.user, data={"limit": 2, "offset": 0})
        data = resp.json()
        self.assertEqual(data["pagination"]["total_items"], 3)
        self.assertEqual(len(data["items"]), 2)
        resp = self.api_get("/api/wallet/transactions/", user=self.user, data={"limit": 2, "offset": 2})
        self.assertEqual(len(resp.json()["items"]), 1)

    def test_transactions_empty(self):
        resp = self.api_get("/api/wallet/transactions/", user=self.user)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["items"], [])
        self.assertEqual(resp.json()["pagination"]["total_items"], 0)

    def test_frozen_includes_active_deals(self):
        seller = self.create_user("seller@example.com")
        product = self.create_product(seller, price="100.00")
        product2 = self.create_product(seller, price="50.00")
        self.set_balance(self.user, "500.00")
        deal = Deal.buy(self.user, product)

        resp = self.api_get("/api/wallet/", user=self.user)
        self.assertEqual(Decimal(resp.json()["balance"]), Decimal("400.00"))
        self.assertEqual(Decimal(resp.json()["frozen"]), Decimal("100.00"))

        deal.dispute("Спор")
        resp = self.api_get("/api/wallet/", user=self.user)
        self.assertEqual(Decimal(resp.json()["frozen"]), Decimal("100.00"))

        deal.resolve(Deal.ArbitratorDecision.REFUND, "Возврат", seller)
        resp = self.api_get("/api/wallet/", user=self.user)
        self.assertEqual(Decimal(resp.json()["balance"]), Decimal("500.00"))
        self.assertEqual(Decimal(resp.json()["frozen"]), Decimal("0.00"))

        deal2 = Deal.buy(self.user, product2)
        deal2.confirm()
        resp = self.api_get("/api/wallet/", user=self.user)
        self.assertEqual(Decimal(resp.json()["balance"]), Decimal("450.00"))
        self.assertEqual(Decimal(resp.json()["frozen"]), Decimal("0.00"))
