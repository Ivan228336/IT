from django.contrib.auth.models import BaseUserManager
from django.db import models

from modules.auth_service.models import UserAuthServiceModel


class CustomUserAuthManager(BaseUserManager["User"]):
    def create_user(self, email, password, **extra_fields):
        """Create and save a User with the given email, and password."""
        if not email:
            raise ValueError("The given email must be set")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save()
        return user

    def create_superuser(self, email, password, **extra_fields):
        """Create and save a Superuser with the given email, and password."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True")
        return self.create_user(email, password, **extra_fields)


class User(UserAuthServiceModel):
    photo = models.ImageField(blank=True, null=True, upload_to="users/photos/%Y/%m/%d/", verbose_name="Фото профиля")

    average_rating = models.FloatField(default=0, verbose_name="Рейтинг", max_length=5, blank=True, null=True)

    objects = CustomUserAuthManager()

    custom_object_auth_manager = CustomUserAuthManager()

    def __str__(self):
        return f"{self.email}"

    def has_role(self, role_name: str) -> bool:
        return self.roles.filter(role__name=role_name).exists()

    @property
    def roles_list(self) -> list[str]:
        return list(self.roles.values_list("role__name", flat=True))

    @property
    def is_moderator(self) -> bool:
        """Модератор ИС: суперпользователь или роль Moderator/Admin."""
        return self.is_superuser or self.has_role(Role.MODERATOR) or self.has_role(Role.ADMIN)

    @property
    def is_arbitrator(self) -> bool:
        """Арбитр споров: суперпользователь или роль Arbitrator/Admin."""
        return self.is_superuser or self.has_role(Role.ARBITRATOR) or self.has_role(Role.ADMIN)


class Role(models.Model):
    """Роли в системе"""
    BUYER = "Buyer"
    AUTHOR = "Author"
    MODERATOR = "Moderator"
    ADMIN = "Admin"
    ARBITRATOR = "Arbitrator"

    russian_names = {
        BUYER: "Покупатель",
        AUTHOR: "Автор",
        MODERATOR: "Модератор",
        ADMIN: "Администратор",
        ARBITRATOR: "Арбитр",
    }

    name = models.CharField(max_length=50, unique=True, verbose_name="Название роли")
    description = models.TextField(blank=True, verbose_name="Описание")

    class Meta:
        verbose_name = 'роль'
        verbose_name_plural = 'роли'

    def __str__(self):
        return self.name


class UserRole(models.Model):
    """Связь пользователя и роли (Многие-ко-многим)"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="roles")
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="users")

    class Meta:
        verbose_name = "связь пользователя и роли"
        verbose_name_plural = "связи пользователей с ролями"
        unique_together = ('user', 'role')
