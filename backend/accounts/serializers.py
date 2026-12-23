from rest_framework import serializers

from .phone_numbers import normalize_phone_number


class PhoneNumberSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=20)

    def validate_phone_number(self, value):
        return normalize_phone_number(value)


class OTPVerifySerializer(PhoneNumberSerializer):
    code = serializers.RegexField(r"^[0-9]{6}$")


class SMSOrderPreferenceSerializer(serializers.Serializer):
    sms_order_updates_enabled = serializers.BooleanField()
