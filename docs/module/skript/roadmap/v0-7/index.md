# Skript 0.7

**Status:** ✅ fertig. Braucht Core 0.7.

| Punkt | Aufwand | Status |
|---|---|---|
| [`script_version` an den Übungsversuchen](#script_version-an-den-übungsversuchen) | Stunden | ✅ |
| [Durchgangszähler: 100 Mal durch ein Skript](#durchgangszähler-100-mal-durch-ein-skript) | Stunden | ✅ |
| [Sagen, wohin die Spracherkennung spricht](#sagen-wohin-die-spracherkennung-spricht) | Stunden | ✅ |
| [Mit der Zeile geht ihre Datei](#mit-der-zeile-geht-ihre-datei) | halber Tag | ✅ |

## `script_version` an den Übungsversuchen

Schritt 1 des [Historie-Plans](../v0-10/historie.md#reihenfolge) — und als einziger Schritt
vorgezogen.

✅ **Erledigt:** `PracticeAttempt` und `DeliveryRun` haben die Spalte `script_version`
(Migration `0009`). `RunInput` trägt `scriptVersion` als Pflichtfeld; die drei Übungsseiten
und `saveDeliveryRun` reichen `script.current_version` durch. Die Sicherung führt die Spalte
mit. Vorhandene Versuche bleiben `NULL` — unbekannt, nicht geraten; leer heisst „das Skript
hatte damals keine Nummer". Geprüft mit drei neuen Tests (API, alte Sicherung, Rundlauf).

Der Text darunter ist der Plan, so wie er vorher stand.

**Heute.** `practice_attempts` und `delivery_runs` wissen nicht, welche Fassung eines
Skripts geübt wurde. Weil `current_version` am Skript mit jedem Import weiterwandert, sieht
jeder alte Versuch rückwirkend nach der neuesten Fassung aus. **Jeder Versuch, der ab jetzt
ohne diese Spalte entsteht, ist dauerhaft nicht zuordenbar.** In der Datenbank stehen schon 62.

**Umsetzung.** `AddField`, beide Spalten leer als Vorgabe, dazu in `tables.py` freigeben.
Eingefügt wird an **einer** Stelle, `logAttempt` in `modules/scripts/frontend/lib/progressStore.ts`; `RunInput`
bekommt das Feld als Pflichtfeld, und die drei Seiten, die ein `RunInput` bauen, reichen
`script.current_version` durch. Der Typprüfer meldet jede Stelle, die es vergisst.

**Dateien.** `modules/scripts/backend/models.py`, `modules/scripts/backend/tables.py`,
`modules/scripts/frontend/lib/progressStore.ts`, `modules/scripts/frontend/pages/DuePracticePage.svelte`,
`modules/scripts/frontend/pages/PracticePage.svelte`,
`modules/scripts/frontend/pages/AudioPracticePage.svelte`.

**Fertig, wenn** jeder neue Versuch seine Fassung trägt — **vor** dem Umzug auf PostgreSQL.
Dann ist es eine Migration auf 62 Zeilen, danach eine über den Bestand auf dem Server.
Keine Oberflächenänderung.

## Durchgangszähler: 100 Mal durch ein Skript

✅ **Erledigt:** Jeder vollständige Durchgang durch ein Skript — getippt, gesprochen oder als
Kette, mit oder ohne Fehler — wird gezählt; das Ziel ist 100. Der Stand steht im Kopf der
Skriptseite, nach jedem Durchgang kommt eine Meldung. Neue Tabelle `script_runs`
(Migration `0011`), in der Sicherung enthalten. Wie genau gezählt wird, steht unter
[Lernlogik](../../lernlogik.md#durchgänge-das-ziel-von-100).

## Sagen, wohin die Spracherkennung spricht

✅ **Erledigt** als Posten 1 der [Sicherheit im Core 0.7](../../../../roadmap/v0-7/sicherheit.md#1--die-spracherkennung-sagt-nicht-wohin-sie-spricht):
Jede Wahl im Reiter „Üben" und in der Sprechübung sagt, wohin das Audio geht; Tipp- und
Kettenübung wählen nach derselben Regel wie die Sprechübung. Offen bleibt die Netzstimme
beim Vorlesen — eine Entscheidung, keine Korrektur.

## Mit der Zeile geht ihre Datei

✅ **Erledigt** als Posten 3 der [Sicherheit im Core 0.7](../../../../roadmap/v0-7/sicherheit.md#3--beim-löschen-bleiben-die-dateien-liegen):
Wird eine Aufnahme oder Word-Vorlage gelöscht — auch über eine Kaskade —, geht die Datei mit;
`manage.py cleanup_media` räumt den Bestand auf.
