from decimal import Decimal

from django.urls import reverse

from modules.product.models import Deal, Product, Transaction, Wallet
from modules.product.tests.base import BaseAPITestCase


class AdminBaseTestCase(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.author = self.create_user("author@example.com")
        self.buyer = self.create_user("buyer@example.com")
        self.superuser = self.create_user("root@example.com", is_superuser=True, is_staff=True)
        self.moderator = self.create_user("mod@example.com", role="Moderator", is_staff=True)
        self.arbitrator = self.create_user("arb@example.com", role="Arbitrator", is_staff=True)
        self.admin = self.create_user("admin@example.com", role="Admin", is_staff=True)
        self.staff_no_role = self.create_user("staff@example.com", is_staff=True)
        self.role_no_staff = self.create_user("mod2@example.com", role="Moderator", is_staff=False)


class ProductAdminTests(AdminBaseTestCase):
    def setUp(self):
        super().setUp()
        self.product = self.create_product(self.author, status=Product.ModerationStatus.PENDING)

    def change_url(self, product=None):
        return f"/admin/product/product/{(product or self.product).id}/change/"

    def form_data(self, **overrides):
        data = {
            "title": self.product.title,
            "author": self.author.id,
            "category": self.category.id,
            "tags": [self.tag.id],
            "description": self.product.description,
            "price": "100.00",
            "moderation_status": "APPROVED",
            "moderation_comment": "",
        }
        data.update(overrides)
        return data

    def test_access_moderator(self):
        self.client.force_login(self.moderator)
        self.assertEqual(self.client.get("/admin/product/product/").status_code, 200)
        self.assertEqual(self.client.get(self.change_url()).status_code, 200)

    def test_access_superuser_and_admin(self):
        for user in (self.superuser, self.admin):
            self.client.force_login(user)
            self.assertEqual(self.client.get("/admin/product/product/").status_code, 200, user.email)

    def test_access_denied_without_role(self):
        self.client.force_login(self.staff_no_role)
        self.assertEqual(self.client.get("/admin/product/product/").status_code, 403)
        self.assertEqual(self.client.get(self.change_url()).status_code, 403)

    def test_access_denied_without_staff(self):
        self.client.force_login(self.role_no_staff)
        resp = self.client.get("/admin/product/product/")
        self.assertEqual(resp.status_code, 302)

    def test_approve_via_form(self):
        self.client.force_login(self.moderator)
        resp = self.client.post(self.change_url(), self.form_data(moderation_status="APPROVED", moderation_comment="Ок"))
        self.assertEqual(resp.status_code, 302)
        self.product.refresh_from_db()
        self.assertEqual(self.product.moderation_status, Product.ModerationStatus.APPROVED)
        self.assertEqual(self.product.moderation_comment, "Ок")
        self.assertIsNotNone(self.product.moderated_at)

    def test_reject_requires_comment(self):
        self.client.force_login(self.moderator)
        resp = self.client.post(self.change_url(), self.form_data(moderation_status="REJECTED", moderation_comment=""))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Укажите причину отклонения для автора")
        self.product.refresh_from_db()
        self.assertEqual(self.product.moderation_status, Product.ModerationStatus.PENDING)

    def test_reject_with_comment(self):
        self.client.force_login(self.moderator)
        resp = self.client.post(
            self.change_url(), self.form_data(moderation_status="REJECTED", moderation_comment="Нарушение")
        )
        self.assertEqual(resp.status_code, 302)
        self.product.refresh_from_db()
        self.assertEqual(self.product.moderation_status, Product.ModerationStatus.REJECTED)
        self.assertEqual(self.product.moderation_comment, "Нарушение")
        self.assertIsNotNone(self.product.moderated_at)

    def test_bulk_approve_action(self):
        second = self.create_product(self.author, status=Product.ModerationStatus.PENDING, title="Второй")
        self.client.force_login(self.moderator)
        resp = self.client.post(
            "/admin/product/product/",
            {"action": "approve_products", "_selected_action": [self.product.id, second.id]},
        )
        self.assertEqual(resp.status_code, 302)
        for product in (self.product, second):
            product.refresh_from_db()
            self.assertEqual(product.moderation_status, Product.ModerationStatus.APPROVED)
            self.assertIsNotNone(product.moderated_at)

    def test_bulk_reject_action(self):
        self.client.force_login(self.moderator)
        resp = self.client.post(
            "/admin/product/product/",
            {"action": "reject_products", "_selected_action": [self.product.id]},
        )
        self.assertEqual(resp.status_code, 302)
        self.product.refresh_from_db()
        self.assertEqual(self.product.moderation_status, Product.ModerationStatus.REJECTED)
        self.assertEqual(self.product.moderation_comment, "Отклонено модератором")
        self.assertIsNotNone(self.product.moderated_at)


class DealAdminTests(AdminBaseTestCase):
    def setUp(self):
        super().setUp()
        self.product = self.create_product(self.author, price="100.00")
        self.deal = self.make_deal(self.buyer, self.product)
        self.deal.dispute("Товар не соответствует описанию")

    def change_url(self, deal=None):
        return f"/admin/product/deal/{(deal or self.deal).id}/change/"

    def test_access_arbitrator_and_admin(self):
        for user in (self.arbitrator, self.admin, self.superuser):
            self.client.force_login(user)
            resp = self.client.get(self.change_url())
            self.assertEqual(resp.status_code, 200, user.email)
            self.assertContains(resp, "Товар не соответствует описанию")

    def test_access_denied_for_moderator(self):
        self.client.force_login(self.moderator)
        self.assertEqual(self.client.get("/admin/product/deal/").status_code, 403)
        self.assertEqual(self.client.get(self.change_url()).status_code, 403)

    def test_access_denied_for_staff_without_role(self):
        self.client.force_login(self.staff_no_role)
        self.assertEqual(self.client.get(self.change_url()).status_code, 403)

    def test_no_add_and_delete(self):
        self.client.force_login(self.arbitrator)
        self.assertEqual(self.client.get("/admin/product/deal/add/").status_code, 403)
        delete_url = f"/admin/product/deal/{self.deal.id}/delete/"
        self.assertEqual(self.client.get(delete_url).status_code, 403)

    def test_resolve_refund_via_admin(self):
        self.client.force_login(self.arbitrator)
        resp = self.client.post(
            self.change_url(),
            {"arbitrator_decision": "REFUND", "arbitrator_comment": "Возврат покупателю"},
        )
        self.assertEqual(resp.status_code, 302)
        self.deal.refresh_from_db()
        self.assertEqual(self.deal.status, Deal.Status.REFUNDED)
        self.assertEqual(self.deal.arbitrator_decision, "REFUND")
        self.assertEqual(self.deal.arbitrator_comment, "Возврат покупателю")
        self.assertEqual(self.deal.resolved_by, self.arbitrator)
        self.assertIsNotNone(self.deal.resolved_at)
        self.assertEqual(self.get_balance(self.buyer), Decimal("1000.00"))
        self.assertEqual(self.get_balance(self.author), Decimal("0.00"))

    def test_resolve_seller_via_admin(self):
        self.client.force_login(self.arbitrator)
        resp = self.client.post(
            self.change_url(),
            {"arbitrator_decision": "SELLER", "arbitrator_comment": "Автор прав"},
        )
        self.assertEqual(resp.status_code, 302)
        self.deal.refresh_from_db()
        self.assertEqual(self.deal.status, Deal.Status.RESOLVED_SELLER)
        self.assertEqual(self.get_balance(self.author), Decimal("100.00"))

    def test_resolve_requires_comment(self):
        self.client.force_login(self.arbitrator)
        resp = self.client.post(self.change_url(), {"arbitrator_decision": "REFUND", "arbitrator_comment": ""})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Укажите комментарий для покупателя")
        self.deal.refresh_from_db()
        self.assertEqual(self.deal.status, Deal.Status.DISPUTED)

    def test_decision_readonly_after_resolution(self):
        self.client.force_login(self.arbitrator)
        self.client.post(self.change_url(), {"arbitrator_decision": "REFUND", "arbitrator_comment": "Возврат"})
        resp = self.client.post(self.change_url(), {"arbitrator_decision": "SELLER", "arbitrator_comment": "Другое"})
        self.assertEqual(resp.status_code, 302)
        self.deal.refresh_from_db()
        self.assertEqual(self.deal.status, Deal.Status.REFUNDED)
        self.assertEqual(self.deal.arbitrator_decision, "REFUND")


class WalletAdminTests(AdminBaseTestCase):
    def setUp(self):
        super().setUp()
        self.wallet = self.set_balance(self.buyer, "300.00")

    def test_wallet_access(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/admin/product/wallet/").status_code, 200)
        self.client.force_login(self.moderator)
        self.assertEqual(self.client.get("/admin/product/wallet/").status_code, 403)
        self.client.force_login(self.staff_no_role)
        self.assertEqual(self.client.get("/admin/product/wallet/").status_code, 403)

    def test_wallet_readonly(self):
        self.client.force_login(self.admin)
        resp = self.client.get("/admin/product/wallet/add/")
        self.assertEqual(resp.status_code, 403)
        resp = self.client.get(f"/admin/product/wallet/{self.wallet.id}/delete/")
        self.assertEqual(resp.status_code, 403)

    def test_transaction_access(self):
        tx = self.wallet.add_transaction("300.00", Transaction.Type.DEPOSIT, "Пополнение счёта")
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/admin/product/transaction/").status_code, 200)
        self.assertEqual(self.client.get(f"/admin/product/transaction/{tx.id}/change/").status_code, 200)
        self.client.force_login(self.arbitrator)
        self.assertEqual(self.client.get("/admin/product/transaction/").status_code, 403)
