from .base import *

DEBUG = True
ALLOWED_HOSTS = ["*"]
REFRESH_COOKIE_SECURE = False
SMS_ADAPTER = os.getenv("SMS_ADAPTER", "console")
PAYMENT_ADAPTER = os.getenv("PAYMENT_ADAPTER", "fake")
