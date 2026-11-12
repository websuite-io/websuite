# Onboarding je Modul

**Stand:** Plan vom 7. November 2026. Gehört zu [1.3.8](index.md) (was die Module für 1.0 brauchen).
🚧 in Arbeit – Gerüst, Übungsmodus, Einstellungen und das CRM als erstes Modul sind gebaut (7.11.2026).

**Gewünscht:** Jedes Modul hat ein Onboarding. Wer ein Modul zum ersten Mal öffnet, sieht eine
**Checkliste** mit den ersten Schritten – etwa im CRM „Einen Kunden anlegen“, „Mail-Konto verknüpfen“. Jeder sieht
nur die Schritte, die er mit seinen Rechten auch tun darf: Administratoren und wer alle Rechte an der App hat,
sehen alles; wer nur Kunden anlegt, sieht nur das. Einen Schritt kann man **echt** tun oder **üben** – dann wird
nichts gespeichert. Schritte können auf Lektionen im [Learn-Modul](../../module/learn/index.md) verweisen, und
in den Einstellungen lässt sich das Onboarding jederzeit neu starten.

Der Core baut das einmal als **Core-Erweiterung** `core.onboarding`. Die Module melden nur ihre Schritte an –
der Core kennt kein Modul.

## Begriffe

| Begriff | Was |
|---|---|
| **Schritt** | eine Aufgabe in einem Modul: Titel, Ziel (Seite), Recht, woran er als erledigt gilt, optional Lektion |
| **Checkliste** | die Schritte eines Moduls, die der Benutzer mit seinen Rechten tun darf, in fester Reihenfolge |
| **Üben** | ein Schritt im Übungsmodus: die Seite verhält sich wie sonst, aber nichts wird gespeichert und nichts geht nach außen |
| **Fortschritt** | je Benutzer und Schritt: offen, erledigt (echt oder geübt), übersprungen |

## Was der Benutzer sieht

- **Beim ersten Öffnen eines Moduls** unten rechts ein kleines Feld „Erste Schritte im CRM – 0 von 4“ mit
  Fortschrittsring; ein Klick öffnet die Checkliste als Seitenblatt (Milchglas wie die Menüs). Es stört nicht:
  schließen heißt „später“, es kommt beim nächsten Öffnen des Moduls wieder, bis alles erledigt oder
  übersprungen ist.
- **Ein Eintrag der Checkliste** zeigt Titel, Statuspunkt mit Tooltip (offen, erledigt, geübt) und rechts zwei
  Knöpfe: **Los** (primär, führt zur Seite und hebt die Stelle hervor) und **Üben** (nur bei Schritten, die
  Daten anlegen). Die Erklärung steht im Tooltip (`InfoHint`), nicht als Absatz. Hat der Schritt eine Lektion,
  gibt es einen Symbolknopf „Lektion“ (Buch, `ghost` mit `Hint`).
- **Erledigt** wird ein Schritt von selbst, sobald der Benutzer die Aufgabe tut (das Modul meldet es) – dazu
  ein Toast „Erledigt: Einen Kunden anlegen“. Manche Schritte hakt man selbst ab („Ich habe es gelesen“).
- **Übungsmodus:** ein breiter Streifen oben „Übungsmodus – nichts wird gespeichert“ mit **Beenden**, solange er
  läuft; Speichern zeigt den Toast „Geübt – nicht gespeichert“, die Liste danach wieder den echten Stand.
- **Einstellungen → Mein Konto → Onboarding:** je Modul Fortschritt und **Neu starten**; oben **Alles neu
  starten**. Administratoren sehen unter **Einstellungen → Module → Onboarding**, welche Module eins anbieten,
  schalten es je Modul ab und sehen den Fortschritt im Team (nur Zahlen je Schritt, keine Inhalte).
- **Handy (390 px):** die Checkliste als Blatt von unten, die Knöpfe untereinander.

## Wie ein Modul Schritte anmeldet

Im Frontend in `register()`:

```ts
onboarding: [
  { id: 'crm.kunde-anlegen', title: 'crm.onboarding.kunde', href: '/crm/kunden/neu',
    right: 'crm.organisationen.write', practice: true, learn: 'crm/kunden-anlegen', order: 10 },
  { id: 'crm.mail-verknuepfen', title: 'crm.onboarding.mail', href: '/crm/einstellungen',
    admin: true, order: 20 }
]
```

- `id` beginnt mit der Kennung des Moduls (wie die Schritte der Einrichtung); Schritte einer **Erweiterung**
  tragen deren Kennung (`crm.gespraeche.…`) und verschwinden, wenn sie aus ist („aus heißt aus“).
- `right` ist ein Recht aus `register_right` (das Recht, ohne das die Seite ohnehin nichts speichern ließe),
  `admin: true` nur für Administratoren. Ohne beides sieht ihn jeder, der das Modul sehen darf.
- **Erledigt melden** im Backend nach dem echten Speichern: `onboarding.complete(user, "crm.kunde-anlegen")`
  (Core, `core.backend.registry`), oder als Regel `register_onboarding_check("crm.kunde-anlegen", lambda user: …)`
  für Dinge, die schon vor dem Onboarding da waren (Mail-Konto verknüpft).
- Texte über `t()`, Deutsch und Englisch in den `messages` des Moduls.

Die Reife-Prüfung je Modul ([oben](index.md#reife-prüfung-je-modul)) bekommt eine Zeile „Onboarding: mindestens
ein Schritt“ – damit fällt auf, welchem Modul es fehlt.

## Üben, ohne zu speichern

Der Übungsmodus geht den **normalen Weg** – dieselbe Seite, dieselbe API, dieselben Prüfungen und Rechte – und
verwirft am Ende alles:

- Die Seite schickt im Übungsmodus den Kopf `X-Modulstack-Practice: 1`. Eine Middleware des Core führt die
  Anfrage in einer Transaktion aus und rollt sie zurück (wie der Probelauf beim [Import](index.md#import-aus-csv-und-excel)).
  Die Antwort ist echt (Nummer, Feldfehler), gespeichert ist nichts.
- **Nichts geht nach außen:** Ereignisse und Signale sind stumm (wie beim Anlegen der Demodaten), der
  HTTP-Client des Core (`core.backend.outbound`) verweigert, Mails gehen nicht raus, Dateien werden nicht
  abgelegt (Hochladen ist im Übungsmodus aus). Automationen, Webhooks, MCP laufen nicht an.
- **Nur Schreiben über die API mit Sitzung**; mit API-Schlüssel, im Portal und bei heiklen Endpunkten
  (`require_recent_login`) gibt es keinen Übungsmodus – der Kopf wird dort abgelehnt, nicht ignoriert.
- Seiten, die mehrere Anfragen nacheinander brauchen (erst anlegen, dann öffnen), zeigen im Übungsmodus das
  Ergebnis der ersten Antwort und führen zurück zur Checkliste, statt einen gespeicherten Datensatz zu öffnen.
- Ein Test je Modul mit `practice: true`: Schritt im Übungsmodus ausführen, danach ist die Tabelle unverändert
  und nichts wurde gesendet.

**Echtes Beispiel:** Wer lieber echte Daten anlegt, nimmt **Los**. Für eine leere Installation bietet die
Checkliste eines Moduls zusätzlich **Beispieldaten anlegen** an (nur Administratoren), aus den vorhandenen
Demodaten des Moduls (`register_demo_data`) – sichtbar markiert und mit einem Knopf wieder entfernbar.

### Beispieldaten im Betrieb (8.11.2026)

Die Demodaten sind für eine Demo-Instanz gebaut; im Betrieb gilt strenger (`core/backend/platform/samples.py`):

- **Nur Neues in den eigenen Tabellen** des Moduls. Jede schreibende Abfrage geht durch eine Prüfung
  (`connection.execute_wrapper`): einfügen und ändern nur dort (und im Verlauf je Feld), löschen nie, keine bestehende
  Zeile ändern, nichts nach dem Speichern (`on_commit`). Will der Anbieter mehr, wird alles zurückgerollt und die
  Checkliste meldet „Für dieses Modul gibt es keine Beispieldaten im Betrieb“.
- **Ruhig und ohne Außenwelt:** keine Ereignisse an Regeln und Webhooks, nichts im Ereignisspeicher (Kennzahlen bleiben
  echt, `event_log.paused`), kein HTTP und keine Mail (`practice.sealed`, wie beim Üben).
- **Angelegt vom Dienstkonto „Beispieldaten“:** zuständig bleibt der Administrator, im Feld „angelegt von“ steht das
  Dienstkonto – so hakt kein Beispiel die ersten Schritte eines Menschen ab.
- **Entfernen löscht genau, was entstand** (aufgezeichnet je Modell), endgültig. Hängt Echtes daran – ein echter
  Kontakt an einem Beispielkunden, auch im Papierkorb, oder ein Eintrag in seiner Chronik –, bleibt alles stehen und
  die Meldung nennt die Zahl.
- Ein Modul baut auf den Beispielen eines anderen auf (Tickets auf dem CRM) über deren gemerktes Ergebnis.

Stand am 8.11.2026 mit allen Modulen der WebSuite: **CRM, Leistungen, Projekte, Webseiten, KPI, Automationen, KI**
legen Beispieldaten an. **Abgelehnt** (wollen mehr als die eigenen Tabellen): Kunden-Portal (Konten mit Passwort),
Mail (Verbindung), Dashboard und Desktop (Einstellungen von Konten), Kampagnen (Leads im CRM), Skript und Tickets
(neue Gruppe), Bausteine (Vorlagen im Projekt). Die Knöpfe stehen in der Checkliste (Administratoren) und unter Mein
Konto → Onboarding → Für alle Konten (entfernen).

## Verknüpfung mit Learn

- Ein Schritt nennt mit `learn` eine Lektion (`<kurs>/<lektion>`). Ist das [Learn-Modul](../../module/learn/index.md)
  da und darf der Benutzer die Lektion sehen, zeigt die Checkliste den Knopf „Lektion“; sonst nicht.
- Learn meldet dafür einen Anbieter in seinem `public/` an; der Core fragt nur „gibt es zu diesem Schlüssel eine
  Lektion?“ – er kennt Learn nicht.
- In Learn umgekehrt: ein Kurs „Erste Schritte“ je Modul kann die Schritte des Onboardings als Aufgaben
  einbinden; eine erledigte Aufgabe hakt den Schritt ab und umgekehrt ([Learn](../../module/learn/roadmap/index.md)).

### Gelernt beim Bauen (7.11.2026)

- **Der Übungsmodus endet nur mit „Beenden“.** Eine Seite schickt oft mehrere Anfragen – im CRM erst die
  Prüfung auf Dubletten, dann das Anlegen. Endete er nach der ersten geübten Antwort, liefe die zweite echt;
  so ist es im ersten Durchlauf passiert. „Beenden“ führt zurück zur Seite des Schritts und öffnet die Checkliste,
  denn was eben „angelegt“ wurde, gibt es nicht.
- **Ein Modul meldet seine Pfade fürs Üben an** (`register_practice`), wenn es nicht nur über `/api/db/` schreibt –
  das CRM etwa `/api/crm/people` und `/api/crm/duplicates/`. Andere Pfade lehnt der Übungsmodus ab (409), statt
  sie echt laufen zu lassen.
- **Erledigt per Prüfung:** das Anlegen über `/api/db/` kennt kein Modul-Ereignis; das CRM meldet deshalb
  `register_onboarding_check` („hat das Konto selbst eine Organisation angelegt?“). `complete_onboarding_step`
  bleibt für eigene Endpunkte der Module.
- Das Onboarding selbst fragt mit `X-Modulstack-Practice: 0` – das Abhaken ist immer echt.
- **Erweiterungen, die an Signalen hängen** (Ticket-Mail, Nextcloud Deck, Helpdesk), schreiben einen Auftrag in
  die eigene Tabelle und schicken erst nach `on_commit` – im Übungsmodus fällt beides weg. Das ist die Regel für
  jede neue Erweiterung: nie im Signal selbst nach außen.

## Daten

| Tabelle | Inhalt |
|---|---|
| `core_onboarding_onboardingprogress` | Benutzer, Schritt (`id`), Stand (`done`, `practiced`, `skipped`), wann |
| `core_onboarding_onboardingmodule` | je Modul: Onboarding an oder aus (Administrator) |

Der Fortschritt eines gelöschten Kontos geht mit. Neu starten löscht nur den Fortschritt. Er steht in der
Sicherung des Kontos (`onboarding_progress`, ✅ 7.11.2026); ob ein Modul für alle aus ist, nicht – das gehört dem
Administrator.

## Sicherheit

- Die Checkliste filtert nach Rechten **nur zur Anzeige**; ob gespeichert werden darf, entscheidet wie immer die
  API. Ein Schritt gibt kein Recht.
- Den Fortschritt ändert nur der Benutzer selbst (und `complete` im Backend); Administratoren sehen nur Zahlen.
- Übungsmodus siehe oben: dieselben Prüfungen, kein Weg nach außen, nicht mit API-Schlüssel, Test je Modul.

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| `core.onboarding`: Anmelden der Schritte (`onboarding` in `register()`), Filter nach Rechten, Fortschritt (Tabelle, API), `complete_onboarding_step` und `register_onboarding_check` | 1 Tag | ✅ (7.11.2026) |
| Oberfläche: Knopf „Erste Schritte“ unten rechts, Checkliste als Blatt, Toast bei „erledigt“ und „geübt“; Fotos hell/dunkel bei 390 und 1280 px | 1 Tag | ✅ (7.11.2026) |
| Hervorheben der Stelle auf der Seite: `target` im Schritt, `data-onboarding` am Element (Knopf „Neu“ in CRM, Ticket, Projekt, Leistungen, Skript), Rahmen für 4 s, ohne Bewegung bei „weniger Bewegung“ | ½ Tag | ✅ (7.11.2026) |
| Übungsmodus: Middleware mit Rückrollen (`platform/practice.py`), Ereignisse stumm, `outbound` gesperrt (`PracticeBlocked`), Mail angehalten (`PracticeMailBackend`), Hochladen aus, nur angemeldete Pfade (`register_practice`), nur mit Sitzung; Streifen oben, endet nur mit „Beenden“ | 1½ Tage | ✅ (7.11.2026, Tests: `test_practice.py`) |
| Einstellungen: Mein Konto → Onboarding (neu starten) | ½ Tag | ✅ (7.11.2026) |
| Für alle Konten an/aus je Modul (Administrator, frisch angemeldet) – unter Mein Konto → Onboarding, Abschnitt „Für alle Konten“ (`/api/onboarding/modules/{name}`, Tabelle `core_onboarding_onboardingmodule`) | ½ Tag | ✅ (7.11.2026) |
| Fortschritt im Team: je Modul „x % erledigt“ für Administratoren, nur Zahlen (`/api/onboarding/team`); Module zählen alle Konten auf einmal (`who` in `register_onboarding_check`), sonst zählt nur Abgehaktes; Mitarbeiter = aktive Konten ohne Portal | ½ Tag | ✅ (7.11.2026) |
| [Beispieldaten](#beispieldaten-im-betrieb-8112026) aus `register_demo_data` auf Knopf, markiert und entfernbar | ½ Tag | ✅ (8.11.2026): `platform/samples.py`, `/api/onboarding/samples`, Dienstkonto „Beispieldaten“; Tests `test_samples.py`, `modules/crm/backend/test_beispieldaten.py`, Browser-Test `beispieldaten.browser.mjs` |
| Anbieter für Lektionen (Learn), Knopf „Lektion“ | Stunden | ○ braucht [Learn 0.1](../../module/learn/roadmap/v0-1/index.md) |
| Reife-Prüfung: Zeile „Onboarding“ (gelb ohne ersten Schritt, System-Module ausgenommen); Kriterium im [Weg zu 1.0](../../module/weg-zu-1-0.md#kriterien-für-10) | Stunden | ✅ (7.11.2026) |
| CRM: Organisation, Kontakt, Wiedervorlage (üben, erledigt per Prüfung), Einstellungen (nur Administratoren) | Stunden | ✅ (7.11.2026) |
| Ticket (anlegen – üben; antworten; Einstellungen), Projekt (Projekt, Aufgabe – üben; Einstellungen), Leistungen (Produkt, Leistung – üben), Skript (anlegen – üben; Einstellungen); erledigt per Prüfung | Stunden | ✅ (7.11.2026, Tests: `test_onboarding_tickets.py`, alle Prüfungen in `test_onboarding.py`) |
| Antworten im Ticket und Kommentare an Aufgaben üben: Muster mit Platzhaltern in `register_practice` (`/api/tickets/{ticket_id}/comments`) | Stunden | ✅ (7.11.2026) |
| CRM: Postfach verknüpfen – ein Schritt der Erweiterung `crm.mail` (nur mit ihr, nur für Administratoren), erledigt, sobald es ein Postfach gibt | Stunden | ✅ (7.11.2026) |

**Fertig, wenn** ein neuer Mitarbeiter mit nur dem Recht „Kunden anlegen“ im CRM genau diesen Schritt sieht,
ihn übt, ohne dass etwas gespeichert oder gesendet wird, ihn danach echt erledigt und abgehakt sieht, und
ein Administrator dasselbe Modul mit allen Schritten sieht und das Onboarding in den Einstellungen neu startet.
