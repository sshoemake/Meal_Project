import json
from datetime import date as Date
from datetime import datetime as DateTime
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import JsonResponse
from django.test import RequestFactory, TestCase
from django.urls import reverse
from PIL import Image

from app.carts.models import Cart
from app.ingredients.models import Ingredient
from app.meals.forms import BookForm
from app.meals.models import Meal, Meal_Details
from app.meals.views import JSONResponseMixin, MealIngUpdate, get_date_label


class MealModelTest(TestCase):
    """Test cases for the Meal model"""

    def setUp(self):
        """Create test meal instances"""
        # Create a simple test image
        img = Image.new("RGB", (100, 100), color="red")
        img_bytes = BytesIO()
        img.save(img_bytes, format="JPEG")
        img_bytes.seek(0)

        self.image = SimpleUploadedFile(
            "test_image.jpg", img_bytes.getvalue(), content_type="image/jpeg"
        )

        self.meal1 = Meal.objects.create(
            name="Spaghetti", notes="Classic Italian pasta", image=self.image
        )

    def test_meal_creation(self):
        """Test creating a meal"""
        self.assertEqual(self.meal1.name, "Spaghetti")
        self.assertEqual(self.meal1.notes, "Classic Italian pasta")

    def test_meal_string_representation(self):
        """Test the string representation of a meal"""
        self.assertEqual(str(self.meal1), "Spaghetti")

    def test_meal_name_is_unique(self):
        """Test that meal names are unique"""
        with self.assertRaises(Exception):
            Meal.objects.create(
                name="Spaghetti", notes="Different notes", image=self.image
            )

    def test_meal_notes_optional(self):
        """Test that notes field is optional"""
        meal = Meal.objects.create(name="Pizza", image=self.image)
        self.assertIsNone(meal.notes)

    def test_meal_default_image(self):
        """Test default image is set"""
        meal = Meal.objects.create(name="Salad")
        self.assertEqual(meal.image.name, "default.jpg")

    def test_meal_image_upload_to_folder(self):
        """Test that images are uploaded to meal_pics folder"""
        self.assertIn("meal_pics", self.meal1.image.name)

    def test_meal_get_absolute_url(self):
        """Test the get_absolute_url method"""
        expected_url = reverse("meal-detail", kwargs={"pk": self.meal1.pk})
        self.assertEqual(self.meal1.get_absolute_url(), expected_url)

    def test_meal_primary_key(self):
        """Test that meal has a BigAutoField primary key"""
        self.assertIsNotNone(self.meal1.pk)
        self.assertIsInstance(self.meal1.pk, int)

    def test_meal_max_name_length(self):
        """Test that meal name cannot exceed max_length"""
        long_name = "A" * 51  # Exceeds max_length of 50
        meal = Meal(name=long_name, image=self.image)
        with self.assertRaises(Exception):
            meal.full_clean()

    def test_meal_image_resize_large(self):
        """Test that large images are resized to 300x300"""
        # Create a large test image
        large_img = Image.new("RGB", (500, 500), color="blue")
        large_img_bytes = BytesIO()
        large_img.save(large_img_bytes, format="JPEG")
        large_img_bytes.seek(0)

        large_image = SimpleUploadedFile(
            "large_test_image.jpg",
            large_img_bytes.getvalue(),
            content_type="image/jpeg",
        )

        meal = Meal.objects.create(name="Large Pizza", image=large_image)

        # Verify image was saved and resized
        self.assertIsNotNone(meal.image)
        with Image.open(meal.image.path) as saved_image:
            self.assertEqual(saved_image.size, (300, 300))

    def test_meal_image_resize_small(self):
        """Test that small images are not resized"""
        small_img = Image.new("RGB", (100, 100), color="green")
        small_img_bytes = BytesIO()
        small_img.save(small_img_bytes, format="JPEG")
        small_img_bytes.seek(0)

        small_image = SimpleUploadedFile(
            "small_test_image.jpg",
            small_img_bytes.getvalue(),
            content_type="image/jpeg",
        )

        meal = Meal.objects.create(name="Small Snack", image=small_image)

        self.assertIsNotNone(meal.image)
        with Image.open(meal.image.path) as saved_image:
            self.assertEqual(saved_image.size, (100, 100))

    def test_meal_required_name_field(self):
        meal = Meal(image=self.image)

        with self.assertRaises(ValidationError):
            meal.full_clean()


class MealDetailsModelTest(TestCase):
    """Test cases for the Meal_Details model"""

    def setUp(self):
        """Create test instances"""
        # Create test image
        img = Image.new("RGB", (100, 100), color="red")
        img_bytes = BytesIO()
        img.save(img_bytes, format="JPEG")
        img_bytes.seek(0)

        image = SimpleUploadedFile(
            "test_image.jpg", img_bytes.getvalue(), content_type="image/jpeg"
        )

        self.meal = Meal.objects.create(
            name="Pasta Carbonara", notes="Traditional Italian dish", image=image
        )

        self.ingredient1 = Ingredient.objects.create(
            name="Spaghetti", aisle=1.0, auto_add=True
        )

        self.ingredient2 = Ingredient.objects.create(
            name="Eggs", aisle=3.0, auto_add=True
        )

        self.meal_details = Meal_Details.objects.create(
            ingredient=self.ingredient1, meal=self.meal, quantity=200
        )

    def test_meal_details_creation(self):
        """Test creating meal details"""
        self.assertEqual(self.meal_details.ingredient, self.ingredient1)
        self.assertEqual(self.meal_details.meal, self.meal)
        self.assertEqual(self.meal_details.quantity, 200)

    def test_meal_details_foreign_key_to_ingredient(self):
        """Test the foreign key relationship to Ingredient"""
        self.assertIsInstance(self.meal_details.ingredient, Ingredient)
        self.assertEqual(self.meal_details.ingredient.name, "Spaghetti")

    def test_meal_details_foreign_key_to_meal(self):
        """Test the foreign key relationship to Meal"""
        self.assertIsInstance(self.meal_details.meal, Meal)
        self.assertEqual(self.meal_details.meal.name, "Pasta Carbonara")

    def test_meal_details_quantity_positive(self):
        """Test that quantity is a positive small integer"""
        self.assertGreater(self.meal_details.quantity, 0)
        self.assertIsInstance(self.meal_details.quantity, int)

    def test_meal_details_quantity_max_value(self):
        """Test PositiveSmallIntegerField max value (32767)"""
        meal_details = Meal_Details.objects.create(
            ingredient=self.ingredient1, meal=self.meal, quantity=32767
        )
        self.assertEqual(meal_details.quantity, 32767)

    def test_meal_details_cascade_delete_ingredient(self):
        """Test that Meal_Details is deleted when ingredient is deleted"""
        meal_details_id = self.meal_details.pk
        self.ingredient1.delete()

        with self.assertRaises(Meal_Details.DoesNotExist):
            Meal_Details.objects.get(pk=meal_details_id)

    def test_meal_details_cascade_delete_meal(self):
        """Test that Meal_Details is deleted when meal is deleted"""
        meal_details_id = self.meal_details.pk
        self.meal.delete()

        with self.assertRaises(Meal_Details.DoesNotExist):
            Meal_Details.objects.get(pk=meal_details_id)

    def test_multiple_meal_details_same_meal(self):
        """Test that a meal can have multiple ingredients"""
        Meal_Details.objects.create(
            ingredient=self.ingredient2, meal=self.meal, quantity=150
        )

        meal_details = Meal_Details.objects.filter(meal=self.meal)
        self.assertEqual(meal_details.count(), 2)

    def test_multiple_meal_details_same_ingredient(self):
        """Test that an ingredient can be in multiple meals"""
        # Create another meal
        img = Image.new("RGB", (100, 100), color="blue")
        img_bytes = BytesIO()
        img.save(img_bytes, format="JPEG")
        img_bytes.seek(0)

        image = SimpleUploadedFile(
            "test_image2.jpg", img_bytes.getvalue(), content_type="image/jpeg"
        )

        meal2 = Meal.objects.create(name="Lasagna", image=image)

        Meal_Details.objects.create(
            ingredient=self.ingredient1, meal=meal2, quantity=300
        )

        meal_details = Meal_Details.objects.filter(ingredient=self.ingredient1)
        self.assertEqual(meal_details.count(), 2)

    def test_meal_details_ordering_by_ingredient_aisle(self):
        """Test that meal details are ordered by ingredient aisle"""
        # ingredient1 has aisle 1.0, ingredient2 has aisle 3.0
        Meal_Details.objects.create(
            ingredient=self.ingredient2, meal=self.meal, quantity=150
        )

        meal_details_list = Meal_Details.objects.filter(meal=self.meal)
        self.assertEqual(meal_details_list[0].ingredient.aisle, 1.0)
        self.assertEqual(meal_details_list[1].ingredient.aisle, 3.0)

    def test_meal_details_primary_key(self):
        """Test that Meal_Details has a BigAutoField primary key"""
        self.assertIsNotNone(self.meal_details.pk)
        self.assertIsInstance(self.meal_details.pk, int)

    def test_meal_details_different_quantities(self):
        """Test that same ingredient can have different quantities in different meals"""
        img = Image.new("RGB", (100, 100), color="green")
        img_bytes = BytesIO()
        img.save(img_bytes, format="JPEG")
        img_bytes.seek(0)

        image = SimpleUploadedFile(
            "test_image3.jpg", img_bytes.getvalue(), content_type="image/jpeg"
        )

        meal2 = Meal.objects.create(name="Fettuccine", image=image)

        meal_details2 = Meal_Details.objects.create(
            ingredient=self.ingredient1, meal=meal2, quantity=400
        )

        self.assertEqual(self.meal_details.quantity, 200)
        self.assertEqual(meal_details2.quantity, 400)


class MealsViewsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="tester", password="pass")
        self.profile = self.user.profile
        # self.profile = Profile.objects.create(user=self.user)

    def test_json_response_mixin_gets_and_renders(self):
        mix = JSONResponseMixin()
        data = {"ok": True}
        resp = mix.render_to_json_response(data)
        self.assertIsInstance(resp, JsonResponse)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(json.loads(resp.content.decode()), data)

    def test_home_view_lists_meals(self):
        Meal.objects.create(name="Meal X")
        resp = self.client.get(reverse("meals-home"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Meal X")
        self.assertContains(resp, "Top 10 Meals")
        self.assertNotContains(resp, ">Metrics</a>")

    def test_get_date_label_returns_string(self):
        s = get_date_label(0)
        self.assertIsInstance(s, str)
        self.assertTrue(len(s) > 0)

    def test_get_date_label_rolls_forward_after_week_53(self):
        class FixedDate(Date):
            @classmethod
            def today(cls):
                return cls(2026, 12, 28)

        fake_datetime = SimpleNamespace(date=FixedDate, datetime=DateTime)
        with patch("app.meals.views.datetime", fake_datetime):
            label = get_date_label(1)

        self.assertRegex(label, r"^[A-Z][a-z]{2} \d{1,2}$")

    def test_get_date_label_rolls_back_before_week_1(self):
        class FixedDate(Date):
            @classmethod
            def today(cls):
                return cls(2027, 1, 4)

        fake_datetime = SimpleNamespace(date=FixedDate, datetime=DateTime)
        with patch("app.meals.views.datetime", fake_datetime):
            label = get_date_label(-3)

        self.assertRegex(label, r"^[A-Z][a-z]{2} \d{1,2}$")

    def test_book_form_adds_bootstrap_class_to_fields(self):
        form = BookForm()

        for field in form.fields.values():
            self.assertIn("form-control", field.widget.attrs["class"])

    def test_meal_detail_get_and_context(self):
        m = Meal.objects.create(name="DetailMeal")
        # create ingredient and meal_details
        ing = Ingredient.objects.create(name="I1", aisle=1.0, auto_add=True)
        Meal_Details.objects.create(ingredient=ing, meal=m, quantity=1)

        # create a cart that contains this meal so MealDisplay.carts picks it up
        cart = Cart.objects.create(yearweek=202201, profile=self.profile)
        cart.meals.add(m)

        resp = self.client.get(reverse("meal-detail", kwargs={"pk": m.pk}))
        self.assertEqual(resp.status_code, 200)
        # context available
        self.assertIn("ingredients", resp.context)
        self.assertIn("curr_ing_ids", resp.context)
        self.assertIn("carts", resp.context)
        self.assertContains(resp, "onItemAdd: function ()")

    def test_meal_ingredient_update_context_contains_ingredients(self):
        meal = Meal.objects.create(name="Meal ingredient context")
        ingredient = Ingredient.objects.create(
            name="Context ingredient", aisle=2, auto_add=True
        )
        Meal_Details.objects.create(ingredient=ingredient, meal=meal, quantity=1)
        view = MealIngUpdate()
        view.setup(RequestFactory().get("/"), pk=meal.pk)
        view.object = meal

        context = view.get_context_data()

        self.assertEqual(
            list(context["ingredients"].values_list("pk", flat=True)), [ingredient.pk]
        )
        self.assertEqual(list(context["curr_ing_ids"]), [ingredient.pk])

    def test_meal_detail_returns_404_for_missing_meal(self):
        response = self.client.get(reverse("meal-detail", kwargs={"pk": 9999}))

        self.assertEqual(response.status_code, 404)

    def test_meal_create_requires_login(self):
        response = self.client.get(reverse("meal-create"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('meal-create')}",
        )

    def test_meal_create_returns_json_for_invalid_ajax_submission(self):
        self.client.login(username="tester", password="pass")

        response = self.client.post(
            reverse("meal-create"),
            {"name": ""},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 200)
        payload = json.loads(response.content)
        self.assertFalse(payload["form_is_valid"])
        self.assertIn("html_form", payload)
        self.assertFalse(Meal.objects.exists())

    def test_meal_create_redirects_after_regular_form_submission(self):
        self.client.login(username="tester", password="pass")

        response = self.client.post(
            reverse("meal-create"),
            {"name": "Regular form meal", "notes": "Made in the browser"},
        )

        meal = Meal.objects.get(name="Regular form meal")
        self.assertRedirects(response, reverse("meal-detail", kwargs={"pk": meal.pk}))

    def test_meal_create_renders_regular_form_errors(self):
        self.client.login(username="tester", password="pass")

        response = self.client.post(reverse("meal-create"), {"name": ""})

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "meals/meal_form.html")
        self.assertFalse(Meal.objects.exists())

    def test_meal_update_displays_existing_meal(self):
        meal = Meal.objects.create(name="Meal to edit")
        self.client.login(username="tester", password="pass")

        response = self.client.get(reverse("meal-update", kwargs={"pk": meal.pk}))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "meals/meal_form.html")
        self.assertEqual(response.context["form"].instance, meal)

    def test_meal_delete_displays_confirmation(self):
        meal = Meal.objects.create(name="Meal to confirm deletion")
        self.client.login(username="tester", password="pass")

        response = self.client.get(reverse("meal-delete", kwargs={"pk": meal.pk}))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "meals/meal_confirm_delete.html")
        self.assertEqual(response.context["object"], meal)

    def test_meal_update_changes_meal(self):
        meal = Meal.objects.create(name="Old meal")
        self.client.login(username="tester", password="pass")

        response = self.client.post(
            reverse("meal-update", kwargs={"pk": meal.pk}),
            {"name": "Updated meal", "notes": "Updated notes"},
        )

        self.assertRedirects(response, reverse("meal-detail", kwargs={"pk": meal.pk}))
        meal.refresh_from_db()
        self.assertEqual(meal.name, "Updated meal")
        self.assertEqual(meal.notes, "Updated notes")

    def test_meal_delete_removes_meal(self):
        meal = Meal.objects.create(name="Meal to delete")
        self.client.login(username="tester", password="pass")

        response = self.client.post(reverse("meal-delete", kwargs={"pk": meal.pk}))

        self.assertRedirects(response, reverse("meals-home"))
        self.assertFalse(Meal.objects.filter(pk=meal.pk).exists())

    def test_addtocart_requires_login(self):
        meal = Meal.objects.create(name="Private cart meal")

        response = self.client.get(reverse("meal-addtocart", kwargs={"pk": meal.pk}))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('meal-addtocart', kwargs={'pk': meal.pk})}",
        )

    def test_meal_ing_update_post_creates_meal_details(self):
        m = Meal.objects.create(name="UpdMeal")
        i1 = Ingredient.objects.create(name="A", aisle=1.0, auto_add=True)
        i2 = Ingredient.objects.create(name="B", aisle=1.0, auto_add=True)

        self.client.login(username="tester", password="pass")

        data = {"message": "hi", "dd_ing_list": [str(i1.pk), str(i2.pk)]}
        resp = self.client.post(reverse("meal-detail", kwargs={"pk": m.pk}), data)

        # should redirect to meal-detail
        self.assertIn(resp.status_code, (302, 303))

        mds = Meal_Details.objects.filter(meal=m)
        self.assertEqual(mds.count(), 2)

    def test_addtocart_post_adds_meal_to_cart(self):
        m = Meal.objects.create(name="CartMeal")
        # create cart and set session to use it (avoid creation path)
        cart = Cart.objects.create(yearweek=202201, profile=self.profile)

        self.client.login(username="tester", password="pass")
        session = self.client.session
        session["cart_id"] = cart.id
        session.save()

        resp = self.client.post(reverse("meal-addtocart", kwargs={"pk": m.pk}))
        self.assertIn(resp.status_code, (302, 303))

        cart.refresh_from_db()
        self.assertIn(m, cart.meals.all())

    def test_addtocart_page_lists_meal_ingredients(self):
        meal = Meal.objects.create(name="Meal for cart page")
        ingredient = Ingredient.objects.create(
            name="Fresh basil", aisle=1, auto_add=True
        )
        Meal_Details.objects.create(ingredient=ingredient, meal=meal, quantity=1)
        self.client.force_login(self.user)

        response = self.client.get(reverse("meal-addtocart", kwargs={"pk": meal.pk}))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "meals/addtocart.html")
        self.assertContains(response, "Fresh basil")

    def test_book_create_returns_json_and_creates_meal(self):
        data = {"name": "Booked", "notes": "n"}
        url = reverse("meal-create")
        # Must be logged in because MealCreateView uses LoginRequiredMixin
        self.client.login(username="tester", password="pass")
        # simulate AJAX request (X-Requested-With header)
        resp = self.client.post(url, data, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        # save_book_form / MealCreateView returns JsonResponse for AJAX
        self.assertEqual(resp.status_code, 200)
        js = json.loads(resp.content.decode())
        self.assertTrue(js.get("form_is_valid"))
        self.assertTrue(Meal.objects.filter(name="Booked").exists())

    def test_about_view(self):
        resp = self.client.get(reverse("meals-about"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "About")
