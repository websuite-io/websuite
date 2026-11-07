from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase, override_settings
from rest_framework.exceptions import AuthenticationFailed

from websuite.api.authentication import OptionalApiKeyAuthentication


class OptionalApiKeyAuthenticationTests(TestCase):
    """Upstream raises when the API-Key header is absent, which aborts every
    anonymous DRF request. The subclass must return None instead."""

    def setUp(self):
        self.factory = RequestFactory()
        self.auth = OptionalApiKeyAuthentication()

    def test_returns_none_without_header(self):
        request = self.factory.get("/api/v2/auth/session/")
        self.assertIsNone(self.auth.authenticate(request))

    def test_still_rejects_an_invalid_key(self):
        request = self.factory.get("/api/v2/auth/session/", HTTP_API_KEY="nope")
        with self.assertRaises(AuthenticationFailed):
            self.auth.authenticate(request)


@override_settings(AUTH_LDAP_ENABLED=False,
                   AUTHENTICATION_BACKENDS=["django.contrib.auth.backends.ModelBackend"])
class SessionEndpointTests(TestCase):
    def test_anonymous_session_is_reachable(self):
        """The end-to-end proof that the authentication fix works."""
        response = self.client.get("/api/v2/auth/session/")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["authenticated"])
        self.assertIsNone(response.json()["user"])

    def test_csrf_endpoint_sets_the_cookie(self):
        response = self.client.get("/api/v2/auth/csrf/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["csrfToken"])
        self.assertIn("csrftoken", response.cookies)

    def test_authenticated_session_reports_user_and_permissions(self):
        get_user_model().objects.create_superuser(
            username="Administrator", password="secret-for-tests"
        )
        self.client.login(username="Administrator", password="secret-for-tests")

        payload = self.client.get("/api/v2/auth/session/").json()

        self.assertTrue(payload["authenticated"])
        self.assertEqual(payload["user"]["username"], "Administrator")
        self.assertTrue(payload["permissions"]["system_admin"])

    def test_old_portal_login_page_still_renders(self):
        """The hard requirement: the old UI must keep working."""
        self.assertEqual(self.client.get("/idm/login").status_code, 200)
