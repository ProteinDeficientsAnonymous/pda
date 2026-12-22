import base64
import os
from datetime import date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR.parent / ".env")

IS_PRODUCTION = os.environ.get("RAILWAY_ENVIRONMENT") is not None

SECRET_KEY = os.environ.get("SECRET_KEY")
if not SECRET_KEY:
    if IS_PRODUCTION:
        raise ValueError("SECRET_KEY must be set in production")
    SECRET_KEY = "django-insecure-development-key-only"

DEBUG = os.environ.get("DEBUG", "False") == "True"

ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "").split(",")
if IS_PRODUCTION:
    # Host header Railway sends on deploy healthchecks
    ALLOWED_HOSTS.append("healthcheck.railway.app")

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "ninja_jwt",
    "users",
    "community",
    "notifications",
    "audit",
    "mcp_gateway",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "config.middleware.RequestLoggingMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

AUTH_USER_MODEL = "users.User"

# Django only passes psycopg's pool `check` when CONN_HEALTH_CHECKS is on; without it a
# connection killed by a Postgres restart is handed to a request and 500s (#2813).
DATABASES = {
    "default": dj_database_url.config(default="sqlite:///db.sqlite3", conn_health_checks=True)
}

# ASGI runs each request on a fresh thread, so CONN_MAX_AGE never reuses a connection; pool instead.
if DATABASES["default"]["ENGINE"] == "django.db.backends.postgresql":
    DATABASES["default"].setdefault("OPTIONS", {})["pool"] = {
        "min_size": 2,
        "max_size": int(os.environ.get("PDA_DB_POOL_MAX_SIZE", "10")),
    }

# "ratelimit" is DB-backed so rate limits/cooldowns survive worker recycling; "default" stays in-process.
# Signed B2 URLs use the same table (keys start with media_url:) so gunicorn workers share one signature.
CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
    "ratelimit": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "django_cache",
        # Django default is 300. ~80 B2 objects today + short-lived rl: keys;
        # 2k is ~10× photos plus rate-limit room before a cull.
        "OPTIONS": {"MAX_ENTRIES": 2_000},
    },
}

JWT_MIN_KEY_BYTES = 32
_jwt_key_env = os.environ.get("JWT_SIGNING_KEY", "")
if _jwt_key_env and len(_jwt_key_env.encode()) < JWT_MIN_KEY_BYTES:
    raise ValueError(f"JWT_SIGNING_KEY must be at least {JWT_MIN_KEY_BYTES} bytes for HS256")
JWT_SIGNING_KEY = _jwt_key_env or SECRET_KEY
# Tokens signed with SECRET_KEY before JWT_SIGNING_KEY was set keep verifying until they expire.
JWT_LEGACY_VERIFYING_KEY = SECRET_KEY if JWT_SIGNING_KEY != SECRET_KEY else None

NINJA_JWT = {
    "SIGNING_KEY": JWT_SIGNING_KEY,
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=30),
    "AUTH_HEADER_TYPES": ("Bearer",),
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

STORAGES: dict[str, dict[str, object]] = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

if IS_PRODUCTION:
    STORAGES["staticfiles"] = {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    }

# Backblaze B2 object storage (S3-compatible) for user-uploaded media.
# When B2_KEY_ID is set, media files go to B2 instead of local disk.
if os.environ.get("B2_KEY_ID"):
    STORAGES["default"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "access_key": os.environ["B2_KEY_ID"],
            "secret_key": os.environ["B2_APPLICATION_KEY"],
            "bucket_name": os.environ["B2_BUCKET_NAME"],
            "endpoint_url": os.environ["B2_ENDPOINT_URL"],
            "region_name": os.environ.get("B2_REGION", "us-west-004"),
            # 7d: covers cached API payloads / OG scrapers without minting forever.
            "querystring_expire": 60 * 60 * 24 * 7,
        },
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# HTTPS / security headers
if IS_PRODUCTION:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

# CORS
if IS_PRODUCTION:
    _cors_env = os.environ.get("CORS_ALLOWED_ORIGINS", "")
    CORS_ALLOWED_ORIGINS = _cors_env.split(",") if _cors_env else []
else:
    CORS_ALLOWED_ORIGINS = ["http://localhost:3000", "http://0.0.0.0:3000"]

# httpOnly refresh cookie is sent cross-origin in dev (React :3000 → Django :8000).
# Required so the browser includes the cookie in fetch/axios withCredentials requests.
CORS_ALLOW_CREDENTIALS = True

# Email
VETTING_EMAIL = os.environ.get("VETTING_EMAIL", "")

# Event photo library search — animated gifs (Giphy) + still photos (Pexels)
GIPHY_API_KEY = os.environ.get("GIPHY_API_KEY", "")
PEXELS_API_KEY = os.environ.get("PEXELS_API_KEY", "")

# Logging
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {"()": "config.logging_config.JsonFormatter"},
        "simple": {"format": "%(levelname)s %(name)s %(message)s"},
    },
    "filters": {
        "sensitive": {"()": "config.logging_config.SensitiveDataFilter"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json" if IS_PRODUCTION else "simple",
            "filters": ["sensitive"],
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "WARNING" if IS_PRODUCTION else "DEBUG",
    },
    "loggers": {
        "pda": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "pda.audit": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "django.request": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
    },
}

GITHUB_APP_ID = os.environ.get("GITHUB_APP_ID", "")
GITHUB_APP_INSTALLATION_ID = os.environ.get("GITHUB_APP_INSTALLATION_ID", "")
_github_app_private_key_b64 = os.environ.get("GITHUB_APP_PRIVATE_KEY", "")
GITHUB_APP_PRIVATE_KEY = (
    base64.b64decode(_github_app_private_key_b64).decode() if _github_app_private_key_b64 else ""
)
GITHUB_REPO = os.environ.get("GITHUB_REPO", "")

_default_mailer: dict[str, object] = {
    "BACKEND": "django.core.mail.backends.console.EmailBackend",
}
if IS_PRODUCTION and os.environ.get("EMAIL_HOST"):
    _default_mailer = {
        "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "OPTIONS": {
            "host": os.environ["EMAIL_HOST"],
            "username": os.environ.get("EMAIL_HOST_USER", ""),
            "password": os.environ.get("EMAIL_HOST_PASSWORD", ""),
            "port": 587,
            "use_tls": True,
        },
    }
    DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "")

MAILERS = {"default": _default_mailer}

RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")
RESEND_FROM_EMAIL = os.environ.get("RESEND_FROM_EMAIL", "")

if IS_PRODUCTION and RESEND_API_KEY and not RESEND_FROM_EMAIL:
    raise ValueError("RESEND_FROM_EMAIL must be set when RESEND_API_KEY is configured")

BREVO_API_KEY = os.environ.get("BREVO_API_KEY", "")
BREVO_FROM_EMAIL = os.environ.get("BREVO_FROM_EMAIL", "")
BREVO_FROM_NAME = os.environ.get("BREVO_FROM_NAME", "pda")

if IS_PRODUCTION and BREVO_API_KEY and not BREVO_FROM_EMAIL:
    raise ValueError("BREVO_FROM_EMAIL must be set when BREVO_API_KEY is configured")

# Public app origin: magic-login links and the MCP OAuth issuer/resource base.
# In production, set to the public app URL (e.g. https://pda.example.com).
# In dev/test, defaults to localhost:3000.
FRONTEND_BASE_URL = os.environ.get("FRONTEND_BASE_URL") or "http://localhost:3000"

# Floor for the attendance-reminder clock — no one's anchor predates this date.
# Movable until the program announcement date is final (see attendance-analytics-design.md).
ATTENDANCE_CLOCK_FLOOR = date(2026, 8, 1)

# Wall-clock tz for local-day math and email times; TIME_ZONE stays UTC.
COMMUNITY_TZ = ZoneInfo("America/New_York")
