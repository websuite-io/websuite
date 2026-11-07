from django.apps import AppConfig


class KiLibreworkspaceConfig(AppConfig):
    """
    KI von Libre Workspace - eine Erweiterung der KI: der Chat holt Adresse und Schluessel des
    KI-Gateways **je Konto** bei Libre Workspace (ueber `modules/libreworkspace/public`, darum
    `depends_on: libreworkspace`). Ein Anbieter im Register der KI (`order=10`): nach einer in den
    Einstellungen gewaehlten Verbindung, vor der einzigen ungewaehlten. Keine Tabellen.
    """

    name = "modules.ki.extensions.libreworkspace.backend"
    label = "ki_libreworkspace"
    verbose_name = "KI: Libre Workspace"

    def ready(self):
        from modules.ki.public import register_provider

        from .provider import MODULE, NAME, resolve

        register_provider(NAME, resolve, module=MODULE, order=10, label=label)


def label() -> str:
    from core.backend.i18n import tr

    return tr("Libre Workspace")
