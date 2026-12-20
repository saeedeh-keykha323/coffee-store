from .base import *

DEBUG = False

# Production Nginx overwrites X-Forwarded-For after validating the ingress peer.
REST_FRAMEWORK["NUM_PROXIES"] = 1

# Fail closed on placeholders and development defaults instead of allowing a
# seemingly successful production boot with known sample credentials.
if (
    len(SECRET_KEY) < 50
    or "CHANGE_ME" in SECRET_KEY
    or SECRET_KEY == "unsafe-development-key-change-me"
):
    raise RuntimeError("DJANGO_SECRET_KEY must be a unique, long production secret.")
if (
    not os.getenv("ALLOWED_HOSTS")
    or "*" in ALLOWED_HOSTS
    or not ALLOWED_HOSTS
    or any(not host.strip() for host in ALLOWED_HOSTS)
):
    raise RuntimeError("An explicit ALLOWED_HOSTS allowlist is required.")
if not any(host not in {"localhost", "127.0.0.1", "::1"} for host in ALLOWED_HOSTS):
    raise RuntimeError("ALLOWED_HOSTS must include the public production hostname.")
if any(
    "example.com" in host.lower() or host.lower().endswith(".example")
    for host in ALLOWED_HOSTS
):
    raise RuntimeError("Replace example production hostnames before deployment.")
if not os.getenv("POSTGRES_DB") or not os.getenv("POSTGRES_USER"):
    raise RuntimeError(
        "Explicit production PostgreSQL database and user names are required."
    )
if (
    DATABASES["default"]["PASSWORD"] in ("", "coffee-dev-password")
    or "CHANGE_ME" in DATABASES["default"]["PASSWORD"]
):
    raise RuntimeError("A non-default production PostgreSQL password is required.")
if os.getenv("SMS_ADAPTER") != "disabled" or SMS_ADAPTER_CLASS:
    raise RuntimeError(
        "The approved production SMS provider selection is none; use SMS_ADAPTER=disabled and no custom adapter."
    )
if os.getenv("PAYMENT_ADAPTER") != "disabled" or PAYMENT_GATEWAY_ADAPTER_CLASS:
    raise RuntimeError(
        "The approved production payment gateway selection is none; use PAYMENT_ADAPTER=disabled and no custom adapter."
    )
if (
    not CORS_ALLOWED_ORIGINS
    or "*" in CORS_ALLOWED_ORIGINS
    or any(not origin.startswith("https://") for origin in CORS_ALLOWED_ORIGINS)
):
    raise RuntimeError("Explicit HTTPS CORS origin allowlist required.")
if any("example.com" in origin.lower() for origin in CORS_ALLOWED_ORIGINS):
    raise RuntimeError("Replace example CORS origins before deployment.")
if not CSRF_TRUSTED_ORIGINS or any(
    not origin.startswith("https://") for origin in CSRF_TRUSTED_ORIGINS
):
    raise RuntimeError("Explicit HTTPS CSRF trusted origins are required.")
if any("example.com" in origin.lower() for origin in CSRF_TRUSTED_ORIGINS):
    raise RuntimeError("Replace example CSRF origins before deployment.")
if (
    not FRONTEND_BASE_URL.startswith("https://")
    or "example.com" in FRONTEND_BASE_URL.lower()
):
    raise RuntimeError("Production FRONTEND_BASE_URL must be a real HTTPS origin.")

SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = False
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

AWS_STORAGE_BUCKET_NAME = os.getenv("AWS_STORAGE_BUCKET_NAME")
if not AWS_STORAGE_BUCKET_NAME or "CHANGE_ME" in AWS_STORAGE_BUCKET_NAME:
    raise RuntimeError(
        "A real AWS_STORAGE_BUCKET_NAME is required for production media storage."
    )
AWS_S3_ENDPOINT_URL = os.getenv("AWS_S3_ENDPOINT_URL") or None
AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
AWS_S3_REGION_NAME = os.getenv("AWS_S3_REGION_NAME", "us-east-1")
if (
    not os.getenv("AWS_S3_REGION_NAME")
    or not AWS_S3_REGION_NAME
    or "CHANGE_ME" in AWS_S3_REGION_NAME
):
    raise RuntimeError(
        "A valid AWS_S3_REGION_NAME is required for production media storage."
    )
if bool(AWS_ACCESS_KEY_ID) != bool(AWS_SECRET_ACCESS_KEY):
    raise RuntimeError(
        "Configure both S3 access key and secret, or use an instance role for both."
    )
if AWS_S3_ENDPOINT_URL and not AWS_S3_ENDPOINT_URL.startswith("https://"):
    raise RuntimeError("Production S3-compatible endpoint must use HTTPS.")
AWS_S3_ADDRESSING_STYLE = os.getenv("AWS_S3_ADDRESSING_STYLE", "path")
AWS_DEFAULT_ACL = None
AWS_S3_FILE_OVERWRITE = False
AWS_QUERYSTRING_AUTH = True
STORAGES = {
    "default": {"BACKEND": "storages.backends.s3.S3Storage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
    },
}

if os.getenv("POSTGRES_SSLMODE"):
    DATABASES["default"]["OPTIONS"] = {"sslmode": os.environ["POSTGRES_SSLMODE"]}
