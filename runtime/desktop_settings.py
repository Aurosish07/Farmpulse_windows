import os
from pathlib import Path

DATA = Path(os.environ["FARM_HOME"]).resolve()
DEBUG = False
ALLOWED_HOSTS = ["127.0.0.1"]
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOW_CREDENTIALS = False
ROOT_URLCONF = "desktop_urls"
DATABASES = {"default": {
    "ENGINE": "django.db.backends.sqlite3",
    "NAME": DATA / "farm.sqlite3",
    "OPTIONS": {"timeout": 15, "transaction_mode": "IMMEDIATE"},
    "ATOMIC_REQUESTS": True,
}}
MEDIA_ROOT = DATA / "media"
MEDIA_URL = "/media/"
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
}
