"""
Die oeffentliche Schnittstelle von „Skript ueben" fuer Python - und **nur** das.

Wer hier importiert, braucht `scripts` in `depends_on` seiner `module.json`
(`test_layers.py` prueft das). Die Frontend-Haelfte steht in `index.ts`.
"""

from .demo import create_demo_phone_script, create_demo_video_script
from .visible import visible_script_title, visible_sections

__all__ = ["create_demo_phone_script", "create_demo_video_script", "visible_script_title", "visible_sections"]
