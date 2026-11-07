# Sicherheit

Was heute nicht trägt, in der Reihenfolge, in der es dran ist. Die Übersicht auf
Konzepthöhe steht in [`konzept.md`](../../konzept/index.md); hier stehen die
Posten einzeln, mit Wirkung und Aufwand.

Stand: 4. Oktober 2026, Commit `2c6fe4f`.

---

## Wonach sortiert ist

**Nach Wirkung heute, nicht nach Dramatik.** Das dreht die gewohnte Reihenfolge um:

| Art | Heute | Beispiel |
|---|---|---|
| **Abfluss an Dritte** | passiert bei jeder Benutzung | Die Vorgabe der Spracherkennung |
| **Selbstschaden** | möglich, trifft nur das eigene Konto | Waisen-Dateien, fehlende Begrenzung |
| **Fremdzugriff** | unerreichbar — ein Konto, kein Netz | Sicherungsimport, Betriebsstand |

Die dritte Gruppe ist nicht harmlos, sondern **unerreichbar**, und zwar wegen genau
zweier Tatsachen: es gibt ein Konto, und es gibt kein Netz. Beide enden am selben
Tag. Deshalb stehen Posten 2 und 4 nicht einfach auf dieser Liste — **sie sind die
Voraussetzung dafür, dass der Server kommen darf.**

---

## 1 — Die Spracherkennung sagt nicht, wohin sie spricht

✅ **Erledigt** (bis auf die Netzstimme): Die Vorgabe bleibt „automatisch" — entschieden —,
aber jede Wahl im Reiter „Üben" und in der Sprechübung sagt jetzt, wohin das Audio geht. Die
Tipp- und die Kettenübung lesen die Einstellung und wählen nach derselben Regel wie die
Sprechübung (`modules/scripts/frontend/lib/recognitionChoice.ts`, mit Tests); vorher
nahmen sie immer die Erkennung des Browsers.

**Offen bleibt der zweite Kanal**, die Netzstimme beim Vorlesen eines Einwands
(`lib/speak.ts` nimmt eine lokale Stimme, wo es eine gibt, sonst irgendeine deutsche). Ihn zu
schliessen hiesse, das Vorlesen in Browsern ohne lokale deutsche Stimme abzuschalten — eine
Entscheidung, keine Korrektur. Darunter der Befund, wie er vorher stand.

**Was.** Die Einstellung der Spracherkennung steht auf „automatisch". In Chrome
heisst das: die Erkennung des Browsers, und die schickt **Rohaudio der eigenen
Stimme** an einen Server des Herstellers. In der Oberfläche steht davon kein Wort.
Den Satz „verlässt den Rechner nicht" trägt ausgerechnet nur die *andere* Wahl —
wer die Vorgabe lässt, liest nie etwas.

Dass der Code es weiss, verrät nur die Fehlerbehandlung: es gibt einen Zweig für
„Netzwerkfehler bei der Spracherkennung". Eine Erkennung, die auf diesem Rechner
liefe, hätte keinen.

**Dazu gehört ein zweiter Kanal:** beim Vorlesen eines Einwands wählt der Browser
unter Umständen eine Netzstimme. Dann geht **Skripttext** denselben Weg.

**Und ein dritter:** die Einstellung gilt nur auf der Sprechseite. Die Tippübung und
die Kettenübung lesen sie gar nicht und nehmen immer die Erkennung des Browsers,
wenn es sie gibt.

**Wirkung heute.** Passiert täglich. Der einzige Posten dieser Liste, der keinen
künftigen Tag abwartet.

**Zu tun.** Eines von beidem, nicht beides:

- „lokal" wird die Vorgabe (ehrlich, kostet Rechenzeit und einen Download), **oder**
- „automatisch" trägt denselben Satz, den heute nur die Alternative trägt.

Dazu: die Einstellung auch auf den anderen beiden Übungsseiten lesen, sonst ist sie
eine Zusage, die an zwei von drei Stellen nicht gilt.

**Aufwand.** Minuten für den Satz, eine Stunde für die drei Seiten.

---

## 2 — Der Sicherungsimport fragt nicht, wem die Zeile gehört

✅ **Erledigt:** Jede Suche und jedes Nachtragen im Import filtert auf den Eigentümer.
Eine Kennung, die einem anderen Konto gehört, wird nicht angefasst, sondern übersprungen
und gezählt („Fremde Zeilen übersprungen"); Verweise gelten nur auf eigene Zeilen, ein
Abschnitt unter einem fremden Skript fällt mit. Drei Tests mit zwei Konten
(`test_import_backup.py`), die gegen den alten Code scheitern. Darunter der Befund, wie
er vorher stand.

**Was.** Beim Einlesen einer Sicherung sucht das Modul vorhandene Zeilen über ihre
Kennung — **ohne Filter auf den Eigentümer**. Geschrieben wird danach korrekt auf
das eigene Konto. Zusammen heisst das: eine Sicherungsdatei, die die Kennung einer
fremden Zeile trägt, findet diese Zeile und schreibt sie um. Inhalt **und**
Eigentümer wechseln. Dasselbe gilt für die Existenzprüfungen, die beim Import
entscheiden, ob ein Verweis aufgelöst werden kann: auch sie sehen über alle Konten
hinweg.

Der Plattformanteil der Sicherung macht es richtig und sucht mit Eigentümer. Nur der
Modulanteil nicht.

**Wirkung heute.** Keine — es gibt ein Konto. **Am Tag X** sofort scharf, und zwar
in beide Richtungen: fremde Zeilen lesen und fremde Zeilen enteignen.

**Warum es trotzdem oben steht.** Es ist die **einzige Stelle, an der die eine Regel
des Hauses nicht trägt**, und sie wird nicht umgangen, sondern gar nicht gestellt.
Ein Satz Code und ein Test — und der Posten ist für immer erledigt. Wer ihn
liegenlässt, muss am Tag des zweiten Kontos daran denken.

**Zu tun.** Jede Suche nach einer vorhandenen Zeile auf den Eigentümer einschränken.
Dazu ein Test mit **zwei** Benutzern: heute prüft keiner den Import über eine
Kontogrenze hinweg — beim Export schon.

**Aufwand.** Stunden, plus der Test.

---

## 3 — Beim Löschen bleiben die Dateien liegen

✅ **Erledigt:** `modules/scripts/backend/signals.py` löscht die Datei einer `Recording` und
einer `ScriptFile`, wenn ihre Zeile geht — auch über eine Kaskade vom Skript oder Abschnitt
her, und erst nach dem Commit, damit ein abgebrochenes „Alles ersetzen" seine Dateien behält.
Die Word-Vorlage geht mit der letzten Fassung, die auf sie zeigt. Für den Bestand:
`manage.py cleanup_media` listet Dateien ohne Zeile auf, `--delete` löscht sie. Fünf neue
Tests in `test_media.py`. Im echten Bestand fand der Befehl drei solche Aufnahmen (9,1 MB) —
gelöscht ist nichts, das entscheidet der Betreiber. Darunter der Befund, wie er vorher stand.

**Was.** Eine einzelne Aufnahme zu löschen räumt auf: Datei und Zeile verschwinden.
Ein Skript oder einen Abschnitt zu löschen räumt **nur die Datenbank**. Die
Kaskaden greifen wie gedacht, aber die Dateien auf der Platte löscht niemand mit —
es gibt keine Signale, kein Aufräumwerkzeug und keinen Wartungsbefehl. Dasselbe gilt
für die Word-Vorlagen und für das Leeren beim Ersetzen aller Daten.

Die Oberfläche sagt dabei: „Das Skript und sein Lernfortschritt werden dauerhaft
entfernt."

**Wirkung heute.** Selbstschaden, und zwar zweifach. Der Platz ist der kleinere Teil.
Der grössere: **die App behauptet etwas Falsches über das Löschen** — an der Stelle,
an der Vertrauen am meisten zählt. Wer eine Aufnahme seiner eigenen Stimme löscht,
weil er sie weghaben will, wird falsch beraten.

**Zu tun.** Eine Stelle, die beim Entfernen einer Zeile auch ihre Datei entfernt, und
die auch dann greift, wenn nicht die Datei gelöscht wird, sondern ihr Vorfahr. Dazu
ein Wartungsbefehl für das, was schon liegengeblieben ist.

**Aufwand.** Ein halber Tag mit Test.

---

## 4 — Es gibt keinen Betriebsstand

**Ein Posten, nicht sechs.** Fehlersuchmodus an, Signierschlüssel im Quelltext mit
„unsicher" im Namen, keine erlaubten Hostnamen, Sitzungs- und Rückfragekeks ohne
Verschlüsselungszwang, kein HTTPS, keine zweite Einstellungsdatei. Das ist kein
schlecht gesicherter Betrieb, sondern **eine Entwicklungsaufstellung** — und als
solche in Ordnung.

**Wirkung heute.** Null. Am ersten Tag im Netz: alles gleichzeitig.

**Und es ist zugleich ein Funktionsriegel.** Ohne HTTPS gibt kein Browser Mikrofon
oder Kamera frei. Video, Handy und die Anrufliste hängen alle daran.

**Zu tun.** Steht schon im [Betriebsplan](../v1-1/betrieb.md) und wird hier nicht
gedoppelt. Dieser Eintrag existiert, damit der Posten in der Sicherheitsliste nicht
fehlt — nicht, um ihn ein zweites Mal zu planen.

**Aufwand.** 2–3,5 Tage, siehe dort.

---

## 5 — Keine Begrenzung von Abfragen, Änderungen und Löschungen

✅ **Erledigt:** `/api/db/<tabelle>` liefert höchstens 10 000 Zeilen; liefe eine Abfrage
darüber, antwortet der Server mit einem Satz statt einer abgeschnittenen Liste — still
fehlende Abschnitte wären schlimmer als keine Grenze. Ändern und Löschen ohne Filter werden
abgelehnt (`user_id` zählt nicht als Filter, das Eigentum filtert ohnehin); ausgenommen sind
Tabellen mit einer Zeile je Konto (`user_settings`), weil der Helligkeitsumschalter so
schreibt. Das Frontend schreibt nirgends ohne Filter — geprüft an allen Aufrufen. Sieben
Tests in `core/backend/database/test_db_api_limits.py`. Darunter der Befund, wie er vorher
stand.

**Was.** Drei Dinge, die zusammengehören:

- Es gibt **kein Standardlimit** auf Ergebnismengen. Eine Abfrage ohne Angabe liefert
  alle Zeilen des Benutzers.
- Eine **Änderung ohne Filter** trifft alle Zeilen der Tabelle, die dem Benutzer
  gehören.
- Eine **Löschung ohne Filter** ebenso.

**Wirkung heute.** Selbstschaden, kein Fremdzugriff — die Grenze trägt. Aber es ist
kein Netz dazwischen: eine abgeschnittene Adresse, ein Fehler beim Zusammenbauen
einer Abfrage, und eine Tabelle ist leer.

**Zu tun.** Ein Standardlimit mit Obergrenze, und eine Weigerung bei filterloser
Änderung oder Löschung. Beides im gemeinsamen Datentor, also einmal für alle Module
und auch für jedes künftige.

**Aufwand.** Stunden.

---

## 6 — Hochgeladene Sicherungen werden inhaltlich nicht geprüft

✅ **Erledigt:** Vor dem ersten gelesenen Eintrag prüft der Import das Inhaltsverzeichnis mit
derselben Funktion wie die Plugin-Pakete (`check_archive` in
`core/backend/installer/manifest.py`, jetzt mit einstellbaren Grenzen): kein Pfad aus dem
Archiv heraus, keine symbolische Verknüpfung, keine unplausible Kompression, nicht mehr als
auf die Platte passt. Eine JSON-Sicherung, die ganz in den Speicher gelesen wird, darf
höchstens 256 MB gross sein. Sechs Tests in `core/backend/platform/test_account_import.py`,
fünf davon scheitern gegen den alten Code. Darunter der Befund, wie er vorher stand.

**Was.** Ein Sicherungspaket wird geöffnet und gelesen, ohne Prüfung auf Grösse,
Anzahl der Einträge, entpackte Grösse oder Pfadausbruch. Geprüft wird nur der Kopf
(Format und Fassung).

**Die Pointe:** genau diese Prüfungen sind **schon gebaut** — Pfadausbruch,
symbolische Verknüpfungen, Kompressionsverhältnis, Eintragszahl, und alles **vor**
dem ersten entpackten Eintrag. Sie hängen nur am anderen Tor, nämlich an den
Plugin-Paketen. Das Wissen ist im Haus und an der falschen Tür angebracht.

**Wirkung heute.** Selbstschaden — man lädt die eigene Datei hoch. Bei einem
Pfadausbruch wäre das Ziel allerdings nicht das eigene Konto, sondern die Maschine.

**Zu tun.** Dieselbe Archivprüfung vor dem Lesen einer Sicherung aufrufen. Der Code
ist da, es fehlt der Aufruf und eine Obergrenze für die reine JSON-Form.

**Aufwand.** Stunden.

---

## 7 — Die Beschreibung des Tors ist offen

✅ **Erledigt:** `/api/docs` und `/api/openapi.json` nur noch für Admins
(`docs_decorator=staff_member_required` in `core/backend/platform/api.py`). Ohne Anmeldung
und für gewöhnliche Konten: Umleitung auf die Admin-Anmeldung. Fünf Tests in
`core/backend/platform/test_api_docs.py`. Darunter der Befund, wie er vorher stand.

**Was.** Die ganze Leitung ist standardmässig geschlossen, mit einer gewollten
Ausnahme (Anmelden) und einer ungewollten: die erzeugte Beschreibung der
Schnittstelle ist ohne Anmeldung erreichbar.

**Wirkung heute.** Verrät die Form, keine Daten.

**Zu tun.** Hinter die Anmeldung legen oder im Betriebsstand abschalten.

**Aufwand.** Minuten. Der kleinste Posten der Liste — gehört genau deshalb erledigt,
bevor der Server steht.

---

## 8 — Das tote Schlüsselfeld: löschen, nicht absichern

✅ **Erledigt:** `AiProviderSettings` ist gelöscht — Modell, Admin-Eintrag, Import-Zweig
(Migration `0010`). Die Tabelle war in der laufenden Datenbank und in beiden
Sicherungskopien leer. Alte Sicherungen mit dem Abschnitt `ai_provider_settings` lesen sich
weiter; ein Schlüssel darin landet nirgends. Darunter der Befund, wie er vorher stand.

**Was.** Es gibt ein Modell für einen KI-Anbieter mit einem Schlüsselfeld im
Klartext. **Kein Code ruft je einen solchen Dienst auf** — es ist nicht einmal ein
Werkzeug für ausgehende Aufrufe vorhanden. Über die Leitung wurde die Tabelle
bewusst entfernt, nachdem sie den Schlüssel an jeden Browser gegeben hatte, der
danach fragte; das ist dokumentiert und per Test abgesichert. Geblieben sind das
Modell und ein Verwaltungsformular, das den Schlüssel als gewöhnliches Textfeld
zeigt.

**Wirkung heute.** Null — das Feld ist leer.

**Warum es trotzdem hier steht.** Ein totes Modell mit einem Geheimnisfeld wartet auf
seinen ersten Benutzer, der es in gutem Glauben füllt. Dann liegt ein Schlüssel im
Klartext in der Datenbank, in jeder Sicherungskopie der Datei und in jedem
Entwicklungsabzug.

**Zu tun.** Löschen. Ein nicht vorhandenes Feld braucht keine Verschlüsselung und
keine Dokumentation. Wenn die Fähigkeit später kommt, kommt sie mit einem Entwurf
für Geheimnisse — nicht mit einem Textfeld.

**Aufwand.** Minuten plus eine Migration.

---

## 9 — Freies Gestaltungs-CSS: eine Entscheidung, nicht heute

**Was.** Im Design-Editor kann man freies CSS eingeben. Es wird **ungeprüft** in die
Seite gehängt, zweimal — einmal davon durch das Startskript, also **vor der
Anmeldung**. Das ist **kein** Ausführen von fremdem Code: der Inhalt landet als Text
in einem Stilelement, und Stilausdrücke gibt es in heutigen Browsern nicht mehr.
Aber eine Adresse darin öffnet eine Verbindung zu einem beliebigen Host.

**Wirkung heute.** Praktisch null. Das Feld füllt genau eine Person — der
Eigentümer. Wer sich selbst eine Adresse ins eigene CSS schreibt, hat sich
entschieden.

**Am Tag X.** Sobald das Feld aus einer eingelesenen Sicherung, von einem zweiten
Benutzer oder von einem Plugin gefüllt werden kann, ist es ein ungeprüfter Kanal
nach draussen — und einer davon läuft, bevor irgendetwas geprüft ist.

**Zu tun.** Nichts, bis einer dieser drei Fälle eintritt. Dann eine Entscheidung:
Adressen herausfiltern, oder das Feld auf das eigene Konto beschränken und beim
Einlesen einer fremden Sicherung verwerfen.

Der Notausgang gegen ein unbrauchbar gemachtes Design ist gebaut und bleibt. Er ist
gegen *Unbrauchbarkeit* gedacht, nicht gegen *Verbindungen*.

**Aufwand.** Eine Entscheidung, kein Posten.

---

## Was ausdrücklich keine Posten sind

Damit niemand sie „behebt": keine Rollen, kein Teilen, keine Teams, keine
Selbstregistrierung, der Admin sieht alle Zeilen aller Benutzer, und ein Plugin
bekommt alles. Das sind **Entwurfsgrenzen**. Die Begründungen stehen in
[`konzept.md`](../../konzept/index.md) unter „Was bewusst so ist".
