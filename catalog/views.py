from decimal import Decimal, InvalidOperation

from django.db.models import Prefetch, Q
from django.shortcuts import get_object_or_404, render

from .models import (
    Attribute,
    Category,
    Product,
    ProductAttributeValue,
    ProductImage,
    ProductType,
    ProductTypeAttribute,
)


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


def _parse_decimal(raw: str) -> Decimal | None:
    if not raw:
        return None
    try:
        return Decimal(raw.replace(",", "."))
    except InvalidOperation:
        return None


def _format_attribute_value(attr_val: ProductAttributeValue) -> str:
    attr = attr_val.attribute
    if (
        attr.input_type == Attribute.InputType.NUMBER
        and attr_val.value_number is not None
    ):
        raw = f"{attr_val.value_number:f}".rstrip("0").rstrip(".")
    elif (
        attr.input_type == Attribute.InputType.BOOLEAN
        and attr_val.value_bool is not None
    ):
        raw = "Да" if attr_val.value_bool else "Нет"
    else:
        raw = attr_val.value_text.strip()

    if not raw:
        return ""
    return f"{raw} {attr.unit}".strip() if attr.unit else raw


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
    has_photo = request.GET.get("has_photo") == "1"
    sort_key = request.GET.get("sort", "name").strip()

    main_images_prefetch = Prefetch(
        "images",
        queryset=ProductImage.objects.order_by("-is_main", "sort_order", "id"),
        to_attr="ordered_images",
    )

    products = (
        Product.objects.filter(is_active=True)
        .select_related("category", "product_type")
        .prefetch_related(main_images_prefetch)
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

    parsed_min_price = _parse_decimal(min_price)
    if parsed_min_price is not None:
        products = products.filter(price__gte=parsed_min_price)

    parsed_max_price = _parse_decimal(max_price)
    if parsed_max_price is not None:
        products = products.filter(price__lte=parsed_max_price)

    if in_stock and not on_order:
        products = products.filter(stock__gt=0)
    elif on_order and not in_stock:
        products = products.filter(stock__lte=0)

    if has_photo:
        products = products.filter(images__isnull=False)

    attribute_filters = []
    has_attr_filters = False
    selected_type = product_types.filter(code=type_code).first() if type_code else None

    if selected_type:
        type_attrs = (
            ProductTypeAttribute.objects.filter(product_type=selected_type)
            .select_related("attribute")
            .order_by("sort_order", "attribute__name")
        )
        attr_ids = [ta.attribute_id for ta in type_attrs]

        text_choices_map: dict[int, list[str]] = {}
        if attr_ids:
            vals = (
                ProductAttributeValue.objects.filter(
                    product__is_active=True,
                    product__product_type=selected_type,
                    attribute_id__in=attr_ids,
                    attribute__input_type=Attribute.InputType.TEXT,
                )
                .exclude(value_text="")
                .values_list("attribute_id", "value_text")
                .distinct()
            )
            for attr_id, val_text in vals:
                text_choices_map.setdefault(attr_id, []).append(val_text.strip())
            for attr_id in text_choices_map:
                text_choices_map[attr_id] = sorted(set(text_choices_map[attr_id]))

        for ta in type_attrs:
            attr = ta.attribute
            param_base = f"attr_{attr.slug}"

            if attr.input_type == Attribute.InputType.NUMBER:
                min_raw = request.GET.get(f"{param_base}_min", "").strip()
                max_raw = request.GET.get(f"{param_base}_max", "").strip()
                min_num = _parse_decimal(min_raw)
                max_num = _parse_decimal(max_raw)

                if min_num is not None:
                    products = products.filter(
                        attribute_values__attribute=attr,
                        attribute_values__value_number__gte=min_num,
                    )
                    has_attr_filters = True
                if max_num is not None:
                    products = products.filter(
                        attribute_values__attribute=attr,
                        attribute_values__value_number__lte=max_num,
                    )
                    has_attr_filters = True

                attribute_filters.append(
                    {
                        "name": attr.name,
                        "slug": attr.slug,
                        "unit": attr.unit,
                        "input_type": attr.input_type,
                        "min_val": min_raw,
                        "max_val": max_raw,
                    }
                )

            elif attr.input_type == Attribute.InputType.BOOLEAN:
                checked = request.GET.get(param_base) == "1"
                if checked:
                    products = products.filter(
                        attribute_values__attribute=attr,
                        attribute_values__value_bool=True,
                    )
                    has_attr_filters = True

                attribute_filters.append(
                    {
                        "name": attr.name,
                        "slug": attr.slug,
                        "unit": attr.unit,
                        "input_type": attr.input_type,
                        "checked": checked,
                    }
                )

            else:
                selected_vals = [
                    v.strip() for v in request.GET.getlist(param_base) if v.strip()
                ]
                choices = text_choices_map.get(attr.id, [])
                use_checkboxes = len(choices) <= 12
                choice_options = [
                    {"value": choice, "selected": choice in selected_vals}
                    for choice in choices
                ]
                if selected_vals:
                    if choices and all(v in choices for v in selected_vals):
                        products = products.filter(
                            attribute_values__attribute=attr,
                            attribute_values__value_text__in=selected_vals,
                        )
                    else:
                        q_text = Q()
                        for v in selected_vals:
                            q_text |= Q(attribute_values__value_text__icontains=v)
                        products = products.filter(
                            Q(attribute_values__attribute=attr) & q_text
                        )
                    has_attr_filters = True

                attribute_filters.append(
                    {
                        "name": attr.name,
                        "slug": attr.slug,
                        "unit": attr.unit,
                        "input_type": attr.input_type,
                        "value": selected_vals[0] if selected_vals else "",
                        "choice_options": choice_options,
                        "use_checkboxes": use_checkboxes,
                    }
                )

    if has_attr_filters or has_photo:
        products = products.distinct()

    sort_map = {
        "name": ("name",),
        "price_asc": ("price", "name"),
        "price_desc": ("-price", "name"),
        "stock_desc": ("-stock", "name"),
    }
    products = products.order_by(*sort_map.get(sort_key, ("name",)))
    products_list = list(products)

    sort_options = [
        {"value": "name", "label": "По названию", "selected": sort_key == "name"},
        {
            "value": "price_asc",
            "label": "Сначала дешевле",
            "selected": sort_key == "price_asc",
        },
        {
            "value": "price_desc",
            "label": "Сначала дороже",
            "selected": sort_key == "price_desc",
        },
        {
            "value": "stock_desc",
            "label": "По остатку",
            "selected": sort_key == "stock_desc",
        },
    ]

    active_filters_count = sum(
        1
        for flag in (
            bool(query),
            bool(category_slug),
            bool(type_code),
            parsed_min_price is not None,
            parsed_max_price is not None,
            in_stock,
            on_order,
            has_photo,
        )
        if flag
    )
    for key, values in request.GET.lists():
        if key.startswith("attr_") and any(v.strip() for v in values):
            active_filters_count += 1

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
        "products": products_list,
        "products_count": len(products_list),
        "category_options": category_options,
        "type_options": type_options,
        "attribute_filters": attribute_filters,
        "sort_options": sort_options,
        "active_filters_count": active_filters_count,
        "selected_category": selected_category,
        "filters": {
            "q": query,
            "category": category_slug,
            "type": type_code,
            "min_price": min_price,
            "max_price": max_price,
            "in_stock": in_stock,
            "on_order": on_order,
            "has_photo": has_photo,
        },
    }
    return render(request, "catalog/product_list.html", context)


def product_detail(request, slug: str):
    attr_values_prefetch = Prefetch(
        "attribute_values",
        queryset=ProductAttributeValue.objects.select_related("attribute"),
        to_attr="prefetched_attribute_values",
    )

    product = get_object_or_404(
        Product.objects.filter(is_active=True)
        .select_related("category", "product_type")
        .prefetch_related("images", attr_values_prefetch),
        slug=slug,
    )

    order_map = dict(
        ProductTypeAttribute.objects.filter(
            product_type=product.product_type
        ).values_list("attribute_id", "sort_order")
    )

    rows_with_order = []
    for av in product.prefetched_attribute_values:
        formatted = _format_attribute_value(av)
        if not formatted:
            continue
        sort_order = order_map.get(av.attribute_id, 10**6)
        rows_with_order.append(
            (
                sort_order,
                av.attribute.name,
                {"name": av.attribute.name, "value": formatted},
            )
        )

    rows_with_order.sort(key=lambda item: (item[0], item[1]))
    attribute_rows = [item[2] for item in rows_with_order]

    return render(
        request,
        "catalog/product_detail.html",
        {
            "product": product,
            "attribute_rows": attribute_rows,
        },
    )
