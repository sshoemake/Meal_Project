import builtins
import os
from datetime import datetime as DateTime
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser, User
from django.test import Client, RequestFactory, TestCase
from django.urls import reverse

import manage
from app.meal_project.context_processors import (
    app_version,
    store_renderer,
    user_theme,
)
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

    def test_store_renderer_repairs_invalid_session_values(self):
        default_store = Store.objects.create(name="Site default", default=True)

        for bad_value in (None, 9999, "not-an-id"):
            with self.subTest(bad_value=bad_value):
                request = self.make_request()
                request.session["def_store"] = bad_value

                store_renderer(request)

                self.assertEqual(request.session["def_store"], default_store.pk)

    def test_store_renderer_repairs_session_from_user_profile(self):
        profile_store = Store.objects.create(name="Profile store")
        user = User.objects.create_user(username="profile-store", password="pass")
        user.profile.def_store = profile_store
        user.profile.save()
        request = self.make_request(user=user)
        request.session["def_store"] = 9999

        store_renderer(request)

        self.assertEqual(request.session["def_store"], profile_store.pk)

    def test_store_renderer_handles_invalid_store_query_parameter(self):
        default_store = Store.objects.create(name="Site default", default=True)
        request = self.make_request(query={"stores": "not-an-id"})
        request.session["def_store"] = 9999

        store_renderer(request)

        self.assertEqual(request.session["def_store"], default_store.pk)

    def test_store_renderer_with_no_stores_leaves_no_store_selected(self):
        request = self.make_request()
        request.session["def_store"] = 9999

        context = store_renderer(request)

        self.assertEqual(request.session["def_store"], None)
        self.assertEqual(context["all_stores"].count(), 0)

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

    def test_app_version_reads_environment(self):
        with patch.dict(os.environ, {"MEAL_PROJECT_VERSION": "v2.4.2"}):
            self.assertEqual(app_version(None), {"app_version": "v2.4.2"})

    def test_app_version_defaults_to_unknown(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("MEAL_PROJECT_VERSION", None)

            self.assertEqual(app_version(None), {"app_version": "unknown"})

    def test_app_version_treats_blank_value_as_unknown(self):
        with patch.dict(os.environ, {"MEAL_PROJECT_VERSION": "  "}):
            self.assertEqual(app_version(None), {"app_version": "unknown"})


class VersionApiTests(TestCase):
    def setUp(self):
        self.url = reverse("api-version")

    def test_returns_baked_version_without_authentication(self):
        with patch.dict(os.environ, {"MEAL_PROJECT_VERSION": "v2.4.2"}):
            response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"version": "v2.4.2"})

    def test_returns_unknown_when_version_is_not_set(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("MEAL_PROJECT_VERSION", None)

            response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"version": "unknown"})

    def test_rejects_post(self):
        self.assertEqual(self.client.post(self.url).status_code, 405)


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


class HealthViewTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_health_returns_bodyless_200_without_redirect(self):
        for path in ("/health", "/health/"):
            with self.subTest(path=path):
                response = self.client.get(path)

                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.content, b"")

                head_response = self.client.head(path)

                self.assertEqual(head_response.status_code, 200)
                self.assertEqual(head_response.content, b"")

    def test_health_logs_forwarding_headers(self):
        with self.assertLogs("app.meal_project.health", level="INFO") as logs:
            self.client.get(
                "/health",
                headers={
                    "X-Forwarded-For": "203.0.113.10, 10.0.0.1",
                    "X-Real-IP": "203.0.113.10",
                    "User-Agent": "uptime-monitor/1.0",
                },
            )

        self.assertIn("203.0.113.10, 10.0.0.1", logs.output[0])
        self.assertIn("203.0.113.10", logs.output[0])
        self.assertIn("uptime-monitor/1.0", logs.output[0])

    def test_health_rejects_post(self):
        self.assertEqual(self.client.post("/health").status_code, 405)
