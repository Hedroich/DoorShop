from django.contrib import admin
from .models import Category, Product, ProductImage, ProductType


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1
    fields = ("image", "alt_text", "is_main", "sort_order")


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
    inlines = (ProductImageInline,)


@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = ("product", "image", "is_main", "sort_order", "created_at")
    list_filter = ("is_main",)
    search_fields = ("product__name", "product__sku", "alt_text")
    autocomplete_fields = ("product",)
    list_editable = ("is_main", "sort_order")
