"""Machine-readable error envelope.

The SPA keys off ``code`` and translates it from its own catalogue; ``detail``
is only a fallback for codes the frontend does not know yet.  That is what keeps
the ~890 gettext strings living in Django view code out of the new UI.
"""

from rest_framework.response import Response

INVALID_CREDENTIALS = "invalid_credentials"
INVALID_TOTP = "invalid_totp"
NOT_AUTHENTICATED = "not_authenticated"
RATE_LIMITED = "rate_limited"
VALIDATION_FAILED = "validation_failed"

# First-time setup
ALREADY_CONFIGURED = "already_configured"
ALREADY_STARTED = "already_started"
CODE_INVALID = "code_invalid"
CODE_REQUIRED = "code_required"


def error_response(code, detail=None, fields=None, status=400):
    payload = {"error": {"code": code}}
    if detail is not None:
        payload["error"]["detail"] = detail
    if fields:
        payload["error"]["fields"] = fields
    return Response(payload, status=status)
