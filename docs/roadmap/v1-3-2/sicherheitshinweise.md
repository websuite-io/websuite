# Sicherheitshinweise an alle Server

**Stand:** Plan vom 22. Oktober 2026. Gehört zu [Core 1.3.2](index.md). Baut auf den
[Update-Kanälen](../v1-3/kanaele.md) und der Erweiterung von Libre Workspace auf
(`system/update/`, [API](../../module/libreworkspace/roadmap/api.md)).

**Gewünscht:** Gibt es eine Lücke, etwa in PHP, soll nicht jeder Server einzeln von Hand
aktualisiert werden. Ein Hinweis von uns erreicht alle WebSuites. Wo es eingeschaltet ist,
aktualisieren sie selbst; sonst bekommt der Administrator eine Warnung.

## Grundsatz: holen, nicht schicken

Die WebSuites **holen** Hinweise ab; wir **schicken keine Befehle** auf fremde Server.

- **Kein Zugang von außen:** Kein Server muss einen Port für uns öffnen oder uns einen Schlüssel
  geben. Ein Server, der nichts abholt, bleibt unberührt.
- **Keine freien Befehle:** Ein Hinweis nennt nur eine von wenigen festen Aktionen (`system`,
  `libre-workspace`, `websuite`, `modul:<name>`), nie Shell-Befehle. Sonst wäre ein gekaperter
  Zugang bei uns ein Weg auf alle Kundenserver.
- **Unterschrieben:** Die Liste der Hinweise ist mit unserem Schlüssel signiert (Ed25519); der
  öffentliche Schlüssel steckt im Core. Eine gefälschte Liste wird verworfen. Dasselbe brauchen
  ohnehin die Pakete des Stores ([Store 0.2](../../module/store/roadmap/index.md)).

## Ablauf

1. **Wir veröffentlichen einen Hinweis** in `hinweise.json` (neben dem Katalog): Kennung, Titel in
   Worten des Kunden, Schweregrad, betroffene Pakete und Versionen (etwa `php8.2 < 8.2.29`),
   Aktion, Datum. Ein Befehl im Entwicklungsordner legt ihn an und signiert.
2. **Jede WebSuite fragt stündlich** (Zeitplan des Core) und prüft, ob der Hinweis zutrifft:
   Paketversionen über Libre Workspace, eigene Version und Module selbst.
3. **Trifft er zu:**
   - **Warnung** an Administratoren: Banner in der App, Eintrag unter Einstellungen → System →
     Updates, auf Wunsch eine Mail.
   - **Automatisch**, wenn unter Einstellungen → System → Updates „Sicherheitsupdates
     automatisch“ an ist: im Wartungsfenster (Vorgabe nachts) Sicherung, dann die Aktion über
     Libre Workspace, danach prüfen, ob der Hinweis noch zutrifft, und das Ergebnis melden.
4. **Erledigt** ist ein Hinweis, wenn er nicht mehr zutrifft - auch wenn jemand von Hand
   aktualisiert hat.

## Unabhängig davon: Sicherheitsupdates von Debian

PHP und die übrigen Pakete des Systems bekommen ihre Sicherheitsupdates von Debian.
**Libre Workspace spielt sie schon jede Nacht ein** (`update_everything.sh` → `apt-get
dist-upgrade`), solange `SYSTEM_AUTOMATIC_UPDATES` nicht `False` ist - gefunden am 22.10.2026 im
Fork. Ohne Libre Workspace schaltet `install.sh` `unattended-upgrades` ein ([Betrieb](../../backend/betrieb.md#sicherheitsupdates-des-systems)).
Das deckt die meisten Fälle wie die PHP-Lücke ab - vorausgesetzt, niemand hat es abgeschaltet. Die Hinweise oben sind für das, was Debian nicht abdeckt
(Docker-Apps, die WebSuite selbst, dringende Fälle mit Neustart).

## Später: Überblick über alle Server

Optional melden Server ihren Stand zurück (Version, offene Hinweise, letzter Lauf) - nur, wenn
der Kunde es einschaltet, und nur diese Angaben. Dann sieht man an einer Stelle, welche Server
noch offen sind.

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| `unattended-upgrades` bei der Installation prüfen und einschalten | Stunden | ✅ 22.10.2026 — `auto-updates.sh`, mit Libre Workspace nur Meldung; in Debian 13 geprüft (an, vom Admin aus, `--no-auto-updates`, Libre Workspace an/aus) |
| Stand in der WebSuite: sind die nächtlichen Updates von Libre Workspace an, wann lief der letzte, ging er gut - Warnung, wenn nicht. Braucht einen Endpunkt in der Server-Erweiterung (`SYSTEM_AUTOMATIC_UPDATES`, `history/update-*.log`), geprüft in der Entwicklungs-VM | 1 Tag | ○ |
| Signierte `hinweise.json`, Befehl zum Anlegen, öffentlicher Schlüssel im Core | 1 Tag | ○ |
| Abholen und prüfen (Zeitplan), Warnung als Banner und unter Updates, Mail | 1–2 Tage | ○ |
| Automatisch im Wartungsfenster über Libre Workspace, mit Sicherung und Rückmeldung | 1–2 Tage | ○ |
| Rückmeldung an uns (abschaltbar) und Übersicht | 2 Tage | ○ |
