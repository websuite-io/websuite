# KI 0.2 — Vorschläge an Textfeldern

**Status:** 🚧 gebaut am 26.10.2026 (gewünscht am 22.10.2026). Braucht KI 0.1 (Verbindung `ki`
oder Libre Workspace als Anbieter).

## Neu in dieser Version

- **Neu:** **Vorschlag der KI:** Vorschlag der KI an der Antwort auf ein Ticket und an der E-Mail an eine Organisation: vor dem Senden steht da, was an die KI geht; den Vorschlag ersetzen oder anhängen, noch einmal oder verwerfen.

## Wie es gebaut ist

- **Module kennen die KI nicht.** Tickets und CRM bieten neben dem Feld einen Platz an
  (`tickets.reply.assist`, `crm.email.assist`; Props `value`, `setValue`, `context`). Die
  Verbindung zur KI steckt in Erweiterungen der Module — `tickets.ki`, `crm.ki`, je mit
  `depends_on: ["ki"]` —, die den Platz füllen und den Kontext anmelden
  (`register_context` in `ki/public`). Erweiterung aus → kein Knopf, kein Kontext.
- **Server:** `POST /api/ki/suggest/context` zeigt, was gesendet würde (ohne den Dienst zu fragen),
  `POST /api/ki/suggest` streamt den Vorschlag. Nur Sitzung, Recht `ki.chat` („KI benutzen“),
  Bremse wie im Chat. Der Server baut den Kontext selbst; der Browser schickt nur Art, Kennung,
  Feld, Schalter, Anweisung und Entwurf. Der Kontext-Anbieter prüft die Rechte seines Moduls.
- **Datenschutz:** Vorschläge werden nicht gespeichert. Ticket: Titel, Status, Organisation,
  Ansprechpartner, Beschreibung, die letzten 30 öffentlichen Einträge — interne Notizen nur mit
  dem Schalter „Interne Notizen mitsenden“ (Vorgabe aus). Organisation: Name, Status, Art,
  Branche, Ort, Kontakte mit Rolle, die letzten 10 Einträge der Chronik — ohne Telefon, E-Mail,
  Anschrift. Höchstens 24 000 Zeichen, das Neueste bleibt.

| Punkt | Aufwand | Status |
|---|---|---|
| Verbindungsart `ki` (OpenAI-kompatibel) — kam mit [0.1](../v0-1/index.md) | ½ Tag | ✅ |
| Platz neben dem Feld, Knopf „Vorschlag der KI“, Sheet mit Kontext, Anweisung, Vorschau, übernehmen oder verwerfen | 1 Tag | ✅ |
| Kontext je Modul über Erweiterungen (`register_context`): Ticket mit Verlauf, Organisation mit Chronik | 1 Tag | ✅ |
| Je Modul abschaltbar; was gesendet wird, steht vor dem Senden da; nicht mit API-Schlüssel erreichbar | ½ Tag | ✅ |
| Erste Plätze: Antwort auf ein Ticket, E-Mail an eine Organisation | ½ Tag | ✅ |
| Weitere Plätze: Projekt, Notizfeld; auf der Kontaktseite den Kontakt als Empfänger mitgeben | ½ Tag | ○ |

**Zu entscheiden:** `tickets.ki` und `crm.ki` sind wie alle Erweiterungen ab Werk an (ohne Recht,
Anbieter oder KI erscheint kein Knopf). Soll das Senden von Kundendaten eine bewusste Wahl sein,
wären sie ab Werk besser aus — dafür bräuchte der Core „ab Werk aus“ für Erweiterungen.
