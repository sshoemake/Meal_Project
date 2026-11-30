from django.urls import path

from app.users import api_views

urlpatterns = [path("me/", api_views.me, name="api-me")]
