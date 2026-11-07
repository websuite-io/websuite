# Skript 0.11 — Bedeutung von Antworten

**Status:** ✅ fertig (19. Oktober 2026). Braucht Core 1.3 (Texte über `messages` in
`register()`). Gebraucht von [CRM 0.4](../../../crm/roadmap/v0-4/index.md).

## Neu in dieser Version

- **Neu:** **Bedeutung der Antworten:** Antworten und Abschnitte tragen eine Bedeutung beim Anruf – Termin, Rückruf, interessiert, kein Interesse, falscher Kontakt, gewonnen. Das CRM setzt daraus den Status.

Die Nummer ist vergeben, obwohl [0.9](../v0-9/index.md) und [0.10](../v0-10/index.md) noch
offen sind: die Roadmap hatte sie schon so geplant, und das CRM verweist auf 0.11.
`module.json` steht deshalb auf `0.11.0`; 0.9 und 0.10 bleiben, was sie sind.

| Punkt | Status |
|---|---|
| [Ergebnis an einer Antwort](#ergebnis-an-einer-antwort) | ✅ |
| [Ergebnis an einem Abschnitt](#ergebnis-an-einem-abschnitt) | ✅ |
| [Weg mit Bedeutungen in `public/`](#weg-mit-bedeutungen-in-public) | ✅ |

## Ergebnis an einer Antwort

Gewünscht am 18. Oktober 2026: Im Editor kann man an eine Antwort hängen, was sie für den
Anruf bedeutet — „Termin vereinbart“, „kein Interesse“, „Rückruf“ und einen Status. Das Skript
kennt das CRM nicht: es speichert nur einen freien Schlüssel je Antwort, `public/` gibt den
gegangenen Weg mit diesen Schlüsseln heraus, und das CRM ordnet sie seinen Status zu.

✅ **Erledigt:** `ScriptBranch.outcome` (Text, höchstens 40 Zeichen, leer = nichts;
Migration `0014_outcome`). Im Editor unter dem Baum steht je Antwort neben dem Text eine
Auswahl „Bedeutung beim Anruf“; auf dem Baum zeigt ein Punkt an der Antwort, dass sie eine
trägt. Nur bei Telefonskripten. Die angebotenen Schlüssel stehen in
[`frontend/lib/outcomes.ts`](../../../../../modules/scripts/frontend/lib/outcomes.ts):
`appointment`, `callback`, `interested`, `not_interested`, `wrong_contact`, `won`.

## Ergebnis an einem Abschnitt

✅ **Erledigt:** Auch ein Abschnitt kann eine Bedeutung tragen (`ScriptSection.outcome`) —
ein Endabschnitt „Termin vereinbart“ ist ein Ergebnis, egal über welche Antwort man
hinkommt. Das Feld steht im Abschnitt-Editor (Liste und Baum) unter der Bewertung.

Beides geht überall mit, wo Abschnitte und Antworten hingehen: Sicherung und Import, die
Fassungen (Schnappschuss und Wiederherstellen; eine neue Word-Runde kennt keine Bedeutung,
dann behalten unveränderte Abschnitte und Antworten mit gleichem Text ihre), der JSON-Import,
die MCP-Werkzeuge (`outcome` an `scripts_create`, `scripts_get`, `scripts_add_*`,
`scripts_update_*`) und das Demo-Skript (`Klingt interessant` → `interested`,
`Termin passt` → `appointment`, `Ja, gern` → `callback`, Abschnitt „Kein Interesse“ →
`not_interested`).

## Weg mit Bedeutungen in `public/`

✅ **Erledigt:** [`public/index.ts`](../../../../../modules/scripts/public/index.ts) gibt
`OUTCOMES` (`value`, `labelKey` für `t()`), `outcomeLabelKey(value)` und
`pathOutcomes(tree, path, chosenBranchIds?)` heraus. `path` sind die Kennungen der Abschnitte,
wie die Anrufansicht sie speichert; zurück kommen die Bedeutungen in der Reihenfolge des
Gesprächs, je Schritt erst die Antwort, dann der Abschnitt. Weil zwei Antworten vom selben
zum selben Abschnitt führen können, nimmt die Funktion je Schritt die gewählte `branchId`
an. `Continuation.outcome` trägt die Bedeutung der Antwort schon beim Klick auf den Knopf.

Die Texte dazu sind die ersten des Moduls in [`messages.ts`](../../../../../modules/scripts/frontend/messages.ts)
(Deutsch und Englisch); der Rest des Moduls ist noch deutsch — siehe
[Englisch](../index.md#englisch).
