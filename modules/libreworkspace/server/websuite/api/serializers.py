from rest_framework import serializers


class DashboardEntryCreateSerializer(serializers.Serializer):
    """Stufe 1 of planung/portal.md: name, URL and image for a link tile."""

    title = serializers.CharField(max_length=100)
    link = serializers.CharField(max_length=1000)
    description = serializers.CharField(
        max_length=1000, required=False, allow_blank=True, default=""
    )
    icon_url = serializers.CharField(
        max_length=1000, required=False, allow_blank=True, default=""
    )
    order = serializers.IntegerField(required=False, default=10)
    groups = serializers.CharField(
        max_length=1000, required=False, allow_blank=True, default=""
    )
    disable_iframe = serializers.BooleanField(required=False, default=False)

    def validate_link(self, value):
        return _normalise_link(value)


def _normalise_link(value):
    value = value.strip()
    if not value:
        raise serializers.ValidationError("Link darf nicht leer sein.")
    if not value.startswith(("http://", "https://", "/")):
        value = f"https://{value}"
    return value


class DashboardEntryUpdateSerializer(serializers.Serializer):
    """Every field optional -- this backs a PATCH."""

    title = serializers.CharField(max_length=100, required=False)
    link = serializers.CharField(max_length=1000, required=False)
    description = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    icon_url = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    groups = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False)
    disable_iframe = serializers.BooleanField(required=False)

    def validate_link(self, value):
        return _normalise_link(value)


class CardOrderSerializer(serializers.Serializer):
    ids = serializers.ListField(child=serializers.IntegerField(), allow_empty=True)


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=256, style={"input_type": "password"})


class TotpChallengeSerializer(serializers.Serializer):
    device_id = serializers.IntegerField()
    code = serializers.CharField(max_length=16)


class SupportSerializer(serializers.Serializer):
    """The support entry shown at the bottom right of the portal."""

    label = serializers.CharField(max_length=60, required=False, allow_blank=True, default="Support")
    url = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    contact = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    email = serializers.EmailField(required=False, allow_blank=True, default="")
    phone = serializers.CharField(max_length=60, required=False, allow_blank=True, default="")
    hours = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")

    def validate_url(self, value):
        return _normalise_link(value) if value.strip() else ""


class FooterLinkSerializer(serializers.Serializer):
    label = serializers.CharField(max_length=60)
    url = serializers.CharField(max_length=500)

    def validate_url(self, value):
        return _normalise_link(value)


class FooterSettingsSerializer(serializers.Serializer):
    support = SupportSerializer()
    # A hard cap, because the footer is a single narrow line.
    links = serializers.ListField(
        child=FooterLinkSerializer(), required=False, allow_empty=True, max_length=8, default=list
    )


class AppActionSerializer(serializers.Serializer):
    """What may be asked of an app. The list mirrors views_apps._actions."""

    action = serializers.ChoiceField(choices=["install", "uninstall", "update", "rebuild"])
    # Install despite too little RAM or disk space, after the warning was shown.
    force = serializers.BooleanField(required=False, default=False)


class AppFileWriteSerializer(serializers.Serializer):
    """A single file's new content, from the editor in the app window."""

    root = serializers.ChoiceField(choices=["module", "instance"], required=False, default="module")
    path = serializers.CharField(max_length=1024)
    # 1 MiB, matching app_roots.MAX_WRITE_BYTES. Enforced again on the encoded
    # bytes, because a character count is not a byte count.
    content = serializers.CharField(max_length=1024 * 1024, allow_blank=True, trim_whitespace=False)
    # What the editor loaded. Missing means "write regardless", which the app
    # window never does -- it always sends what it read.
    expected_sha256 = serializers.RegexField(
        r"^[0-9a-f]{64}$", required=False, allow_null=True, default=None
    )


class EnvEntrySerializer(serializers.Serializer):
    key = serializers.RegexField(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
    # No control characters: the value is written into a KEY=VALUE line and, for
    # a file that gets sourced, a newline would start a new statement.
    value = serializers.RegexField(r"^[^\x00-\x1f\x7f]*$", allow_blank=True, trim_whitespace=False)


class AppEnvWriteSerializer(serializers.Serializer):
    entries = serializers.ListField(child=EnvEntrySerializer(), allow_empty=True, max_length=500)
    # Off by default: a typo in a key would otherwise silently add a setting the
    # app never reads.
    allow_new = serializers.BooleanField(required=False, default=False)


class PortalSessionSerializer(serializers.Serializer):
    page = serializers.RegexField(r"^[a-z0-9][a-z0-9_-]{0,31}$")


class PortalActionSerializer(serializers.Serializer):
    """Which declared action to run, with its declared parameters.

    `params` stays untyped here on purpose: the types live in the module's
    manifest and are checked by app_manifest.validate_params().
    """

    action = serializers.RegexField(r"^[a-z0-9][a-z0-9_-]{0,31}$")
    params = serializers.DictField(required=False, default=dict)


class PortalConfigSerializer(serializers.Serializer):
    """Values for the keys a module declared under manifest config.keys."""

    entries = serializers.DictField(child=serializers.CharField(allow_blank=True, trim_whitespace=False))


class CustomAppSerializer(serializers.Serializer):
    """An app the administrator describes instead of picking from the catalogue.

    Only shape and length are checked here; what a value has to look like to be
    safe inside a generated shell script lives in custom_app.validate(), next to
    the code that writes those scripts.
    """

    id = serializers.CharField(max_length=32)
    name = serializers.CharField(max_length=100)
    description = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    author = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")

    source = serializers.ChoiceField(choices=["compose", "git"])

    compose = serializers.CharField(
        max_length=256 * 1024, required=False, allow_blank=True, default="", trim_whitespace=False
    )

    git_url = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    git_ref = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    git_path = serializers.CharField(
        max_length=128, required=False, allow_blank=True, default="docker-compose.yml"
    )
    git_token = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")

    # Without an address the container runs but gets neither a Caddy block nor a
    # desktop tile -- the tile sweep reads the Caddyfile.
    expose = serializers.BooleanField(required=False, default=False)
    subdomain = serializers.CharField(max_length=63, required=False, allow_blank=True, default="")
    port = serializers.IntegerField(required=False, allow_null=True, default=None)

    # Shown in the app list; nothing enforces them.
    ram_mb = serializers.IntegerField(required=False, default=0, min_value=0)
    disk_mb = serializers.IntegerField(required=False, default=0, min_value=0)
    disable_iframe = serializers.BooleanField(required=False, default=False)
