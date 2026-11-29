from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image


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
