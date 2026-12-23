from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User

from .models import OTPChallenge, PhoneAccount


class PhoneAccountInline(admin.StackedInline):
    model = PhoneAccount
    can_delete = False
    extra = 1
    max_num = 1


class EateryUserAdmin(UserAdmin):
    inlines = [PhoneAccountInline]


admin.site.unregister(User)
admin.site.register(User, EateryUserAdmin)


@admin.register(OTPChallenge)
class OTPChallengeAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "created_at", "expires_at", "failed_attempts")
    readonly_fields = (
        "phone_digest",
        "user",
        "code_hash",
        "created_at",
        "expires_at",
        "last_requested_at",
        "window_started_at",
        "requests_in_window",
        "failed_attempts",
    )

    def has_add_permission(self, _request):
        return False

    def has_change_permission(self, _request, _obj=None):
        return False
