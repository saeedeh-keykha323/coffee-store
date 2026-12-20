import logging

logger = logging.getLogger(__name__)


def enqueue_reconciliation_safely():
    """Best-effort immediate dispatch; the database-backed Beat scan is fallback."""
    try:
        from apps.payments.tasks import reconcile_unknown_payments

        reconcile_unknown_payments.delay()
        return True
    except Exception:
        logger.warning(
            "Immediate payment reconciliation enqueue failed; periodic database scan will retry."
        )
        return False
