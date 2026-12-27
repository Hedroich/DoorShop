from django.contrib import admin
from .models import (
    Attribute,
    Category,
    Product,
    ProductAttributeValue,
    ProductImage,
    ProductType,
    ProductTypeAttribute,
)


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1
    fields = ("image", "alt_text", "is_main", "sort_order")


class ProductAttributeValueInline(admin.TabularInline):
    model = ProductAttributeValue
    extra = 1
    fields = ("attribute", "value_text", "value_number", "value_bool")
    autocomplete_fields = ("attribute",)


class ProductTypeAttributeInline(admin.TabularInline):
    model = ProductTypeAttribute
    extra = 1
    fields = ("attribute", "is_required", "sort_order")
    autocomplete_fields = ("attribute",)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "parent", "updated_at")
    list_filter = ("parent",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("name",)


@admin.register(ProductType)
class ProductTypeAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "code",
        "is_active",
        "sort_order",
        "requires_dimensions",
        "supports_kit",
    )
    list_filter = ("is_active", "requires_dimensions", "supports_kit")
    search_fields = ("name", "code")
    prepopulated_fields = {"code": ("name",)}
    list_editable = (
        "is_active",
        "sort_order",
    )
    ordering = ("sort_order", "name")
    inlines = (ProductTypeAttributeInline,)


@admin.register(Attribute)
class AttributeAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "unit", "input_type", "updated_at")
    list_filter = ("input_type",)
    search_fields = ("name", "slug", "unit")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("name",)


@admin.register(ProductTypeAttribute)
class ProductTypeAttributeAdmin(admin.ModelAdmin):
    list_display = ("product_type", "attribute", "is_required", "sort_order")
    list_filter = ("product_type", "is_required", "attribute__input_type")
    search_fields = ("product_type__name", "attribute__name")
    autocomplete_fields = ("product_type", "attribute")
    list_editable = ("is_required", "sort_order")
    ordering = ("product_type", "sort_order", "attribute__name")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "sku",
        "category",
        "product_type",
        "price",
        "stock",
        "is_active",
    )
    list_filter = (
        "is_active",
        "product_type",
        "category",
    )
    search_fields = ("name", "sku", "slug")
    prepopulated_fields = {"slug": ("name",)}
    autocomplete_fields = (
        "category",
        "product_type",
    )
    list_editable = ("price", "stock", "is_active")
    inlines = (ProductImageInline, ProductAttributeValueInline)


@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = ("product", "image", "is_main", "sort_order", "created_at")
    list_filter = ("is_main",)
    search_fields = ("product__name", "product__sku", "alt_text")
    autocomplete_fields = ("product",)
    list_editable = ("is_main", "sort_order")


@admin.register(ProductAttributeValue)
class ProductAttributeValueAdmin(admin.ModelAdmin):
    list_display = (
        "product",
        "attribute",
        "value_text",
        "value_number",
        "value_bool",
    )
    list_filter = ("attribute__input_type", "attribute", "product__product_type")
    search_fields = ("product__name", "product__sku", "attribute__name", "value_text")
    autocomplete_fields = ("product", "attribute")
