from django.apps import AppConfig


class KiN8nConfig(AppConfig):
    """
    Agenten ueber n8n - eine Erweiterung der KI (KI 1.1): neben den Modellen stehen im Chat
    Workflows in n8n. Ein Agent ist eine Verbindung der Art `ki.n8n` (`agent.py`); der Chat fragt
    ihn ueber den Antwortweg `agent` (`modules/ki/public`, `register_engine`). Keine Tabellen.

    Getrennt von der Verbindungsart `n8n` der Automationen: die traegt den Schluessel der REST-API,
    ein Agent nur Webhook und Token - und die KI braucht `automationen` nicht.
    """

    name = "modules.ki.extensions.n8n.backend"
    label = "ki_n8n"
    verbose_name = "KI: Agenten über n8n"

    def ready(self):
        from core.backend.registry import ConnectionKind, register_connection_kind
        from modules.ki.public import register_engine

        from . import agent

        register_connection_kind(
            ConnectionKind(
                kind=agent.KIND,
                label="ki.n8n.connection.kind",
                fields=(
                    {"name": "url", "label": "ki.n8n.connection.url", "type": "url", "hint": "ki.n8n.connection.urlHint"},
                    {"name": "secret", "label": "ki.n8n.connection.token", "type": "secret",
                     "hint": "ki.n8n.connection.tokenHint"},
                    {"name": "description", "label": "ki.n8n.connection.description", "type": "text"},
                    {"name": "groups", "label": "ki.n8n.connection.groups", "type": "text",
                     "hint": "ki.n8n.connection.groupsHint"},
                ),
                test=agent.test_connection,
                in_use=agent.in_use,
                clean=agent.clean,
            ),
            module=agent.MODULE,
        )
        register_engine(agent.PREFIX, module=agent.MODULE, choices=agent.choices, stream=agent.ask_agent, label=label)


def label() -> str:
    from core.backend.i18n import tr

    return tr("Agenten")
