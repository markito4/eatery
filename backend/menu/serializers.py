from decimal import Decimal

from django.conf import settings
from rest_framework import serializers

from .models import Category, FoodItem


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "description", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")


class FoodItemSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(),
        source="category",
        write_only=True,
    )
    price = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )

    class Meta:
        model = FoodItem
        fields = (
            "id",
            "name",
            "description",
            "category",
            "category_id",
            "price",
            "image",
            "is_available",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")
        extra_kwargs = {
            "image": {"required": False},
            "is_available": {"required": False},
        }

    def validate_image(self, image):
        if image.size > settings.MAX_FOOD_IMAGE_SIZE:
            raise serializers.ValidationError(
                "Food images must be 5 MB or smaller."
            )
        return image

    def update(self, instance, validated_data):
        old_image = instance.image
        updated = super().update(instance, validated_data)
        if old_image and old_image.name != updated.image.name:
            old_image.delete(save=False)
        return updated
