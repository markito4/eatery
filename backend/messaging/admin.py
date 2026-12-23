from django.contrib import admin

from .models import Conversation, Message


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    readonly_fields = ("sender", "body", "created_at", "read_at")


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("id", "buyer", "vendor", "updated_at")
    search_fields = ("buyer__username", "vendor__username")
    readonly_fields = ("buyer", "vendor", "created_at", "updated_at")
    inlines = [MessageInline]

    def has_add_permission(self, _request):
        return False
