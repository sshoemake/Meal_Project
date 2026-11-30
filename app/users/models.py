import hashlib
import secrets

from django.contrib.auth.models import User
from django.core.files.storage import default_storage
from django.db import models
from PIL import Image

from app.stores.models import Store


class Profile(models.Model):
    id = models.BigAutoField(primary_key=True)
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    image = models.ImageField(default="default.jpg", upload_to="profile_pics")
    def_store = models.ForeignKey(
        Store, on_delete=models.CASCADE, blank=True, null=True
    )
    theme = models.CharField(
        max_length=50,
        choices=[
            ("light", "Light"),
            ("dark", "Dark"),
            ("auto", "Auto"),
        ],
        default="light",
    )
    api_token_hash = models.CharField(
        max_length=64, null=True, blank=True, unique=True, editable=False
    )

    @staticmethod
    def hash_api_token(token):
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def generate_api_token(self):
        token = secrets.token_urlsafe(32)
        self.api_token_hash = self.hash_api_token(token)
        type(self).objects.filter(pk=self.pk).update(api_token_hash=self.api_token_hash)
        return token

    def revoke_api_token(self):
        self.api_token_hash = None
        type(self).objects.filter(pk=self.pk).update(api_token_hash=None)

    def __str__(self):
        return f"{self.user.username} Profile"

    def save(self, *args, **kwargs):
        super().save()

        # check that profile image exists
        if default_storage.exists(self.image.path):
            img = Image.open(self.image.path)

            if img.height > 300 or img.width > 300:
                output_size = (300, 300)
                img.thumbnail(output_size)
                img.save(self.image.path)
