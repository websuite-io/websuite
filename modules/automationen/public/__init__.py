"""
Die oeffentliche Schnittstelle von Automationen fuer Python - und **nur** das.

Fuer die Erweiterungen des Moduls: ein Programm (n8n …) meldet sich mit `register_provider` an.
Ein Programm, dessen Vorlagen eigene Regeln der WebSuite werden (Frappe: „Organisation wird Kunde →
Kunde in ERPNext“), legt sie mit `add_rule` an und schaltet sie mit `set_rule_enabled`.
Wer von ausserhalb des Moduls importiert, braucht `automationen` in `depends_on`.
"""

from modules.automationen.backend.providers import (
    Context,
    External,
    Installed,
    Provider,
    ProviderError,
    Template,
    register_provider,
)
from modules.automationen.backend.rules_public import (
    RuleError,
    add_rule,
    remove_rule,
    rule_enabled,
    rule_runs,
    set_rule_enabled,
)

__all__ = ["Context", "External", "Installed", "Provider", "ProviderError", "Template", "register_provider",
           "RuleError", "add_rule", "remove_rule", "rule_enabled", "rule_runs", "set_rule_enabled"]
