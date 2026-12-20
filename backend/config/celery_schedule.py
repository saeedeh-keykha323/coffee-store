from celery.schedules import crontab

CELERY_BEAT_SCHEDULE = {
    "release-expired-reservations": {
        "task": "apps.inventory.tasks.release_expired_safe_reservations",
        "schedule": 60.0,
    }
}
CELERY_BEAT_SCHEDULE["reconcile-unknown-payments"] = {
    "task": "apps.payments.tasks.reconcile_unknown_payments",
    "schedule": 60.0,
}

CELERY_BEAT_SCHEDULE["cleanup-expired-auth-artifacts"] = {
    "task": "apps.accounts.tasks.cleanup_expired_auth_artifacts",
    "schedule": crontab(hour=3, minute=17),
}
