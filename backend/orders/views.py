from decimal import Decimal

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import ValidationError

from accounts.models import PhoneAccount
from menu.models import FoodItem
from menu.serializers import FoodItemSerializer
from accounts.models import PhoneAccount
from notifications.models import Notification
from notifications.services import emit_notification

from .models import Cart, CartItem, Order, OrderItem


MAX_CART_QUANTITY = 99


class IsBuyer(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and PhoneAccount.objects.filter(
            user=request.user,
            role=PhoneAccount.Role.BUYER,
        ).exists()


class AddCartItemSerializer(serializers.Serializer):
    food_item_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(
        min_value=1,
        max_value=MAX_CART_QUANTITY,
        default=1,
    )


class CartQuantitySerializer(serializers.Serializer):
    quantity = serializers.IntegerField(
        min_value=1,
        max_value=MAX_CART_QUANTITY,
    )


class CartItemSerializer(serializers.ModelSerializer):
    food_item = FoodItemSerializer(read_only=True)
    line_total = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        read_only=True,
    )

    class Meta:
        model = CartItem
        fields = ("id", "food_item", "quantity", "line_total")


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    item_count = serializers.SerializerMethodField()
    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = ("id", "items", "item_count", "subtotal")

    def get_item_count(self, cart):
        return sum(item.quantity for item in cart.items.all())

    def get_subtotal(self, cart):
        subtotal = sum(
            (item.line_total for item in cart.items.all()),
            start=Decimal("0.00"),
        )
        return format(subtotal, ".2f")


class OrderItemSerializer(serializers.ModelSerializer):
    food_item_id = serializers.IntegerField(read_only=True, allow_null=True)
    line_total = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        read_only=True,
    )

    class Meta:
        model = OrderItem
        fields = (
            "id",
            "food_item_id",
            "name",
            "unit_price",
            "quantity",
            "line_total",
        )


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    buyer_name = serializers.SerializerMethodField()
    buyer_phone = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = (
            "id",
            "status",
            "total",
            "created_at",
            "updated_at",
            "items",
            "buyer_name",
            "buyer_phone",
        )

    def get_buyer_name(self, order):
        name = order.user.get_full_name().strip()
        return name or order.user.username

    def get_buyer_phone(self, order):
        account = getattr(order.user, "phone_account", None)
        return account.phone_number if account else ""


def _get_cart(user):
    cart, _ = Cart.objects.get_or_create(user=user)
    return Cart.objects.prefetch_related(
        "items__food_item__category"
    ).get(pk=cart.pk)


def _serialize_cart(cart, request):
    return CartSerializer(cart, context={"request": request}).data


class CartView(APIView):
    permission_classes = [IsAuthenticated, IsBuyer]

    def get(self, request):
        return Response(_serialize_cart(_get_cart(request.user), request))


class CartItemsView(APIView):
    permission_classes = [IsAuthenticated, IsBuyer]

    def post(self, request):
        input_serializer = AddCartItemSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            cart, _ = Cart.objects.get_or_create(user=request.user)
            Cart.objects.select_for_update().get(pk=cart.pk)
            food_item = FoodItem.objects.select_for_update().filter(
                pk=input_serializer.validated_data["food_item_id"],
                is_available=True,
            ).first()
            if food_item is None:
                raise ValidationError(
                    {"food_item_id": "This food item is not available."}
                )

            quantity = input_serializer.validated_data["quantity"]
            cart_item, created = CartItem.objects.select_for_update().get_or_create(
                cart=cart,
                food_item=food_item,
                defaults={"quantity": quantity},
            )
            if not created:
                updated_quantity = cart_item.quantity + quantity
                if updated_quantity > MAX_CART_QUANTITY:
                    raise ValidationError(
                        {
                            "quantity": (
                                f"A cart item cannot exceed {MAX_CART_QUANTITY}."
                            )
                        }
                    )
                cart_item.quantity = updated_quantity
                cart_item.save(update_fields=("quantity", "updated_at"))
            updated_cart = _get_cart(request.user)

        return Response(_serialize_cart(updated_cart, request))


class CartItemDetailView(APIView):
    permission_classes = [IsAuthenticated, IsBuyer]

    def patch(self, request, pk):
        input_serializer = CartQuantitySerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            cart = get_object_or_404(
                Cart.objects.select_for_update(),
                user=request.user,
            )
            cart_item = get_object_or_404(
                CartItem.objects.select_for_update().filter(
                    cart=cart
                ),
                pk=pk,
            )
            cart_item.quantity = input_serializer.validated_data["quantity"]
            cart_item.save(update_fields=("quantity", "updated_at"))
            updated_cart = _get_cart(request.user)

        return Response(_serialize_cart(updated_cart, request))

    def delete(self, request, pk):
        with transaction.atomic():
            cart = get_object_or_404(
                Cart.objects.select_for_update(),
                user=request.user,
            )
            cart_item = get_object_or_404(
                CartItem.objects.select_for_update().filter(
                    cart=cart
                ),
                pk=pk,
            )
            cart_item.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CheckoutView(APIView):
    permission_classes = [IsAuthenticated, IsBuyer]

    @transaction.atomic
    def post(self, request):
        try:
            cart = Cart.objects.select_for_update().get(user=request.user)
        except Cart.DoesNotExist as exc:
            raise ValidationError({"detail": "Your cart is empty."}) from exc

        cart_items = list(
            CartItem.objects.select_for_update()
            .filter(cart=cart)
            .select_related("food_item")
        )
        if not cart_items:
            raise ValidationError({"detail": "Your cart is empty."})

        food_item_ids = {item.food_item_id for item in cart_items}
        available_items = {
            food_item.pk: food_item
            for food_item in FoodItem.objects.select_for_update().filter(
                pk__in=food_item_ids,
                is_available=True,
            )
        }
        if available_items.keys() != food_item_ids:
            raise ValidationError(
                {
                    "detail": (
                        "One or more items are no longer available. "
                        "Update your cart before checking out."
                    )
                }
            )

        total = sum(
            (
                available_items[item.food_item_id].price * item.quantity
                for item in cart_items
            ),
            start=Decimal("0.00"),
        )
        order = Order.objects.create(user=request.user, total=total)
        OrderItem.objects.bulk_create(
            [
                OrderItem(
                    order=order,
                    food_item=available_items[item.food_item_id],
                    name=available_items[item.food_item_id].name,
                    unit_price=available_items[item.food_item_id].price,
                    quantity=item.quantity,
                )
                for item in cart_items
            ]
        )
        CartItem.objects.filter(pk__in=[item.pk for item in cart_items]).delete()
        vendor_account = PhoneAccount.objects.filter(
            role=PhoneAccount.Role.VENDOR
        ).select_related("user").first()
        emit_notification(
            request.user,
            Notification.Type.ORDER_CONFIRMED,
            f"Order #{order.pk} confirmed",
            (
                f"We received your pickup order #{order.pk} for "
                f"GHS {order.total}. We will update you when it is accepted."
            ),
            "/#/buyer/orders",
            sms=True,
        )
        if vendor_account:
            emit_notification(
                vendor_account.user,
                Notification.Type.ORDER_NEW,
                f"New order #{order.pk}",
                f"A buyer placed an order totaling GHS {order.total}.",
                "/#/vendor/orders",
            )
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class IsVendor(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and PhoneAccount.objects.filter(
            user=request.user,
            role=PhoneAccount.Role.VENDOR,
        ).exists()


class OrderStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=(
            (Order.Status.ACCEPTED, "Accepted"),
            (Order.Status.PREPARING, "Preparing"),
            (Order.Status.READY, "Ready"),
            (Order.Status.COMPLETED, "Completed"),
            (Order.Status.REJECTED, "Rejected"),
            (Order.Status.CANCELLED, "Cancelled"),
        )
    )


class BuyerOrderListView(APIView):
    permission_classes = [IsAuthenticated, IsBuyer]

    def get(self, request):
        orders = (
            Order.objects.filter(user=request.user)
            .prefetch_related("items")
            .select_related("user")
        )
        return Response(OrderSerializer(orders, many=True).data)


class BuyerOrderDetailView(APIView):
    permission_classes = [IsAuthenticated, IsBuyer]

    def get(self, request, pk):
        order = get_object_or_404(
            Order.objects.prefetch_related("items").select_related("user"),
            pk=pk,
            user=request.user,
        )
        return Response(OrderSerializer(order).data)

    @transaction.atomic
    def post(self, request, pk):
        order = get_object_or_404(
            Order.objects.select_for_update().select_related("user"),
            pk=pk,
            user=request.user,
        )
        if order.status != Order.Status.PENDING:
            raise ValidationError(
                {
                    "detail": "Only pending orders can be cancelled.",
                }
            )
        order.status = Order.Status.CANCELLED
        order.save(update_fields=("status", "updated_at"))
        vendor_account = PhoneAccount.objects.filter(
            role=PhoneAccount.Role.VENDOR
        ).select_related("user").first()
        if vendor_account:
            emit_notification(
                vendor_account.user,
                Notification.Type.ORDER_CANCELLED,
                f"Order #{order.pk} cancelled",
                "A buyer cancelled a pending pickup order.",
                "/#/vendor/orders",
            )
        return Response(OrderSerializer(order).data)


class VendorOrderListView(APIView):
    permission_classes = [IsAuthenticated, IsVendor]

    def get(self, request):
        status_filter = request.query_params.get("status")
        orders = (
            Order.objects.all()
            .prefetch_related("items")
            .select_related("user", "user__phone_account")
        )
        valid_statuses = {choice[0] for choice in Order.Status.choices}
        if status_filter:
            if status_filter not in valid_statuses:
                raise ValidationError(
                    {"status": "Choose a valid order status."}
                )
            orders = orders.filter(status=status_filter)
        return Response(OrderSerializer(orders, many=True).data)


class VendorOrderStatusView(APIView):
    permission_classes = [IsAuthenticated, IsVendor]

    @transaction.atomic
    def patch(self, request, pk):
        input_serializer = OrderStatusSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        order = get_object_or_404(
            Order.objects.select_for_update().select_related("user"),
            pk=pk,
        )
        new_status = input_serializer.validated_data["status"]

        allowed = {
            Order.Status.PENDING: {
                Order.Status.ACCEPTED,
                Order.Status.REJECTED,
                Order.Status.CANCELLED,
            },
            Order.Status.ACCEPTED: {
                Order.Status.PREPARING,
                Order.Status.REJECTED,
                Order.Status.CANCELLED,
            },
            Order.Status.PREPARING: {
                Order.Status.READY,
                Order.Status.CANCELLED,
            },
            Order.Status.READY: {
                Order.Status.COMPLETED,
                Order.Status.CANCELLED,
            },
        }
        if new_status not in allowed.get(order.status, set()):
            raise ValidationError(
                {
                    "status": (
                        f"Cannot change an order from {order.status} "
                        f"to {new_status}."
                    )
                }
            )
        order.status = new_status
        order.save(update_fields=("status", "updated_at"))
        event_by_status = {
            Order.Status.ACCEPTED: Notification.Type.ORDER_ACCEPTED,
            Order.Status.PREPARING: Notification.Type.ORDER_PREPARING,
            Order.Status.READY: Notification.Type.ORDER_READY,
            Order.Status.COMPLETED: Notification.Type.ORDER_COMPLETED,
            Order.Status.REJECTED: Notification.Type.ORDER_REJECTED,
            Order.Status.CANCELLED: Notification.Type.ORDER_CANCELLED,
        }
        message_by_status = {
            Order.Status.ACCEPTED: (
                f"Your pickup order #{order.pk} has been accepted."
            ),
            Order.Status.PREPARING: (
                f"Your pickup order #{order.pk} is being prepared."
            ),
            Order.Status.READY: (
                f"Your pickup order #{order.pk} is ready for collection."
            ),
            Order.Status.COMPLETED: (
                f"Your pickup order #{order.pk} has been collected. Thank you!"
            ),
            Order.Status.REJECTED: (
                f"Your pickup order #{order.pk} was declined."
            ),
            Order.Status.CANCELLED: (
                f"Your pickup order #{order.pk} was cancelled."
            ),
        }
        emit_notification(
            order.user,
            event_by_status[new_status],
            f"Order #{order.pk} {new_status}",
            message_by_status[new_status],
            "/#/buyer/orders",
            sms=True,
        )
        return Response(OrderSerializer(order).data)


class VendorOrderSummaryView(APIView):
    permission_classes = [IsAuthenticated, IsVendor]

    def get(self, request):
        orders = Order.objects.all()
        from django.db.models import Sum

        completed = orders.filter(status=Order.Status.COMPLETED)
        total_sales = completed.aggregate(total=Sum("total"))["total"]
        return Response(
            {
                "new_orders": orders.filter(status=Order.Status.PENDING).count(),
                "pending_orders": orders.filter(
                    status__in=[
                        Order.Status.PENDING,
                        Order.Status.ACCEPTED,
                        Order.Status.PREPARING,
                        Order.Status.READY,
                    ]
                ).count(),
                "completed_orders": completed.count(),
                "total_sales": format(total_sales or Decimal("0.00"), ".2f"),
            }
        )
