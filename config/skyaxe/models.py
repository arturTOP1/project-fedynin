from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils.translation import gettext_lazy as _
from django.core.validators import MinValueValidator, MaxValueValidator


class User(AbstractUser):
    class Role(models.TextChoices):
        BUYER = 'buyer', _('Покупатель')
        DESIGNER = 'designer', _('Дизайнер')
        ADMIN = 'admin', _('Администратор')

    role = models.CharField(_('роль'), max_length=15, choices=Role.choices, default=Role.BUYER)
    bio = models.TextField(_('о себе'), blank=True)
    avatar = models.ImageField(_('аватар'), upload_to='avatars/', null=True, blank=True)
    portfolio_url = models.URLField(_('портфолио'), blank=True)
    balance = models.DecimalField(_('баланс'), max_digits=10, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])

    def __str__(self):
        return f"{self.username} ({self.role})"


class Category(models.Model):
    name = models.CharField(_('название'), max_length=100, unique=True)
    slug = models.SlugField(_('слаг'), unique=True)
    parent = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='children')

    class Meta:
        verbose_name_plural = 'категории'
        ordering = ['name']

    def __str__(self):
        return self.name


class Tag(models.Model):
    name = models.CharField(_('название'), max_length=50, unique=True)

    def __str__(self):
        return self.name


class Work(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', _('Черновик')
        PUBLISHED = 'published', _('Опубликовано')
        ARCHIVED = 'archived', _('В архиве')

    title = models.CharField(_('заголовок'), max_length=200)
    description = models.TextField(_('описание'))
    price = models.DecimalField(_('цена'), max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    designer = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='works',
        limit_choices_to={'role': User.Role.DESIGNER}
    )
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, related_name='works')
    tags = models.ManyToManyField(Tag, blank=True)
    preview_image = models.ImageField(_('превью'), upload_to='works/previews/')
    status = models.CharField(_('статус'), max_length=15, choices=Status.choices, default=Status.DRAFT)
    is_featured = models.BooleanField(_('рекомендовано'), default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'created_at']),
            models.Index(fields=['designer', 'status']),
        ]

    def __str__(self):
        return self.title


class WorkFile(models.Model):
    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name='files')
    file = models.FileField(_('файл'), upload_to='works/files/')
    file_type = models.CharField(_('тип файла'), max_length=20, blank=True, help_text='Например: PSD, AI, FIG, PDF')
    size_bytes = models.PositiveIntegerField(_('размер в байтах'), null=True, blank=True)

    def __str__(self):
        return f"{self.work.title} → {self.file.name}"


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', _('Ожидает оплаты')
        PAID = 'paid', _('Оплачен')
        COMPLETED = 'completed', _('Завершён')
        CANCELLED = 'cancelled', _('Отменён')
        REFUNDED = 'refunded', _('Возврат')

    buyer = models.ForeignKey(User, on_delete=models.PROTECT, related_name='orders')
    total_amount = models.DecimalField(_('итоговая сумма'), max_digits=10, decimal_places=2)
    status = models.CharField(_('статус'), max_length=15, choices=Status.choices, default=Status.PENDING)
    payment_intent_id = models.CharField(_('ID платежа Stripe/PayPal'), max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    def __str__(self):
        return f"Заказ #{self.pk} | {self.buyer.username}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    work = models.ForeignKey(Work, on_delete=models.PROTECT)
    price_at_purchase = models.DecimalField(_('цена на момент покупки'), max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.work.title} в заказе #{self.order.pk}"


class Review(models.Model):
    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name='reviews')
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='given_reviews')
    rating = models.PositiveIntegerField(_('оценка'), validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField(_('комментарий'), blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['work', 'author'], name='unique_work_author_review')
        ]
        ordering = ['-created_at']

    def __str__(self):
        return f"Отзыв от {self.author.username} на {self.work.title}"


class Download(models.Model):
    order_item = models.ForeignKey(OrderItem, on_delete=models.CASCADE, related_name='downloads')
    downloaded_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(_('IP-адрес'), blank=True, null=True)
    user_agent = models.TextField(_('User-Agent'), blank=True)

    class Meta:
        ordering = ['-downloaded_at']

    def __str__(self):
        return f"Скачивание {self.order_item.work.title} ({self.downloaded_at})"