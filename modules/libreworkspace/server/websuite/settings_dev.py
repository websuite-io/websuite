"""Development settings for the websuite frontend.

    export DJANGO_SETTINGS_MODULE=websuite.settings_dev

The websuite gets its own hostname locally (``websuite.localhost``) so that the
development setup reproduces production's separate sessions.  Without it,
``localhost:5273`` and ``localhost:8273`` would share cookies -- ports do not
count for cookie scoping -- and you would be testing behaviour that does not
exist on the server.
"""

from websuite.settings import *  # noqa: F401,F403

DEBUG = True

# lac/settings.py sets both of these to True unconditionally.  Chrome and
# Firefox accept Secure cookies on http://localhost, Safari does not.
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False

_DEV_HOSTS = ["websuite.localhost", "localhost", "127.0.0.1"]
ALLOWED_HOSTS = list(ALLOWED_HOSTS) + [  # noqa: F405
    h for h in _DEV_HOSTS if h not in ALLOWED_HOSTS  # noqa: F405
]

CSRF_TRUSTED_ORIGINS = list(CSRF_TRUSTED_ORIGINS) + [  # noqa: F405
    "http://websuite.localhost:5273",
    "http://websuite.localhost:8273",
    "http://localhost:5273",
    "http://localhost:8273",
    "http://127.0.0.1:8273",
]
