import os


def get_app_version():
    """Return the baked-in image version, or "unknown" outside a release image."""
    return os.getenv("MEAL_PROJECT_VERSION", "").strip() or "unknown"
