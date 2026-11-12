"""
Die öffentliche Schnittstelle der KI für Python - und **nur** das.

Für Erweiterungen der KI (etwa `ki.libreworkspace`): einen Anbieter anmelden, der für ein Konto
Adresse und Schlüssel eines OpenAI-kompatiblen Dienstes liefert (`backend/providers.py`).
Anmelden im `ready()` der Erweiterung, mit ihrer Kennung als `module`; `label` ist der Name in
den Einstellungen der KI, übersetzt beim Aufruf:

    register_provider("libreworkspace", resolve, module="ki.libreworkspace", order=10, label=label)

Für Erweiterungen **anderer** Module mit `depends_on: ["ki"]` (etwa `tickets.ki`, KI 0.2): einen
Kontext für Vorschläge an Textfeldern anmelden (`backend/suggest.py`). `build(user, id, field,
options)` gibt `Context(title, task, text)` zurück - oder `None`, wenn es das Objekt nicht gibt oder
dieses Konto es nicht sehen darf (dann 404). Was `text` enthält, sieht das Konto vor dem Senden:

    register_context("tickets.ticket", build, module="tickets.ki", fields=("reply",),
                     options=(Option("internal", label=lambda: tr("Interne Notizen mitsenden")),))

Eigene Antworten (KI 0.3, `backend/serve.py`): wer Nachrichten selbst baut - etwa `kundenportal.ki`
fuer die Fragen der Kunden -, bekommt die Antwort als Strom fuer den Browser (`stream_answer`) oder
als Text fuer eine Aufgabe im Hintergrund (`complete`, `user=None`: der Anbieter des Servers).
Rechte, Bremse und Kontext prueft der Aufrufer; `ai_ready(user)` sagt, ob ein Anbieter da ist.
`suggest_messages(context)` baut aus einem `Context` dieselben Nachrichten wie der Knopf „Vorschlag“ -
fuer Entwuerfe, die eine Aufgabe im Hintergrund schreibt (`tickets.ki`).

Antwortwege neben den Modellen (KI 1.1, `backend/engines.py`) - fuer Erweiterungen der KI wie
`ki.n8n`: Eintraege im Modell-Menue mit eigenem Praefix (`agent:<id>`). `choices(user)` sagt, was
dieses Konto waehlen darf; `stream(Ask)` setzt die Anfrage sofort ab und gibt `Pieces` zurueck
(Textstuecke, `close()`, `tokens`) - oder wirft `GatewayError`, dann bleibt die Frage nicht stehen:

    register_engine("agent", module="ki.n8n", choices=choices, stream=stream, label=label)
"""


from modules.ki.backend.engines import Ask, Choice, register_engine
from modules.ki.backend.gateway import GatewayError, Pieces, too_slow
from modules.ki.backend.providers import Access, register_provider
from modules.ki.backend.serve import ai_ready, complete, stream_answer
from modules.ki.backend.suggest import Context, Option, register_context
from modules.ki.backend.suggest import messages_for as suggest_messages

__all__ = ["Access", "Ask", "Choice", "Context", "GatewayError", "Option", "Pieces", "ai_ready", "complete",
           "register_context", "register_engine", "register_provider", "stream_answer", "suggest_messages",
           "too_slow"]
