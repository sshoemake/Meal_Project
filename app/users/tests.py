from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from app.users.models import Profile


# Create your tests here.
class BaseTest(TestCase):
    def setUp(self):
        self.register_url = reverse("register")
        self.login_url = reverse("login")

        self.user = {
            "username": "shoes",
            "email": "shoes@shoes.com",
            "password1": "1XISRUkwtuK",
            "password2": "1XISRUkwtuK",
        }
        return super().setUp()


class RegisterTest(BaseTest):
    def test_can_view_page_correctly(self):
        response = self.client.get(self.register_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "users/register.html")

    def test_can_register_user(self):
        response = self.client.post(self.register_url, self.user, format="text/html")
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, self.login_url)
        user = User.objects.get(username=self.user["username"])
        self.assertEqual(user.email, self.user["email"])
        self.assertTrue(hasattr(user, "profile"))

    def test_invalid_registration_keeps_user_uncreated(self):
        invalid_user = {**self.user, "password2": "a-different-password"}

        response = self.client.post(self.register_url, invalid_user)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username=self.user["username"]).exists())

    def test_cant_register_duplicate_username(self):
        self.client.post(self.register_url, self.user)

        response = self.client.post(self.register_url, self.user)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "A user with that username already exists")


class LoginTest(BaseTest):
    def test_can_access_page(self):
        response = self.client.get(self.login_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "users/login.html")

    def test_login_success(self):
        self.client.post(self.register_url, self.user, format="text/html")
        user = User.objects.filter(email=self.user["email"]).first()
        user.is_active = True
        user.save()

        response = self.client.post(self.login_url, self.user, format="text/html")
        self.assertEqual(response.status_code, 200)
        # self.assertTemplateUsed(response, 'users/login.html')
        # print(response)

    def test_cantlogin_with_unverified_email(self):
        # self.client.post(self.register_url,self.user,format='text/html')
        # user=User.objects.filter(email=self.user['email']).first()
        # user.is_active=True
        # user.save()

        response = self.client.post(self.login_url, self.user, format="text/html")
        self.assertEqual(response.status_code, 200)
        # self.assertTemplateUsed(response, 'users/login.html')
        # print(response)

    def test_str_returns_username(self):
        self.user1 = User.objects.create_user(username="tester", password="pass")
        self.profile = self.user1.profile

        self.assertEqual(str(self.profile), "tester Profile")


class ProfileViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="profile-user",
            email="profile@example.com",
            password="test-password",
        )
        self.profile_url = reverse("profile")

    def test_profile_requires_login(self):
        response = self.client.get(self.profile_url)

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={self.profile_url}",
        )

    def test_profile_displays_user_and_profile_forms(self):
        self.client.force_login(self.user)

        response = self.client.get(self.profile_url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "users/profile.html")
        self.assertIn("u_form", response.context)
        self.assertIn("p_form", response.context)

    def test_profile_post_updates_user_and_profile(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.profile_url,
            {
                "username": "updated-profile-user",
                "email": "updated@example.com",
                "def_store": "",
                "theme": "dark",
            },
        )

        self.assertRedirects(response, self.profile_url)
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, "updated-profile-user")
        self.assertEqual(self.user.email, "updated@example.com")
        self.assertEqual(self.user.profile.theme, "dark")

    def test_invalid_profile_post_does_not_update_user(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.profile_url,
            {
                "username": "should-not-save",
                "email": "not-an-email",
                "def_store": "",
                "theme": "unsupported-theme",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, "profile-user")
        self.assertEqual(self.user.email, "profile@example.com")

    def test_profile_save_resizes_large_uploaded_image(self):
        image_bytes = BytesIO()
        Image.new("RGB", (500, 400), color="blue").save(image_bytes, format="JPEG")
        upload = SimpleUploadedFile(
            "large-profile.jpg", image_bytes.getvalue(), content_type="image/jpeg"
        )

        with TemporaryDirectory() as media_root, override_settings(
            MEDIA_ROOT=media_root
        ):
            profile = self.user.profile
            profile.image = upload
            profile.save()

            with Image.open(profile.image.path) as saved_image:
                self.assertEqual(saved_image.size, (300, 240))


class ApiTokenTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="api-user", email="api@example.com", password="password"
        )
        self.other_user = User.objects.create_user(
            username="other-api-user", password="password"
        )
        self.me_url = reverse("api-me")
        self.generate_url = reverse("api-token-generate")
        self.revoke_url = reverse("api-token-revoke")

    def request_with_token(self, token, url=None):
        return self.client.get(
            url or self.me_url,
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

    def test_me_requires_a_valid_bearer_token(self):
        response = self.client.get(self.me_url)

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.headers["WWW-Authenticate"], "Bearer")

    def test_me_rejects_invalid_or_wrong_scheme_tokens(self):
        for header in ("Bearer invalid", "Token invalid", "Bearer"):
            with self.subTest(header=header):
                response = self.client.get(self.me_url, HTTP_AUTHORIZATION=header)
                self.assertEqual(response.status_code, 401)

    def test_valid_token_identifies_its_owner(self):
        token = self.user.profile.generate_api_token()

        response = self.request_with_token(
            token, f"{self.me_url}?user_id={self.other_user.pk}"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(), {"authenticated": True, "username": "api-user"}
        )

    def test_each_user_token_resolves_only_to_its_owner(self):
        first_token = self.user.profile.generate_api_token()
        second_token = self.other_user.profile.generate_api_token()

        first_response = self.request_with_token(first_token)
        second_response = self.request_with_token(second_token)

        self.assertEqual(first_response.json()["username"], "api-user")
        self.assertEqual(second_response.json()["username"], "other-api-user")

    def test_inactive_user_token_is_rejected(self):
        token = self.user.profile.generate_api_token()
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        self.assertEqual(self.request_with_token(token).status_code, 401)

    def test_token_generation_shows_secret_once_and_stores_only_hash(self):
        self.client.force_login(self.user)

        response = self.client.post(self.generate_url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "users/api_token_created.html")
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        token = response.context["token"]
        self.assertContains(response, token)
        self.user.profile.refresh_from_db()
        self.assertEqual(
            self.user.profile.api_token_hash, Profile.hash_api_token(token)
        )
        self.assertNotEqual(self.user.profile.api_token_hash, token)
        profile_response = self.client.get(reverse("profile"))
        self.assertNotContains(profile_response, token)

    def test_regenerating_token_invalidates_the_previous_token(self):
        old_token = self.user.profile.generate_api_token()
        self.client.force_login(self.user)

        response = self.client.post(self.generate_url)
        new_token = response.context["token"]

        self.assertNotEqual(old_token, new_token)
        self.assertEqual(self.request_with_token(old_token).status_code, 401)
        self.assertEqual(self.request_with_token(new_token).status_code, 200)

    def test_token_management_requires_login_and_post(self):
        response = self.client.post(self.generate_url)
        self.assertRedirects(
            response,
            f"{reverse('login')}?next={self.generate_url}",
        )

        self.client.force_login(self.user)
        response = self.client.get(self.generate_url)
        self.assertEqual(response.status_code, 405)

    def test_revoking_token_invalidates_it(self):
        token = self.user.profile.generate_api_token()
        self.client.force_login(self.user)

        response = self.client.post(self.revoke_url)

        self.assertRedirects(response, reverse("profile"))
        self.user.profile.refresh_from_db()
        self.assertIsNone(self.user.profile.api_token_hash)
        self.assertEqual(self.request_with_token(token).status_code, 401)
