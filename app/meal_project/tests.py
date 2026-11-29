import builtins
import os
from datetime import datetime as DateTime
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser, User
from django.test import RequestFactory, TestCase

import manage
from app.meal_project.context_processors import store_renderer, user_theme
from app.stores.models import Store


class ContextProcessorTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def make_request(self, user=None, query=None):
        request = self.factory.get("/", query or {})
        request.session = {}
        request.user = user or AnonymousUser()
        return request

    def test_store_query_updates_selected_store(self):
        original = Store.objects.create(name="Original store")
        selected = Store.objects.create(name="Selected store")
        request = self.make_request(query={"stores": selected.pk})
        request.session["def_store"] = original.pk

        context = store_renderer(request)

        self.assertEqual(request.session["def_store"], selected.pk)
        self.assertEqual(context["all_stores"].count(), 2)

    def test_store_renderer_uses_users_default_store(self):
        store = Store.objects.create(name="User default")
        user = User.objects.create_user(username="store-user", password="pass")
        user.profile.def_store = store
        user.profile.save()
        request = self.make_request(user=user)

        store_renderer(request)

        self.assertEqual(request.session["def_store"], store.pk)

    def test_store_renderer_falls_back_when_user_profile_is_missing(self):
        default_store = Store.objects.create(name="Site default", default=True)
        user = User.objects.create_user(username="missing-profile", password="pass")
        user.profile.delete()
        request = self.make_request(user=user)

        store_renderer(request)

        self.assertEqual(request.session["def_store"], default_store.pk)

    def test_user_theme_defaults_to_light_for_anonymous_users(self):
        self.assertEqual(user_theme(self.make_request()), {"theme": "light"})

    def test_user_theme_uses_saved_non_auto_preference(self):
        user = User.objects.create_user(username="theme-user", password="pass")
        user.profile.theme = "dark"
        user.profile.save()

        self.assertEqual(user_theme(self.make_request(user=user)), {"theme": "dark"})

    def test_user_theme_auto_preference_follows_local_time(self):
        user = User.objects.create_user(username="auto-theme", password="pass")
        user.profile.theme = "auto"
        user.profile.save()
        request = self.make_request(user=user)

        for hour, expected in ((6, "dark"), (12, "light"), (20, "dark")):
            with self.subTest(hour=hour):
                with patch(
                    "app.meal_project.context_processors.datetime"
                ) as mocked_datetime:
                    mocked_datetime.now.return_value = DateTime(2026, 1, 1, hour)
                    self.assertEqual(user_theme(request), {"theme": expected})


class ManageCommandTests(TestCase):
    def test_main_rejects_other_python_versions(self):
        with patch.object(manage.sys, "version_info", (3, 14)):
            with self.assertRaisesRegex(RuntimeError, "Python 3.15 required"):
                manage.main()

    def test_main_sets_default_settings_and_runs_django_command(self):
        with patch("django.core.management.execute_from_command_line") as execute:
            with patch.dict(os.environ, {}, clear=True):
                with patch.object(manage.sys, "version_info", (3, 15)):
                    with patch.object(manage.sys, "argv", ["manage.py", "check"]):
                        manage.main()

                self.assertEqual(
                    os.environ["DJANGO_SETTINGS_MODULE"],
                    "app.meal_project.settings.dev",
                )
                execute.assert_called_once_with(["manage.py", "check"])

    def test_main_wraps_missing_django_import(self):
        original_import = builtins.__import__

        def import_without_django_management(name, *args, **kwargs):
            if name == "django.core.management":
                raise ImportError("simulated missing dependency")
            return original_import(name, *args, **kwargs)

        with patch.object(manage.sys, "version_info", (3, 15)):
            with patch(
                "builtins.__import__", side_effect=import_without_django_management
            ):
                with self.assertRaisesRegex(ImportError, "Couldn't import Django"):
                    manage.main()
