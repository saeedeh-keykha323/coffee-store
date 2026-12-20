from dataclasses import dataclass

from django.conf import settings
from django.utils.module_loading import import_string


class GatewayUnavailable(Exception):
    pass


class GatewayOutcomeUnknown(Exception):
    def __init__(self, message="Gateway initiation outcome is unknown.", reference=""):
        super().__init__(message)
        self.reference = reference


@dataclass
class InitiationResult:
    reference: str
    redirect_url: str


class DisabledGateway:
    def authenticate_callback(self, payload, headers):
        return False

    def initiate(self, attempt):
        raise GatewayUnavailable("Payment gateway is not configured.")

    def verify(self, reference, amount_rial):
        return "unknown"

    def lookup(self, reference, amount_rial, idempotency_key=None):
        return "unknown"


class FakeDevelopmentGateway:
    def authenticate_callback(self, payload, headers):
        return False

    def initiate(self, attempt):
        if not settings.DEBUG:
            raise GatewayUnavailable("Fake gateway is development-only.")
        base = getattr(settings, "FRONTEND_BASE_URL", "http://localhost:5173").rstrip(
            "/"
        )
        return InitiationResult(
            reference=f"DEV-{attempt.pk}",
            redirect_url=f"{base}/dev-payment/{attempt.pk}",
        )

    def verify(self, reference, amount_rial):
        if not settings.DEBUG:
            return "unknown"
        return "success" if reference.startswith("DEV-") else "failure"


def gateway():
    adapter_path = getattr(settings, "PAYMENT_GATEWAY_ADAPTER_CLASS", "")
    if adapter_path:
        return import_string(adapter_path)()
    return (
        FakeDevelopmentGateway()
        if settings.PAYMENT_ADAPTER == "fake" and settings.DEBUG
        else DisabledGateway()
    )


def lookup_payment(attempt):
    """Server-to-server lookup; adapters receive reference and stable idempotency key."""
    adapter = gateway()
    lookup = getattr(adapter, "lookup", None)
    if lookup is None:
        return "unknown"
    return lookup(
        attempt.gateway_reference,
        attempt.amount_rial,
        idempotency_key=attempt.idempotency_key,
    )
