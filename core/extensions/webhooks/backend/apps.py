from django.apps import AppConfig


class WebhooksConfig(AppConfig):
    """
    Webhooks nach aussen - eine Erweiterung des Core (`core.webhooks`,
    docs/roadmap/v1-3-2/core-und-websuite.md): Einstellungen → Verbindungen → Webhooks, die
    Warteschlange und jede Minute das Zustellen (`delivery.py`).

    Ereignisse, Abonnements (`Webhook`, `WebhookDelivery`) und `events.subscribe` bleiben im Core
    (`platform/events.py`) - Module wie Automationen legen ihre Abonnements an, auch wenn diese
    Erweiterung aus ist; eine Erweiterung, die Zustellungen braucht, nennt `core.webhooks` in
    `depends_on`. Nur mit Sitzung, nie mit Schluessel (`session_only`): ein Abonnement leitet alle
    Ereignisse dauerhaft ab. Aus heisst aus: nichts kommt in die Warteschlange, der Zeitplan ruht,
    die Endpunkte antworten mit 404.
    """

    name = "core.extensions.webhooks.backend"
    label = "core_webhooks"
    verbose_name = "Core: Webhooks"

    def ready(self):
        from core.backend.registry import register_event_handler, register_router, register_schedule

        from . import delivery, webhooks_api

        module = "core.webhooks"
        register_router("/webhooks", webhooks_api.router, module=module, session_only=True)
        register_event_handler(delivery.enqueue, module=module)
        # Jede Minute, solange es ein eingeschaltetes Abonnement gibt.
        register_schedule("core.webhooks", label="core.webhooks.schedule", every=delivery.interval,
                          job=delivery.run, module=module)
