"""
Die Kopfzeile des Admins gehoert dem Produkt, nicht dem ersten Modul.

Stand bis zum Umbau in `modules/scripts/backend/admin.py` - mit dem Titel „Skripte und
Lernfortschritt" ueber allen Modulen.
"""

from django.contrib import admin

from core.backend.platform.models import ModuleSettings, OidcIdentity, OutboundCall, UserSettings

admin.site.site_header = "modulstack.app"
admin.site.site_title = "modulstack.app"
admin.site.index_title = "Verwaltung"

admin.site.register(UserSettings)
admin.site.register(ModuleSettings)


@admin.register(OutboundCall)
class OutboundCallAdmin(admin.ModelAdmin):
    """Das Protokoll der Aufrufe nach aussen - nur zum Lesen, es ist ein Protokoll."""

    list_display = ("created_at", "purpose", "method", "host", "path", "status", "attempts", "duration_ms", "ok")
    list_filter = ("ok", "purpose", "host")
    search_fields = ("host", "path", "error", "purpose")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(OidcIdentity)
class OidcIdentityAdmin(admin.ModelAdmin):
    """
    Welches Konto zu wem beim Anmeldedienst gehoert. Hier verknuepft ein
    Administrator ein bestehendes lokales Konto: Konto waehlen, Aussteller und
    `sub` eintragen (steht in der Meldung bzw. beim Anbieter).
    """

    list_display = ("user", "subject", "issuer", "last_login_at")
    search_fields = ("user__username", "subject")
    raw_id_fields = ("user",)
