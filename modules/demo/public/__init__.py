"""
Was Demo anderen Modulen und Erweiterungen anbietet - und nur das.

Andere importieren aus `modules.demo.public` (mit `depends_on` in ihrer `module.json`), nie aus
`backend/`. Was hier steht, ist eine Zusage: ein Update ändert es nicht still. Etwa ein Signal
(`entry_saved = Signal()`), an das sich Erweiterungen mit `connect_receiver` hängen.
"""
