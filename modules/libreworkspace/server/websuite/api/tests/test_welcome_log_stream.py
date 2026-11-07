"""The old installer's journal stream must not be open to anyone (roadmap v0.6)."""

import os
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

LOCAL_AUTH = dict(
    AUTH_LDAP_ENABLED=False,
    AUTHENTICATION_BACKENDS=["django.contrib.auth.backends.ModelBackend"],
)
URL = "/welcome/log-stream"


@override_settings(**LOCAL_AUTH)
class LogStreamTests(TestCase):
    def test_empty_passwords_no_longer_match(self):
        """After a restart ADMIN_PASSWORD is unset and the session has none either."""
        with patch.dict(os.environ, {"LINUX_ARBEITSPLATZ_CONFIGURED": "False"}, clear=False):
            os.environ.pop("ADMIN_PASSWORD", None)
            response = self.client.get(URL)

        self.assertEqual(response.status_code, 401)

    def test_closed_after_setup_even_with_the_password(self):
        session = self.client.session
        session["password"] = "Sicher-2026!"
        session.save()
        with patch.dict(os.environ, {"LINUX_ARBEITSPLATZ_CONFIGURED": "True", "ADMIN_PASSWORD": "Sicher-2026!"}):
            response = self.client.get(URL)

        self.assertEqual(response.status_code, 401)

    def test_a_superuser_may_read_it(self):
        get_user_model().objects.create_superuser(username="Administrator", password="pw-for-tests")
        self.client.login(username="Administrator", password="pw-for-tests")
        with patch.dict(os.environ, {"LINUX_ARBEITSPLATZ_CONFIGURED": "True"}), \
                patch("welcome.views.subprocess.Popen") as popen:
            popen.return_value.stdout.readline.return_value = ""
            response = self.client.get(URL)

        self.assertEqual(response.status_code, 200)
