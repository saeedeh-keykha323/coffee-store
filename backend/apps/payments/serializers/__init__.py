from rest_framework import serializers


class PaymentInitiateSerializer(serializers.Serializer):
    order_number = serializers.CharField(max_length=24, trim_whitespace=True)
    idempotency_key = serializers.CharField(
        max_length=100, required=False, allow_blank=False, trim_whitespace=True
    )


class PaymentCallbackSerializer(serializers.Serializer):
    reference = serializers.CharField(max_length=160, trim_whitespace=True)
    event_id = serializers.CharField(max_length=160, trim_whitespace=True)


class DevelopmentPaymentCompleteSerializer(serializers.Serializer):
    attempt_id = serializers.IntegerField(min_value=1)
    outcome = serializers.ChoiceField(choices=("success", "failure", "unknown"))
