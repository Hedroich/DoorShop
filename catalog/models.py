from django.db import models


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Category(TimeStampedModel):
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True)
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        related_name="children",
        on_delete=models.SET_NULL,
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Категория"
        verbose_name_plural = "Категории"

    def __str__(self) -> str:
        return self.name


class ProductType(TimeStampedModel):
    name = models.CharField(max_length=120, unique=True)
    code = models.SlugField(max_length=50, unique=True)
    is_active = models.BooleanField(default=True, db_index=True)
    sort_order = models.PositiveIntegerField(default=0)
    requires_dimensions = models.BooleanField(default=False)
    supports_kit = models.BooleanField(default=False)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name = "Тип продукта"
        verbose_name_plural = "Типы товаров"
        indexes = [
            models.Index(fields=["is_active", "sort_order"]),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"


class Product(TimeStampedModel):
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products",
    )
    product_type = models.ForeignKey(
        ProductType,
        on_delete=models.PROTECT,
        related_name="products",
    )
    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True)
    sku = models.CharField(max_length=100, unique=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Товар"
        verbose_name_plural = "Товары"
        indexes = [
            models.Index(fields=["is_active", "product_type"]),
            models.Index(fields=["is_active", "category"]),
        ]

    def __str__(self) -> str:
        return f"{self.name} [{self.sku}]"


class ProductImage(TimeStampedModel):
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="images",
    )
    image = models.ImageField(upload_to="products/%Y/%m/")
    alt_text = models.CharField(max_length=255, blank=True)
    is_main = models.BooleanField(default=False)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "Изображение продукта"
        verbose_name_plural = "Изображения продуктов"

    def __str__(self) -> str:
        return f"Фото для {self.product.sku}"


class Attribute(TimeStampedModel):
    class InputType(models.TextChoices):
        TEXT = "text", "Текст"
        NUMBER = "number", "Число"
        BOOLEAN = "bool", "Да/Нет"

    name = models.CharField(max_length=120, verbose_name="Характеристика")
    slug = models.SlugField(max_length=120, unique=True)
    unit = models.CharField(max_length=24, blank=True, verbose_name="Ед. изм.")
    input_type = models.CharField(
        max_length=16,
        choices=InputType.choices,
        default=InputType.TEXT,
        verbose_name="Тип значения",
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Характеристика"
        verbose_name_plural = "Характеристики"

    def __str__(self) -> str:
        return f"{self.name} ({self.unit})" if self.unit else self.name


class ProductTypeAttribute(TimeStampedModel):
    product_type = models.ForeignKey(
        ProductType,
        on_delete=models.CASCADE,
        related_name="type_attributes",
        verbose_name="Тип товара",
    )
    attribute = models.ForeignKey(
        Attribute,
        on_delete=models.CASCADE,
        related_name="type_links",
        verbose_name="Характеристика",
    )
    is_required = models.BooleanField(default=False, verbose_name="Обязательная")
    sort_order = models.PositiveIntegerField(default=0, verbose_name="Порядок")

    class Meta:
        ordering = ["sort_order", "attribute__name"]
        verbose_name = "Характеристика типа товара"
        verbose_name_plural = "Характеристики типов товаров"
        constraints = [
            models.UniqueConstraint(
                fields=["product_type", "attribute"],
                name="unique_product_type_attribute",
            )
        ]

    def __str__(self) -> str:
        return f"{self.product_type.name}: {self.attribute.name}"


class ProductAttributeValue(TimeStampedModel):
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="attribute_values",
        verbose_name="Товар",
    )
    attribute = models.ForeignKey(
        Attribute,
        on_delete=models.CASCADE,
        related_name="product_values",
        verbose_name="Характеристика",
    )
    value_text = models.CharField(max_length=255, blank=True, verbose_name="Текст")
    value_number = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        null=True,
        blank=True,
        verbose_name="Число",
    )
    value_bool = models.BooleanField(
        null=True,
        blank=True,
        verbose_name="Да/Нет",
    )

    class Meta:
        ordering = ["attribute__name", "id"]
        verbose_name = "Значение характеристики"
        verbose_name_plural = "Значения характеристик"
        constraints = [
            models.UniqueConstraint(
                fields=["product", "attribute"],
                name="unique_product_attribute_value",
            )
        ]

    def __str__(self) -> str:
        val = self.display_value
        return f"{self.product.sku} — {self.attribute.name}: {val}"

    @property
    def display_value(self) -> str:
        if (
            self.attribute.input_type == Attribute.InputType.NUMBER
            and self.value_number is not None
        ):
            raw = f"{self.value_number:f}".rstrip("0").rstrip(".")
        elif (
            self.attribute.input_type == Attribute.InputType.BOOLEAN
            and self.value_bool is not None
        ):
            raw = "Да" if self.value_bool else "Нет"
        else:
            raw = self.value_text
        if self.attribute.unit and raw:
            return f"{raw} {self.attribute.unit}"
        return raw
