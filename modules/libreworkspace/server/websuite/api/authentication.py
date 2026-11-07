"""Authentication for the websuite API.

Upstream's ``idm.api_authentication.ApiKeyAuthentication.authenticate()`` raises
``AuthenticationFailed('Invalid API key')`` when the ``API-Key`` header is simply
absent, instead of returning ``None``.  DRF aborts the entire request as soon as
one authenticator raises, so every anonymous request fails -- including views
with ``permissions.AllowAny`` and the drf-spectacular schema endpoint.

That also makes an anonymous ``POST /api/v2/auth/login/`` impossible, since the
caller is by definition not authenticated yet.

This subclass returns ``None`` when the header is missing, which is what DRF
expects from an authenticator that does not apply, and defers to upstream when a
key is actually present.
"""

from drf_spectacular.extensions import OpenApiAuthenticationExtension

from idm.api_authentication import ApiKeyAuthentication


class OptionalApiKeyAuthentication(ApiKeyAuthentication):
    def authenticate(self, request):
        if not request.META.get("HTTP_API_KEY"):
            return None
        return super().authenticate(request)


class OptionalApiKeyScheme(OpenApiAuthenticationExtension):
    """Teach drf-spectacular about the API-Key header.

    Without this every view carrying this authenticator emits a
    "could not resolve authenticator" warning and the security scheme is
    missing from the generated schema.
    """

    target_class = "websuite.api.authentication.OptionalApiKeyAuthentication"
    name = "ApiKeyAuth"

    def get_security_definition(self, auto_schema):
        return {"type": "apiKey", "in": "header", "name": "API-Key"}
