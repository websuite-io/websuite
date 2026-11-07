# 1.3.7: Demo-Daten

**Status:** ✅ fertig. Gewünscht am 27.10.2026: auf dem Server laufen zwei Installationen (Docker),
eine produktive und eine zum Vorführen — die Demo braucht glaubwürdige Daten in allen Modulen und
muss sich zurücksetzen lassen, ohne dass das auf der produktiven je passieren kann.

## Entschieden

- **Jedes Modul legt seine eigenen Demo-Daten an.** Der Core kennt kein Modul: ein Modul meldet in
  `ready()` an, was es anlegt (`register_demo_data`), der Core ruft der Reihe nach. Wer Konten,
  Unternehmen, Knöpfe und den Zeitplan stellt, ist ein Modul (in WebSuite:
  [Demo](../../module/demo/index.md)).
- **Nur auf einer ausdrücklichen Demo-Instanz.** `MODULSTACK_DEMO=1` beim Start (im Container
  `WEBSUITE_DEMO=1`) — keine Einstellung in der Oberfläche. Ohne die Variable legt der Core nichts an
  und löscht nichts, egal über welchen Weg (API, Zeitplan, Befehl).
- **Eine Demo schickt nichts nach außen.** Mails gehen ins Protokoll (außer
  `MODULSTACK_DEMO_MAIL=1`), Abrufe über `core.backend.outbound` scheitern (außer
  `MODULSTACK_DEMO_OUTBOUND=1`) — Webhooks, Regeln der Automationen, Abgleiche, Prüfungen.
- **Ruhig und wiederholbar.** Beim Anlegen meldet `events.emit` nichts; die Kennzahlen schreiben die
  Module mit Datum in den Ereignisspeicher. Fester Zufall je Modul: zweimal angelegt, derselbe Bestand.

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| Registry `register_demo_data(module, create, clear, label, order, after)` und `demo_data_in_order` | ¼ Tag | ✅ |
| `platform/demo.py`: `DemoContext` (Konten, Unternehmen, fester Zufall, Zeitpunkt), `run(reset=…)`, `clear`, Vorgabe-Löschen je Django-App, `require_demo` | ½ Tag | ✅ |
| `settings.DEMO`, Mails ins Protokoll, `DemoBlocked` im Client nach außen | ¼ Tag | ✅ |
| `events.muted()` — beim Anlegen keine Regeln, Webhooks, Ereignisse | ¼ Tag | ✅ |
| Tests: Reihenfolge, Kreis, ohne Demo nichts, Fehler hält die anderen nicht auf, keine Ereignisse, nichts nach außen, keine Mails | ¼ Tag | ✅ |
| Platz für Hinweise auf der Anmeldeseite (Steckplatz `login`), damit ein Modul die Demo-Zugänge dort zeigen kann | ¼ Tag | ✅ |
| [Sicherheits-Review vom 27.10.2026](#sicherheits-review-vom-27102026): Demo-Konten, Aufräumen beim Zurücksetzen, Bremsen | ½ Tag | ✅ |

Erledigt: Registry, Ablauf, Schutz und Tests am 27.10.2026 (`core/backend/registry/__init__.py`,
`core/backend/platform/demo.py`, `test_demo.py`).

Erledigt: Steckplatz `login` (am 27.10.2026): `SlotOutlet name="login"` unter der Karte der Anmeldeseite; das Modul Demo zeigt dort seine Zugänge.

## Sicherheits-Review vom 27.10.2026

Eine Demo steht öffentlich im Netz, die Passwörter ihrer Konten kennt jeder. Behoben:

- **Demo-Konten** (`DemoAccount`): auf einer Demo-Instanz jedes neue Konto außer einem Superuser und die
  Konten, die das Anlegen nutzt. Für sie gilt eine Erlaubnisliste (`platform/demo_gate.py`): lesen ja,
  schreiben nur in den Daten der Module und in der eigenen Arbeit; `require_recent_login` bricht für sie
  immer ab, eine Anmeldung macht sie nie frisch, ihre Schlüssel gelten nicht. Ohne `MODULSTACK_DEMO`
  und für den Betreiber ändert sich nichts.
- **Zurücksetzen der Plattform** (`clear_platform`, `clear_files`): Schlüssel, Sitzungen, Einstellungen,
  Ansichten und Links der Demo-Konten, Webhooks, Zusatzfelder, eigene Tabellen, hochgeladene Dateien.
- **Bremsen:** IPv6-Adressen zählen je /64-Netz (`throttle.ip_key`).

Erledigt: am 27.10.2026, Tests `core/backend/platform/test_demo_gate.py`,
`core/backend/accounts/test_throttle.py`.
