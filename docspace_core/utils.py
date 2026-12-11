"""Cross-app helpers (house standard §4)."""

from django.utils.crypto import get_random_string
from django.utils.text import slugify


def unique_slug_generator(model, base_text, pk=None, size=8):
    """Slugify `base_text`, appending a short random suffix on collision so
    public document URLs never leak a sequential pk."""
    slug = slugify(base_text)[:200] or model.__name__.lower()
    candidate = slug
    qs = model.objects.exclude(pk=pk) if pk else model.objects.all()
    while qs.filter(slug=candidate).exists():
        candidate = f"{slug}-{get_random_string(size).lower()}"
    return candidate
