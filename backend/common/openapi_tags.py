"""Group API documentation by domain without changing endpoint URLs."""

TAG_ORDER = (
    "Health",
    "Authentication",
    "Account",
    "Addresses",
    "Categories",
    "Products",
    "Cart",
    "Orders",
    "Checkout",
    "Payments",
    "Store",
    "Management - Overview",
    "Management - Categories",
    "Management - Products",
    "Management - Variants",
    "Management - Images",
    "Management - Inventory",
    "Management - Orders",
    "Management - Customers",
    "Management - Payments",
    "Management - Staff",
    "Management - Settings",
    "Schema",
    "Other",
)

MANAGEMENT_TAGS = {
    "overview": "Management - Overview",
    "categories": "Management - Categories",
    "products": "Management - Products",
    "variants": "Management - Variants",
    "images": "Management - Images",
    "stock": "Management - Inventory",
    "orders": "Management - Orders",
    "customers": "Management - Customers",
    "payments": "Management - Payments",
    "staff": "Management - Staff",
    "settings": "Management - Settings",
}


def tag_for_path(path):
    parts = path.strip("/").split("/")
    if parts[:2] != ["api", "v1"]:
        if parts[:2] == ["api", "health"]:
            return "Health"
        if parts[:2] == ["api", "schema"]:
            return "Schema"
        return "Other"
    parts = parts[2:]
    if not parts:
        return "Other"
    first = parts[0]
    if first == "manage":
        return MANAGEMENT_TAGS.get(parts[1] if len(parts) > 1 else "", "Other")
    return {
        "auth": "Authentication",
        "account": "Account",
        "addresses": "Addresses",
        "categories": "Categories",
        "products": "Products",
        "cart": "Cart",
        "orders": "Orders",
        "checkout": "Checkout",
        "payments": "Payments",
        "store": "Store",
    }.get(first, "Other")


def group_operations(result, generator, request, public):
    used = set()
    for path, path_item in result.get("paths", {}).items():
        tag = tag_for_path(path)
        for method, operation in path_item.items():
            if method.lower() in {
                "get",
                "post",
                "put",
                "patch",
                "delete",
                "head",
                "options",
                "trace",
            } and isinstance(operation, dict):
                operation["tags"] = [tag]
                used.add(tag)
    result["tags"] = [{"name": tag} for tag in TAG_ORDER if tag in used]
    return result
