from apps.catalog.models import Category, Product


def active_categories():
    return Category.objects.filter(is_active=True).order_by("name")


def active_products(*, category_slug=None, search=None, ordering="-created_at"):
    allowed_ordering = {"name", "-name", "created_at", "-created_at"}
    if ordering not in allowed_ordering:
        ordering = "-created_at"
    queryset = (
        Product.objects.filter(is_active=True)
        .select_related("category")
        .prefetch_related("images", "variants__stock")
    )
    if category_slug:
        queryset = queryset.filter(category__slug=category_slug)
    if search:
        from django.db.models import Q

        queryset = queryset.filter(
            Q(name__icontains=search)
            | Q(description__icontains=search)
            | Q(origin__icontains=search)
            | Q(tasting_notes__icontains=search)
        )
    return queryset.order_by(ordering).distinct()
