from django.db.models import Prefetch, Q
from django.shortcuts import get_object_or_404, render

from .models import Category, Product, ProductImage, ProductType


def _get_category_descendant_ids(category: Category) -> list[int]:
    """Собирает ID категории и всех её вложенных подкатегорий."""
    ids = [category.id]
    children = list(
        Category.objects.filter(parent_id__in=ids).values_list("id", flat=True)
    )
    while children:
        ids.extend(children)
        children = list(
            Category.objects.filter(parent_id__in=children).values_list("id", flat=True)
        )
    return ids


def product_list(request):
    categories = Category.objects.select_related("parent").order_by("name")
    product_types = ProductType.objects.filter(is_active=True).order_by(
        "sort_order", "name"
    )

    query = request.GET.get("q", "").strip()
    category_slug = request.GET.get("category", "").strip()
    type_code = request.GET.get("type", "").strip()
    min_price = request.GET.get("min_price", "").strip()
    max_price = request.GET.get("max_price", "").strip()
    in_stock = request.GET.get("in_stock") == "1"
    on_order = request.GET.get("on_order") == "1"

    main_images_prefetch = Prefetch(
        "images",
        queryset=ProductImage.objects.order_by("-is_main", "sort_order", "id"),
        to_attr="ordered_images",
    )

    products = (
        Product.objects.filter(is_active=True)
        .select_related("category", "product_type")
        .prefetch_related(main_images_prefetch)
        .order_by("name")
    )

    selected_category = None
    if category_slug:
        selected_category = get_object_or_404(Category, slug=category_slug)
        products = products.filter(
            category_id__in=_get_category_descendant_ids(selected_category)
        )
    elif not query and not type_code:
        default_doors = Category.objects.filter(
            slug__in=["dveri", "vhodnye-dveri"]
        ).first()
        if default_doors:
            products = products.filter(
                category_id__in=_get_category_descendant_ids(default_doors)
            )

    if type_code:
        products = products.filter(product_type__code=type_code)

    if query:
        products = products.filter(Q(name__icontains=query) | Q(sku__icontains=query))

    if min_price:
        products = products.filter(price__gte=min_price)

    if max_price:
        products = products.filter(price__lte=max_price)

    if in_stock and not on_order:
        products = products.filter(stock__gt=0)
    elif on_order and not in_stock:
        products = products.filter(stock__lte=0)

    categories_list = list(categories)
    children_map = {}
    for cat in categories_list:
        children_map.setdefault(cat.parent_id, []).append(cat)

    category_options = []

    def add_category_nodes(parent_id=None, depth=0):
        for cat in children_map.get(parent_id, []):
            prefix = "" if depth == 0 else ("  " * (depth - 1) + "└ ")
            category_options.append(
                {
                    "slug": cat.slug,
                    "label": f"{prefix}{cat.name}",
                    "selected": cat.slug == category_slug,
                }
            )
            add_category_nodes(cat.id, depth + 1)

    add_category_nodes(None, 0)

    type_options = [
        {
            "code": pt.code,
            "name": pt.name,
            "selected": pt.code == type_code,
        }
        for pt in product_types
    ]

    context = {
        "products": products,
        "category_options": category_options,
        "type_options": type_options,
        "selected_category": selected_category,
        "filters": {
            "q": query,
            "category": category_slug,
            "type": type_code,
            "min_price": min_price,
            "max_price": max_price,
            "in_stock": in_stock,
            "on_order": on_order,
        },
    }
    return render(request, "catalog/product_list.html", context)


def product_detail(request, slug: str):
    product = get_object_or_404(
        Product.objects.filter(is_active=True)
        .select_related("category", "product_type")
        .prefetch_related("images"),
        slug=slug,
    )
    return render(request, "catalog/product_detail.html", {"product": product})
