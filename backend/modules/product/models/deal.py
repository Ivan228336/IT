from django.conf import settings
from django.db import models, transaction
from django.utils import timezone

from .product import Product
from .wallet import Transaction, Wallet


class Deal(models.Model):
    """Сделка купли-продажи объекта ИС с удержанием средств (эскроу)"""
    class Status(models.TextChoices):
        AWAITING_CONFIRMATION = "AWAITING_CONFIRMATION", "Ожидает подтверждения покупателем"
        DISPUTED = "DISPUTED", "Спор (в арбитраже)"
        COMPLETED = "COMPLETED", "Завершена"
        REFUNDED = "REFUNDED", "Возврат средств покупателю"
        RESOLVED_SELLER = "RESOLVED_SELLER", "Спор решён в пользу автора"

    class ArbitratorDecision(models.TextChoices):
        REFUND = "REFUND", "Возврат покупателю"
        SELLER = "SELLER", "Выплата автору"

    # Статусы, при которых покупатель получил доступ к объекту
    PAID_STATUSES = (Status.COMPLETED, Status.RESOLVED_SELLER)
    # Статусы, при которых средства ещё удерживаются платформой
    ACTIVE_STATUSES = (Status.AWAITING_CONFIRMATION, Status.DISPUTED)

    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="deals")
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="purchases")
    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sales")
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Сумма сделки")
    status = models.CharField(
        max_length=30, choices=Status.choices, default=Status.AWAITING_CONFIRMATION, verbose_name="Статус"
    )

    buyer_comment = models.TextField(blank=True, default="", verbose_name="Комментарий покупателя (спор)")
    arbitrator_decision = models.CharField(
        max_length=20, choices=ArbitratorDecision.choices, blank=True, default="", verbose_name="Решение арбитра"
    )
    arbitrator_comment = models.TextField(blank=True, default="", verbose_name="Комментарий арбитра покупателю")
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="resolved_deals", verbose_name="Арбитр",
    )
    resolved_at = models.DateTimeField(null=True, blank=True, verbose_name="Дата решения")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "сделка"
        verbose_name_plural = "сделки"
        ordering = ("-created_at",)

    def __str__(self):
        return f"Сделка #{self.pk}: {self.product} ({self.get_status_display()})"

    @property
    def is_paid(self):
        """Оплачена ли сделка (покупатель получил доступ)."""
        return self.status in self.PAID_STATUSES

    @classmethod
    def buy(cls, buyer, product):
        """Создаёт сделку: списывает деньги покупателя и удерживает их до подтверждения."""
        with transaction.atomic():
            product = Product.objects.select_for_update().get(pk=product.pk)

            if product.moderation_status != Product.ModerationStatus.APPROVED:
                raise ValueError("Продукт недоступен для покупки")
            if product.author_id == buyer.id:
                raise ValueError("Нельзя купить собственный продукт")
            if cls.objects.filter(
                buyer=buyer, product=product, status__in=(*cls.ACTIVE_STATUSES, *cls.PAID_STATUSES)
            ).exists():
                raise ValueError("Вы уже купили этот продукт или сделка по нему уже идёт")

            wallet, _ = Wallet.objects.select_for_update().get_or_create(user=buyer)
            if wallet.balance < product.price:
                raise ValueError("Недостаточно средств на счёте")

            wallet.balance -= product.price
            wallet.save(update_fields=["balance"])

            deal = cls.objects.create(
                product=product, buyer=buyer, seller=product.author, amount=product.price
            )
            wallet.add_transaction(
                -product.price, Transaction.Type.ESCROW_HOLD, f"Покупка «{product.title}»", deal
            )
            return deal

    def confirm(self):
        """Покупатель подтверждает получение: средства уходят продавцу."""
        with transaction.atomic():
            deal = Deal.objects.select_for_update().get(pk=self.pk)
            if deal.status != self.Status.AWAITING_CONFIRMATION:
                raise ValueError("Подтвердить можно только сделку, ожидающую подтверждения")

            seller_wallet, _ = Wallet.objects.select_for_update().get_or_create(user=deal.seller)
            seller_wallet.balance += deal.amount
            seller_wallet.save(update_fields=["balance"])
            seller_wallet.add_transaction(
                deal.amount, Transaction.Type.PAYOUT, f"Продажа «{deal.product.title}»", deal
            )

            deal.status = self.Status.COMPLETED
            deal.save(update_fields=["status", "updated_at"])

        self.refresh_from_db()
        return self

    def dispute(self, comment):
        """Покупатель открывает спор: сделка уходит арбитру."""
        comment = (comment or "").strip()
        if not comment:
            raise ValueError("Нужно указать причину спора")

        with transaction.atomic():
            deal = Deal.objects.select_for_update().get(pk=self.pk)
            if deal.status != self.Status.AWAITING_CONFIRMATION:
                raise ValueError("Открыть спор можно только по сделке, ожидающей подтверждения")

            deal.status = self.Status.DISPUTED
            deal.buyer_comment = comment
            deal.save(update_fields=["status", "buyer_comment", "updated_at"])

        self.refresh_from_db()
        return self

    def resolve(self, decision, comment, arbitrator):
        """Арбитр выносит решение по спору: возврат покупателю или выплата автору."""
        comment = (comment or "").strip()
        if decision not in self.ArbitratorDecision.values:
            raise ValueError("Некорректное решение арбитра")
        if not comment:
            raise ValueError("Нужно указать комментарий для покупателя")

        with transaction.atomic():
            deal = Deal.objects.select_for_update().get(pk=self.pk)
            if deal.status != self.Status.DISPUTED:
                raise ValueError("Решение можно вынести только по спору")

            if decision == self.ArbitratorDecision.REFUND:
                wallet, _ = Wallet.objects.select_for_update().get_or_create(user=deal.buyer)
                wallet.balance += deal.amount
                wallet.save(update_fields=["balance"])
                wallet.add_transaction(
                    deal.amount, Transaction.Type.ESCROW_REFUND, "Возврат средств по решению арбитра", deal
                )
                deal.status = self.Status.REFUNDED
            else:
                wallet, _ = Wallet.objects.select_for_update().get_or_create(user=deal.seller)
                wallet.balance += deal.amount
                wallet.save(update_fields=["balance"])
                wallet.add_transaction(
                    deal.amount, Transaction.Type.PAYOUT, "Выплата автору по решению арбитра", deal
                )
                deal.status = self.Status.RESOLVED_SELLER

            deal.arbitrator_decision = decision
            deal.arbitrator_comment = comment
            deal.resolved_by = arbitrator
            deal.resolved_at = timezone.now()
            deal.save(update_fields=[
                "status", "arbitrator_decision", "arbitrator_comment",
                "resolved_by", "resolved_at", "updated_at",
            ])

        self.refresh_from_db()
        return self
