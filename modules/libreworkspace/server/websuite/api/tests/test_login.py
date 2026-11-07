from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django_otp.plugins.otp_totp.models import TOTPDevice

from lac.utils.cache import clear_cache_key

LOCAL_AUTH = dict(
    AUTH_LDAP_ENABLED=False,
    AUTHENTICATION_BACKENDS=["django.contrib.auth.backends.ModelBackend"],
)

PASSWORD = "pw-for-tests"


@override_settings(**LOCAL_AUTH)
class LoginTests(TestCase):
    def setUp(self):
        # The ban list lives in the process cache and leaks between tests.
        clear_cache_key("login_tries")
        clear_cache_key("banned_ips")
        cache.clear()
        self.user = get_user_model().objects.create_superuser(
            username="Administrator", password=PASSWORD
        )

    def _login(self, password=PASSWORD, username="Administrator"):
        return self.client.post(
            "/api/v2/auth/login/",
            {"username": username, "password": password},
            content_type="application/json",
        )

    def test_successful_login_starts_a_session(self):
        response = self._login()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")
        self.assertTrue(self.client.get("/api/v2/auth/session/").json()["authenticated"])

    def test_wrong_password_is_rejected(self):
        response = self._login(password="falsch")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "invalid_credentials")
        self.assertFalse(self.client.get("/api/v2/auth/session/").json()["authenticated"])

    def test_repeated_failures_trigger_the_shared_ip_ban(self):
        """The limiter is idm.views' own, not a copy -- so a ban raised here also
        blocks the old portal's login page for the same IP."""
        for _ in range(6):
            self._login(password="falsch")

        response = self._login(password="falsch")

        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()["error"]["code"], "rate_limited")

        # And a correct password does not get through the ban either.
        self.assertEqual(self._login().status_code, 429)

    def test_logout_ends_the_session(self):
        self._login()
        self.assertEqual(self.client.post("/api/v2/auth/logout/").status_code, 204)
        self.assertFalse(self.client.get("/api/v2/auth/session/").json()["authenticated"])

    def test_logout_requires_a_session(self):
        self.assertEqual(self.client.post("/api/v2/auth/logout/").status_code, 403)


@override_settings(**LOCAL_AUTH)
class TotpChallengeTests(TestCase):
    def setUp(self):
        clear_cache_key("login_tries")
        clear_cache_key("banned_ips")
        cache.clear()

        self.user = get_user_model().objects.create_superuser(
            username="Administrator", password=PASSWORD
        )
        self.device = TOTPDevice.objects.create(user=self.user, name="Handy", confirmed=True)

        self.other = get_user_model().objects.create_user(username="max", password=PASSWORD)
        self.other_device = TOTPDevice.objects.create(user=self.other, name="Fremd", confirmed=True)

    def _start(self):
        return self.client.post(
            "/api/v2/auth/login/",
            {"username": "Administrator", "password": PASSWORD},
            content_type="application/json",
        )

    def _totp(self, device_id, code):
        return self.client.post(
            "/api/v2/auth/login/totp/",
            {"device_id": device_id, "code": code},
            content_type="application/json",
        )

    def test_password_alone_does_not_log_in(self):
        response = self._start()

        self.assertEqual(response.json()["status"], "2fa_required")
        self.assertEqual(response.json()["totp_devices"], [{"id": self.device.id, "name": "Handy"}])
        self.assertFalse(self.client.get("/api/v2/auth/session/").json()["authenticated"])

    def test_valid_code_completes_the_login(self):
        self._start()

        import time

        from django_otp.oath import TOTP

        totp = TOTP(self.device.bin_key, self.device.step, self.device.t0, self.device.digits)
        totp.time = time.time()

        response = self._totp(self.device.id, totp.token())

        self.assertEqual(response.status_code, 200)
        self.assertTrue(self.client.get("/api/v2/auth/session/").json()["authenticated"])

    def test_wrong_code_is_rejected(self):
        self._start()
        response = self._totp(self.device.id, "000000")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "invalid_totp")
        self.assertFalse(self.client.get("/api/v2/auth/session/").json()["authenticated"])

    def test_a_foreign_device_id_cannot_complete_the_login(self):
        """Upstream (idm/views.py:171) loads the device with
        TOTPDevice.objects.get(id=...) without binding it to pending_user_id,
        so anyone at this step could authenticate with their own device."""
        import time

        from django_otp.oath import TOTP

        self._start()

        totp = TOTP(
            self.other_device.bin_key,
            self.other_device.step,
            self.other_device.t0,
            self.other_device.digits,
        )
        totp.time = time.time()

        response = self._totp(self.other_device.id, totp.token())

        self.assertEqual(response.status_code, 400)
        self.assertFalse(self.client.get("/api/v2/auth/session/").json()["authenticated"])

    def test_totp_without_a_pending_login_is_refused(self):
        self.assertEqual(self._totp(self.device.id, "000000").status_code, 409)


@override_settings(**LOCAL_AUTH, INITIAL_ADMIN_PASSWORD_WITHOUT_LDAP="Aus-dem-Assistenten-1")
class FirstLoginAfterSetupTests(TestCase):
    """Without LDAP the local Administrator does not exist after the installation;
    the old dashboard used to create it on first visit (found in the v0.6 acceptance test)."""

    def setUp(self):
        clear_cache_key("login_tries")
        clear_cache_key("banned_ips")
        cache.clear()

    def _login(self):
        return self.client.post(
            "/api/v2/auth/login/",
            {"username": "Administrator", "password": "Aus-dem-Assistenten-1"},
            content_type="application/json",
        )

    @override_settings(LINUX_ARBEITSPLATZ_CONFIGURED=True)
    def test_administrator_is_created_with_the_setup_password(self):
        self.assertEqual(self._login().status_code, 200)
        self.assertTrue(get_user_model().objects.get(username="Administrator").is_superuser)

    @override_settings(LINUX_ARBEITSPLATZ_CONFIGURED=False)
    def test_no_account_before_setup_has_finished(self):
        self.assertEqual(self._login().status_code, 400)
        self.assertFalse(get_user_model().objects.exists())
