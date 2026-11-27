from django.db.models import Count
from django.urls import reverse

from .categories import CATEGORIES, GROUPS
from .models import VaultEntry


def navigation(user):
    counts = dict(
        VaultEntry.objects.filter(user=user)
        .values_list("category")
        .annotate(count=Count("id"))
    )

    groups = []
    for group in GROUPS:
        items = []
        for key in group["keys"]:
            meta = CATEGORIES[key]
            items.append(
                {
                    "key": key,
                    "name": meta["name"],
                    "count": counts.get(key, 0),
                    "url": reverse("vault:category", args=[key]),
                }
            )
        groups.append({"name": group["name"], "categories": items})

    return {
        "groups": groups,
        "counts": counts,
        "total_records": sum(counts.values()),
        "used_drawers": sum(1 for count in counts.values() if count),
    }
