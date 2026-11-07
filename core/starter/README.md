# Starter – ein Produkt ohne Module

Die Vorlage für eine eigene App auf modulstack.app. Im Repository von modulstack.app liegt sie als
`products/starter/` (beim Trennen der Repositories kopiert, Stufe 8 in
`docs/roadmap/v1-3-2/core-und-websuite.md`); hier liegt sie unter `core/starter/`, damit neben
`products/websuite/` kein zweites Produkt steht – sonst müsste jeder Start eines wählen.

Der Core startet damit ohne ein einziges Modul: Anmeldung, Konten, Gruppen, Einstellungen,
Sicherung, Verbindungen, API und die Erweiterungen des Core. Eigene Module kommen nach `modules/`
und in `modules` dieser Datei. Geprüft: `core/backend/registry/test_starter.py`.
