from django.urls import path

from .views import (
    BuyerOrderDetailView,
    BuyerOrderListView,
    CartItemDetailView,
    CartItemsView,
    CartView,
    CheckoutView,
    VendorOrderListView,
    VendorOrderStatusView,
    VendorOrderSummaryView,
)

urlpatterns = [
    path("cart/", CartView.as_view(), name="cart"),
    path("cart/items/", CartItemsView.as_view(), name="cart-items"),
    path("cart/items/<int:pk>/", CartItemDetailView.as_view(), name="cart-item"),
    path("orders/checkout/", CheckoutView.as_view(), name="checkout"),
    path("orders/my/", BuyerOrderListView.as_view(), name="my-orders"),
    path("orders/my/<int:pk>/", BuyerOrderDetailView.as_view(), name="my-order"),
    path("orders/vendor/", VendorOrderListView.as_view(), name="vendor-orders"),
    path(
        "orders/vendor/summary/",
        VendorOrderSummaryView.as_view(),
        name="vendor-order-summary",
    ),
    path(
        "orders/vendor/<int:pk>/status/",
        VendorOrderStatusView.as_view(),
        name="vendor-order-status",
    ),
]
