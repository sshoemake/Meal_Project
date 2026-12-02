from datetime import datetime

from app.meal_project.version import get_app_version
from app.stores.models import Store
from app.stores.utils import resolve_session_store


def store_renderer(request):
    # If the user selected a new store, validate it before storing it.
    if "stores" in request.GET:
        new_store_id = request.GET.get("stores")
        try:
            request.session["def_store"] = int(new_store_id) if new_store_id else None
        except (TypeError, ValueError):
            request.session["def_store"] = None

    resolve_session_store(request)

    return {
        "all_stores": Store.objects.all(),
    }


def user_theme(request):
    theme = "light"

    if request.user.is_authenticated:
        pref = request.user.profile.theme

        if pref == "auto":
            hour = datetime.now().hour
            theme = "dark" if hour >= 18 or hour < 7 else "light"
        else:
            theme = pref

    return {"theme": f"{theme}"}


def app_version(request):
    return {"app_version": get_app_version()}
