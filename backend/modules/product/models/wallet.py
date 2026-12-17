from decimal import Decimal

from django.conf import settings
from django.db import models


class Wallet(models.Model):
    """Счёт пользователя в валюте платформы"""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wallet")
    balance = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"), verbose_name="Баланс")

    class Meta:
        verbose_name = "счёт пользователя"
        verbose_name_plural = "счета пользователей"

    def __str__(self):
        return f"{self.user.email}: {self.balance}"

    @classmethod
    def get_for_user(cls, user):
        wallet, _ = cls.objects.get_or_create(user=user)
        return wallet

    def add_transaction(self, amount, tx_type, comment="", deal=None):
        return Transaction.objects.create(user=self.user, amount=amount, type=tx_type, comment=comment, deal=deal)


class Transaction(models.Model):
    """Запись о движении средств на счёте"""
    class Type(models.TextChoices):
        DEPOSIT = "DEPOSIT", "Пополнение счёта"
        ESCROW_HOLD = "ESCROW_HOLD", "Заморозка средств по сделке"
        ESCROW_REFUND = "ESCROW_REFUND", "Возврат средств по сделке"
        PAYOUT = "PAYOUT", "Выплата по сделке"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="transactions")
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Сумма")
    type = models.CharField(max_length=20, choices=Type.choices, verbose_name="Тип операции")
    comment = models.CharField(max_length=255, blank=True, default="", verbose_name="Комментарий")
    deal = models.ForeignKey("Deal", on_delete=models.SET_NULL, null=True, blank=True, related_name="transactions")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "транзакция"
        verbose_name_plural = "транзакции"
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.user.email}: {self.get_type_display()} {self.amount}"
