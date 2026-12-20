import logging

from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.inventory.services.stock import InsufficientStock
from apps.orders.models import Order
from apps.payments.models import PaymentAttempt
from apps.payments.serializers import (
    DevelopmentPaymentCompleteSerializer,
    PaymentCallbackSerializer,
    PaymentInitiateSerializer,
)
from apps.payments.services.gateway import GatewayUnavailable, gateway
from apps.payments.services.payments import (
    PaymentRuleError,
    apply_verified_result,
    initiate_payment,
)

logger = logging.getLogger(__name__)


class PaymentInitiateView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "payment_initiate"

    def post(self, request):
        serializer = PaymentInitiateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        key = request.headers.get("Idempotency-Key") or serializer.validated_data.get(
            "idempotency_key"
        )
        if not key:
            return Response(
                {
                    "error": {
                        "code": "idempotency_required",
                        "message": "Idempotency-Key required.",
                    }
                },
                status=400,
            )
        try:
            order = Order.objects.get(
                order_number=serializer.validated_data["order_number"],
                user=request.user,
            )
            attempt, url = initiate_payment(
                order=order, user=request.user, idempotency_key=key
            )
        except Order.DoesNotExist:
            return Response(
                {"error": {"code": "not_found", "message": "سفارش یافت نشد."}},
                status=404,
            )
        except (PaymentRuleError, InsufficientStock) as exc:
            return Response(
                {"error": {"code": "payment_rule", "message": str(exc)}}, status=409
            )
        except GatewayUnavailable as exc:
            return Response(
                {"error": {"code": "payment_unavailable", "message": str(exc)}},
                status=503,
            )
        return Response(
            {"attempt_id": attempt.pk, "status": attempt.status, "redirect_url": url}
        )


class PaymentCallbackView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "payment_callback"

    def post(self, request):
        # Authenticate the provider before looking up a reference, preventing
        # unauthenticated callers from probing valid gateway references.
        serializer = PaymentCallbackSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    "error": {
                        "code": "invalid_callback",
                        "message": "درخواست نامعتبر است.",
                    }
                },
                status=400,
            )
        reference = serializer.validated_data["reference"]
        event_id = serializer.validated_data["event_id"]

        try:
            adapter = gateway()
        except Exception:
            logger.error("Payment gateway adapter could not be initialized.")
            return Response(
                {
                    "error": {
                        "code": "payment_unavailable",
                        "message": "درگاه پرداخت در دسترس نیست.",
                    }
                },
                status=503,
            )

        authenticate_callback = getattr(adapter, "authenticate_callback", None)
        try:
            authenticated = bool(
                callable(authenticate_callback)
                and authenticate_callback(request.data, request.headers)
            )
        except Exception:
            logger.warning(
                "Payment callback authentication adapter failed; callback rejected."
            )
            authenticated = False
        if not authenticated:
            return Response(
                {
                    "error": {
                        "code": "unauthenticated_callback",
                        "message": "درخواست درگاه تأیید نشد.",
                    }
                },
                status=403,
            )

        try:
            attempt = PaymentAttempt.objects.get(gateway_reference=reference)
        except PaymentAttempt.DoesNotExist:
            return Response(
                {
                    "error": {
                        "code": "invalid_callback",
                        "message": "درخواست نامعتبر است.",
                    }
                },
                status=400,
            )

        try:
            result = adapter.verify(reference, attempt.amount_rial)
        except Exception:
            # Verification transport errors are UNKNOWN, never a failure.
            logger.warning(
                "Payment server-side verification failed for attempt_id=%s; reconciliation required.",
                attempt.pk,
            )
            result = "unknown"

        try:
            attempt = apply_verified_result(
                attempt_id=attempt.pk,
                event_key=event_id,
                reference=reference,
                result=result,
                payload=request.data,
            )
        except PaymentRuleError as exc:
            return Response(
                {"error": {"code": "callback_conflict", "message": str(exc)}},
                status=409,
            )

        if attempt.status == PaymentAttempt.Status.RECONCILE:
            from apps.payments.services.reconciliation import (
                enqueue_reconciliation_safely,
            )

            enqueue_reconciliation_safely()
        return Response({"status": attempt.status})


class DevelopmentPaymentCompleteView(APIView):
    """Local-only payment simulator. Never installed in Production URLconf."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        from django.conf import settings

        if not settings.DEBUG:
            return Response(
                {"error": {"code": "not_available", "message": "Not available."}},
                status=404,
            )
        serializer = DevelopmentPaymentCompleteSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    "error": {
                        "code": "invalid_development_payment",
                        "message": "درخواست پرداخت آزمایشی معتبر نیست.",
                    }
                },
                status=400,
            )
        try:
            attempt = PaymentAttempt.objects.select_related("order").get(
                pk=serializer.validated_data["attempt_id"], order__user=request.user
            )
            outcome = serializer.validated_data["outcome"]
            if not attempt.gateway_reference.startswith("DEV-"):
                raise ValueError("Not a development payment.")
            event_key = f"dev-{attempt.pk}-{outcome}"
            try:
                attempt = apply_verified_result(
                    attempt_id=attempt.pk,
                    event_key=event_key,
                    reference=attempt.gateway_reference,
                    result=outcome,
                    payload={"source": "development_simulator", "outcome": outcome},
                )
            except PaymentRuleError as exc:
                return Response(
                    {"error": {"code": "payment_event_conflict", "message": str(exc)}},
                    status=409,
                )
            if attempt.status == PaymentAttempt.Status.RECONCILE:
                from apps.payments.services.reconciliation import (
                    enqueue_reconciliation_safely,
                )

                enqueue_reconciliation_safely()
            return Response({"status": attempt.status})
        except (PaymentAttempt.DoesNotExist, ValueError, TypeError) as exc:
            return Response(
                {"error": {"code": "invalid_development_payment", "message": str(exc)}},
                status=400,
            )
