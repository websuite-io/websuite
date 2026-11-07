"""
Die oeffentliche Schnittstelle des Moduls `libreworkspace` fuer Python - fuer andere Module und
ihre Erweiterungen (heute `ki.libreworkspace`, `libreworkspace.uptimekuma`, `.cockpit`, `.protokoll`). Wer hier importiert, braucht `libreworkspace` in
`depends_on`. Herausgegeben werden Werte, keine Modelle.
"""

from modules.libreworkspace.backend.ai import AiAccess, AiUnavailable, ai_access, ai_subject
from modules.libreworkspace.backend.extension_access import ExtensionUnavailable, extension_get
from modules.libreworkspace.backend.monitors import register_monitor_source

__all__ = ["AiAccess", "AiUnavailable", "ExtensionUnavailable", "ai_access", "ai_subject", "extension_get",
           "register_monitor_source"]
