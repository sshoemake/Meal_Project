from unittest.mock import patch

from django.contrib.auth.models import User
from django.http import HttpResponse
from django.test import RequestFactory, TestCase
from django.urls import reverse

from app.carts.models import Cart
from app.meals.models import Meal
from app.metrics import views


class MetricsViewsTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.user = User.objects.create_user(username="tester", password="pass")
        self.profile = self.user.profile

    def test_home_uses_render_with_correct_template(self):
        request = self.factory.get("/")
        with patch("app.metrics.views.render") as mock_render:
            mock_render.return_value = HttpResponse("ok")
            response = views.home(request)

            mock_render.assert_called_once_with(request, "metrics/home.html")
            self.assertEqual(response.status_code, 200)

    def test_metrics_list_view_get_queryset_counts_meals(self):
        # Create meals
        m1 = Meal.objects.create(name="Meal A")
        m2 = Meal.objects.create(name="Meal B")

        # Create carts and attach meals to produce different counts
        c1 = Cart.objects.create(yearweek=202201, profile=self.profile)
        c1.meals.add(m1)

        c2 = Cart.objects.create(yearweek=202202, profile=self.profile)
        c2.meals.add(m1)

        c3 = Cart.objects.create(yearweek=202203, profile=self.profile)
        c3.meals.add(m2)

        view = views.MetricsListView()
        qs = list(view.get_queryset())

        counts = {item["meals__name"]: item["total"] for item in qs}

        self.assertEqual(counts.get("Meal A"), 2)
        self.assertEqual(counts.get("Meal B"), 1)

    def test_metrics_page_ignores_carts_without_meals(self):
        self.client.force_login(self.user)
        meal = Meal.objects.create(name="Meal A")

        Cart.objects.create(yearweek=202201, profile=self.profile)
        cart_with_meal = Cart.objects.create(yearweek=202202, profile=self.profile)
        cart_with_meal.meals.add(meal)

        response = self.client.get(reverse("metrics-home"))
        rows = list(response.context["object_list"])

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["meals__id"], meal.pk)
        self.assertEqual(rows[0]["total"], 1)
        self.assertTrue(all(row["meals__id"] is not None for row in rows))
        self.assertContains(response, meal.name)

    def test_metrics_page_renders_empty_state_when_no_carts_have_meals(self):
        self.client.force_login(self.user)
        Cart.objects.create(yearweek=202201, profile=self.profile)

        response = self.client.get(reverse("metrics-home"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["object_list"]), [])
        self.assertContains(response, "No meal data yet.")
