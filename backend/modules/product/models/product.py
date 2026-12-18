from django.db import models
from django.conf import settings


class Category(models.Model):
    """Категории продуктов (Книги, Курсы, Код, Чертежи и т.д.)"""
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(unique=True)
    parent = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='subcategories')

    class Meta:
        verbose_name = 'категория ИС'
        verbose_name_plural = 'категории ИС'

    def __str__(self):
        return self.name


class Tag(models.Model):
    """Теги для поиска и фильтрации"""
    name = models.CharField(max_length=50, unique=True)

    class Meta:
        verbose_name = 'тэг ИС'
        verbose_name_plural = 'тэги ИС'

    def __str__(self):
        return self.name


class Product(models.Model):
    """Цифровой продукт (ИС)"""
    class ModerationStatus(models.TextChoices):
        DRAFT = 'DRAFT', 'Черновик'
        PENDING = 'PENDING', 'На модерации'
        APPROVED = 'APPROVED', 'Одобрено'
        REJECTED = 'REJECTED', 'Отклонено'

    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="products")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    tags = models.ManyToManyField(Tag, blank=True, related_name="products")

    title = models.CharField(max_length=255, verbose_name="Название")
    description = models.TextField(verbose_name="Описание")
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Цена")

    file = models.FileField(upload_to="products/files/%Y/%m/%d/", blank=True, null=True)
    image = models.ImageField(upload_to="products/images/%Y/%m/%d/", blank=True, null=True, verbose_name="Изображение")

    moderation_status = models.CharField(
        max_length=20,
        choices=ModerationStatus.choices,
        default=ModerationStatus.PENDING,
        verbose_name="Статус модерации",
    )
    moderation_comment = models.TextField(blank=True, default="", verbose_name="Комментарий модератора")
    moderated_at = models.DateTimeField(null=True, blank=True, verbose_name="Дата модерации")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @staticmethod
    def resolve_file(obj):
        return obj.file.url if obj.file else None

    def send_to_moderation(self):
        """Отправляет продукт на повторную модерацию после изменений."""
        self.moderation_status = self.ModerationStatus.PENDING
        self.moderation_comment = ""
        self.moderated_at = None

    class Meta:
        verbose_name = 'интеллектуальная собственность'
        verbose_name_plural = 'объекты интеллектуальной собственности'

    def __str__(self):
        return self.title
