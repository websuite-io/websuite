"""Settings for the websuite frontend.

Derived from the upstream ``lac.settings`` so that not a single upstream file
has to be modified.  ``manage.py`` and ``lac/wsgi.py`` both use
``os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'lac.settings')``, so an
exported value wins:

    export DJANGO_SETTINGS_MODULE=websuite.settings

Removing that line restores the untouched upstream application.
"""

from lac.settings import *  # noqa: F401,F403

INSTALLED_APPS = list(INSTALLED_APPS) + [  # noqa: F405
    "websuite.apps.WebsuiteConfig",
    "websuite.api.apps.WebsuiteApiConfig",
]

ROOT_URLCONF = "websuite.urls"

# Upstream's ApiKeyAuthentication raises when the API-Key header is merely
# absent, which makes DRF abort every anonymous request -- including AllowAny
# views and the OpenAPI schema.  OptionalApiKeyAuthentication returns None
# instead.  See websuite/api/authentication.py.
REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
        "websuite.api.authentication.OptionalApiKeyAuthentication",
    ],
}
