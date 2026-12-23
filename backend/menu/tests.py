import os
from io import BytesIO
from tempfile import TemporaryDirectory

from django.conf import settings
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from accounts.models import PhoneAccount
from .models import Category, FoodItem
from .serializers import FoodItemSerializer


class FoodImageValidationTests(TestCase):
    def test_image_size_limit_accepts_five_megabytes_and_rejects_more(self):
        serializer = FoodItemSerializer()
        maximum_size = settings.MAX_FOOD_IMAGE_SIZE
        image_at_limit = SimpleUploadedFile(
            "limit.png",
            b"x" * maximum_size,
        )
        image_over_limit = SimpleUploadedFile(
            "oversized.png",
            b"x" * (maximum_size + 1),
        )

        self.assertIs(serializer.validate_image(image_at_limit), image_at_limit)
        with self.assertRaises(ValidationError):
            serializer.validate_image(image_over_limit)


class MenuAPITests(TestCase):
    def setUp(self):
        media_directory = TemporaryDirectory()
        self.addCleanup(media_directory.cleanup)
        self.enterContext(override_settings(MEDIA_ROOT=media_directory.name))

        self.vendor = User.objects.create_user(username="vendor", password="unused")
        PhoneAccount.objects.create(
            user=self.vendor,
            phone_number="+233201234567",
            role=PhoneAccount.Role.VENDOR,
        )
        self.buyer = User.objects.create_user(username="buyer", password="unused")
        PhoneAccount.objects.create(
            user=self.buyer,
            phone_number="+233241234567",
            role=PhoneAccount.Role.BUYER,
        )

        self.vendor_client = APIClient()
        self.vendor_client.force_authenticate(self.vendor)
        self.buyer_client = APIClient()
        self.buyer_client.force_authenticate(self.buyer)

    def _food_image(self):
        image_buffer = BytesIO()
        Image.new("RGB", (1, 1), color="green").save(image_buffer, format="PNG")
        return SimpleUploadedFile(
            "jollof.png",
            image_buffer.getvalue(),
            content_type="image/png",
        )

    def test_vendor_can_create_category_and_food_image(self):
        category_response = self.vendor_client.post(
            "/api/menu/categories/",
            {"name": "Rice Dishes", "description": "Rice meals"},
            format="json",
        )
        self.assertEqual(category_response.status_code, 201)

        food_response = self.vendor_client.post(
            "/api/menu/foods/",
            {
                "name": "Jollof Rice",
                "description": "Served with grilled chicken",
                "category_id": category_response.data["id"],
                "price": "45.00",
                "image": self._food_image(),
                "is_available": "true",
            },
            format="multipart",
        )

        self.assertEqual(food_response.status_code, 201)
        food = FoodItem.objects.get(pk=food_response.data["id"])
        self.assertEqual(food.image.name.split("/")[-1], "jollof.png")
        self.assertIn("/media/food/", food_response.data["image"])
        self.assertEqual(food.category.name, "Rice Dishes")
        buyer_menu = self.buyer_client.get("/api/menu/foods/")
        self.assertEqual([item["id"] for item in buyer_menu.data], [food.id])

    def test_buyers_only_see_available_food_and_categories(self):
        category = Category.objects.create(name="Local Dishes")
        available_food = FoodItem.objects.create(
            name="Banku and Tilapia",
            category=category,
            price="60.00",
            is_available=True,
        )
        FoodItem.objects.create(
            name="Unavailable Soup",
            category=category,
            price="30.00",
            is_available=False,
        )

        buyer_food = self.buyer_client.get("/api/menu/foods/")
        buyer_categories = self.buyer_client.get("/api/menu/categories/")
        vendor_food = self.vendor_client.get("/api/menu/foods/")

        self.assertEqual([item["id"] for item in buyer_food.data], [available_food.id])
        self.assertEqual(
            [item["id"] for item in buyer_categories.data],
            [category.id],
        )
        self.assertEqual(len(vendor_food.data), 2)

    def test_buyer_cannot_manage_menu_and_category_with_food_cannot_be_deleted(self):
        category = Category.objects.create(name="Snacks")
        FoodItem.objects.create(name="Chips", category=category, price="12.00")

        forbidden = self.buyer_client.post(
            "/api/menu/categories/",
            {"name": "Beverages"},
            format="json",
        )
        protected = self.vendor_client.delete(
            f"/api/menu/categories/{category.id}/"
        )

        self.assertEqual(forbidden.status_code, 403)
        self.assertEqual(protected.status_code, 400)
        self.assertTrue(Category.objects.filter(pk=category.id).exists())

    def test_vendor_can_change_availability_and_delete_uploaded_image(self):
        category = Category.objects.create(name="Fast Food")
        food = FoodItem.objects.create(
            name="Burger",
            category=category,
            price="35.00",
            image=self._food_image(),
        )
        image_path = food.image.path

        unavailable = self.vendor_client.patch(
            f"/api/menu/foods/{food.id}/",
            {"is_available": False},
            format="json",
        )
        buyer_menu = self.buyer_client.get("/api/menu/foods/")
        removed = self.vendor_client.delete(f"/api/menu/foods/{food.id}/")

        self.assertEqual(unavailable.status_code, 200)
        self.assertFalse(unavailable.data["is_available"])
        self.assertEqual(buyer_menu.data, [])
        self.assertEqual(removed.status_code, 204)
        self.assertFalse(FoodItem.objects.filter(pk=food.id).exists())
        self.assertFalse(os.path.exists(image_path))
