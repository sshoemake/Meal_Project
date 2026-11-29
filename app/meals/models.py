from django.core.validators import MinLengthValidator
from django.db import models
from django.urls import reverse
from PIL import Image

from app.ingredients.models import Ingredient


class Meal(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.CharField(
        max_length=50, unique=True, validators=[MinLengthValidator(1)]
    )
    notes = models.TextField(null=True, blank=True)
    image = models.ImageField(default="default.jpg", upload_to="meal_pics")

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("meal-detail", kwargs={"pk": self.pk})

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)

        if self.image and self.image.storage.exists(self.image.name):
            image_path = self.image.path
            with Image.open(image_path) as img:
                if img.height > 300 or img.width > 300:
                    img.thumbnail((300, 300))
                    img.save(image_path)


class Meal_Details(models.Model):
    id = models.BigAutoField(primary_key=True)
    ingredient = models.ForeignKey(Ingredient, on_delete=models.CASCADE)
    meal = models.ForeignKey(Meal, on_delete=models.CASCADE)
    quantity = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["ingredient__aisle"]
