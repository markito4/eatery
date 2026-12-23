from rest_framework import viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser

from accounts.models import PhoneAccount

from .models import Category, FoodItem
from .permissions import VendorOrReadOnly
from .serializers import CategorySerializer, FoodItemSerializer


def _is_vendor(user):
    return user.is_authenticated and PhoneAccount.objects.filter(
        user=user,
        role=PhoneAccount.Role.VENDOR,
    ).exists()


class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    permission_classes = [VendorOrReadOnly]

    def get_queryset(self):
        categories = Category.objects.all()
        if not _is_vendor(self.request.user):
            categories = categories.filter(food_items__is_available=True).distinct()
        return categories

    def destroy(self, request, *args, **kwargs):
        category = self.get_object()
        if category.food_items.exists():
            raise ValidationError(
                {"detail": "Remove or reassign this category's food items first."}
            )
        return super().destroy(request, *args, **kwargs)


class FoodItemViewSet(viewsets.ModelViewSet):
    serializer_class = FoodItemSerializer
    permission_classes = [VendorOrReadOnly]
    parser_classes = [JSONParser, FormParser, MultiPartParser]

    def get_queryset(self):
        items = FoodItem.objects.select_related("category").all()
        if not _is_vendor(self.request.user):
            items = items.filter(is_available=True)
        return items

    def perform_destroy(self, instance):
        image = instance.image
        super().perform_destroy(instance)
        if image:
            image.delete(save=False)


