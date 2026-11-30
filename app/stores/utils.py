from django.core.exceptions import ObjectDoesNotExist

from .models import Store


def resolve_session_store(request):
    """Return the selected store, falling back to the user's preferred store.

    A missing, invalid, or stale session value is repaired. When no store
    exists at all, ``None`` is stored in the session and returned so callers
    can render without store-specific data.
    """
    store_id = request.session.get("def_store")
    store = None

    if store_id:
        try:
            store_id = int(store_id)
        except (TypeError, ValueError):
            store_id = None

        if store_id is not None:
            store = Store.objects.filter(id=store_id).first()

    if store is None:
        if request.user.is_authenticated:
            try:
                store = request.user.profile.def_store
            except ObjectDoesNotExist:
                store = None

        if store is None:
            store = Store.objects.filter(default=True).first()

        request.session["def_store"] = store.id if store else None

    return store
