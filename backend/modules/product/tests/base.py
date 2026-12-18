import json
import tempfile
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from modules.auth_service.utils.token import JWTTokens
from modules.core.models import Role, UserRole
from modules.product.models import Category, Deal, Product, Tag, Transaction, Wallet

User = get_user_model()
PASSWORD = "Str0ng!Pass1"


def image_upload(name="cover.png"):
    """Валидная PNG-картинка для тестов загрузки изображений."""
    from io import BytesIO

    from PIL import Image

    buffer = BytesIO()
    Image.new("RGB", (2, 2), "red").save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


class BaseAPITestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(name="Книги", slug="knigi")
        cls.category2 = Category.objects.create(name="Курсы", slug="kursy")
        cls.tag = Tag.objects.create(name="python")
        cls.tag2 = Tag.objects.create(name="django")

    def setUp(self):
        self._media_dir = tempfile.TemporaryDirectory()
        self._media_override = override_settings(MEDIA_ROOT=self._media_dir.name)
        self._media_override.enable()
        self.addCleanup(self._media_dir.cleanup)
        self.addCleanup(self._media_override.disable)

    # --- Пользователи и авторизация ---
    def create_user(self, email, username=None, role=None, is_active=True, **extra):
        username = username or email.split("@")[0]
        user = User.objects.create_user(
            email=email, password=PASSWORD, username=username, is_active=is_active, **extra
        )
        if role:
            self.add_role(user, role)
        return user

    def add_role(self, user, role_name):
        role, _ = Role.objects.get_or_create(name=role_name)
        UserRole.objects.get_or_create(user=user, role=role)
        return role

    def auth_header(self, user):
        status, data = JWTTokens().create_tokens(user.id)
        self.assertEqual(status, 200)
        return {"HTTP_AUTHORIZATION": f"Bearer {data['access']}"}

    def headers(self, user=None, token=None):
        if token is not None:
            return {"HTTP_AUTHORIZATION": f"Bearer {token}"}
        return self.auth_header(user) if user else {}

    # --- HTTP хелперы ---
    def api_get(self, path, user=None, data=None, token=None):
        return self.client.get(path, data or {}, **self.headers(user, token))

    def api_post(self, path, payload=None, user=None, token=None):
        return self.client.post(
            path,
            data=json.dumps(payload or {}),
            content_type="application/json",
            **self.headers(user, token),
        )

    def api_patch(self, path, payload=None, user=None, token=None):
        return self.client.patch(
            path,
            data=json.dumps(payload or {}),
            content_type="application/json",
            **self.headers(user, token),
        )

    def api_delete(self, path, user=None, token=None):
        return self.client.delete(path, **self.headers(user, token))

    def api_post_multipart(self, path, fields, user=None, token=None):
        return self.client.post(path, data=fields, **self.headers(user, token))

    def api_patch_multipart(self, path, fields, user=None, token=None):
        from django.test.client import BOUNDARY, MULTIPART_CONTENT, encode_multipart

        body = encode_multipart(BOUNDARY, fields)
        return self.client.patch(
            path, data=body, content_type=MULTIPART_CONTENT, **self.headers(user, token)
        )

    # --- Объекты ---
    def create_product(
        self,
        author,
        status=Product.ModerationStatus.APPROVED,
        price="100.00",
        with_file=True,
        **kwargs,
    ):
        product = Product.objects.create(
            author=author,
            category=kwargs.pop("category", self.category),
            title=kwargs.pop("title", "Тестовый продукт"),
            description=kwargs.pop("description", "Описание продукта"),
            price=Decimal(price),
            moderation_status=status,
            **kwargs,
        )
        if with_file:
            product.file.save("demo.txt", ContentFile(b"secret product content"), save=True)
        return product

    def set_balance(self, user, amount):
        wallet, _ = Wallet.objects.get_or_create(user=user)
        wallet.balance = Decimal(amount)
        wallet.save(update_fields=["balance"])
        return wallet

    def get_balance(self, user):
        wallet = Wallet.objects.filter(user=user).first()
        return wallet.balance if wallet else Decimal("0.00")

    def make_deal(self, buyer, product, funds="1000.00"):
        """Создаёт сделку через модель, предварительно пополнив баланс покупателя."""
        self.set_balance(buyer, funds)
        return Deal.buy(buyer, product)
