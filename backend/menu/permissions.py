from rest_framework.permissions import SAFE_METHODS, BasePermission

from accounts.models import PhoneAccount


class VendorOrReadOnly(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return (
            request.user.is_authenticated
            and PhoneAccount.objects.filter(
                user=request.user,
                role=PhoneAccount.Role.VENDOR,
            ).exists()
        )
