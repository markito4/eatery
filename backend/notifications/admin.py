from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "user",
        "notification_type",
        "created_at",
        "read_at",
    )
    list_filter = ("notification_type", "created_at")
    search_fields = ("title", "body", "user__username")
    readonly_fields = (
        "user",
        "notification_type",
        "title",
        "body",
        "link",
        "created_at",
        "read_at",
    )
