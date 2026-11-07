# Historie

Plan. Wie bei [Einstellungen neu bauen](../../../../roadmap/v0-6/einstellungen.md): jeder Schritt ist für sich abschliessbar,
und nach jedem läuft die App.

Grundlage ist die [Notiz aus 0.6](../../../../roadmap/v0-6/index.md#ballast-entfernen):

> - Wann hab ich gelernt und mit welchem Erfolg
> - Wann benutze ich welche Version
> - Aufnahmen Speicher

Drei Sätze, drei sehr verschiedene Vorhaben. Der erste ist fast fertig, der
zweite ist blockiert, der dritte ist unklar. Das steht unten jeweils dabei.

---

## Das Dringendste zuerst

**Ein `PracticeAttempt` merkt sich nicht, gegen welche Fassung geübt wurde.**

`current_version` steht am `Script` und bedeutet „die Fassung, die *jetzt*
gilt". Wird eine neue Word-Runde importiert, wandert der Wert weiter — und
jeder Versuch von vorher sieht rückwirkend so aus, als wäre er gegen die neue
Fassung gelaufen.

Das ist die einzige Lücke in diesem Plan, die sich **nicht nachträglich
schliessen** lässt. Jeder Tag ohne diese Spalte ist ein Tag Historie, den es
später nicht gibt. Deshalb steht die Migration als Schritt 1 und nicht bei der
Oberfläche, zu der sie gehört.

```python
# backend/scripts/models.py, PracticeAttempt
# Die Fassung, gegen die geübt wurde - nicht die, die heute gilt.
# `current_version` am Skript wandert mit jedem Import weiter; ohne diese
# Spalte sähe jeder alte Versuch rückwirkend nach der neuesten Runde aus.
# Leer für alles, was vor dieser Spalte entstanden ist: unbekannt ist die
# Wahrheit, und eine geratene Fassung wäre schlimmer als keine.
script_version = models.CharField(max_length=40, null=True, blank=True, default=None)
```

Dasselbe für `DeliveryRun` — ein Vortragslauf gehört genauso zu einer Fassung.

---

## Was es schon gibt

Alles nachgesehen, nicht vermutet. Die Daten für „wann und mit welchem Erfolg"
liegen **vollständig** vor; es fehlt nur die Ansicht.

| Tabelle | Felder | Was daraus ablesbar ist |
|---|---|---|
| `practice_attempts` | `section`, `mode`, `channel`, `error_count`, `typed_text`, `completed_at` | jeder einzelne Versuch, mit Zeitpunkt, Übungsart und Fehlerzahl |
| `learning_progress` | `reliability_score`, `speech_score`, `clean_streak`, `cue_level`, `last_practiced`, `due_at`, `interval_min`, `lapses` | der **heutige** Stand je Abschnitt |
| `delivery_runs` | `script`, `metrics` (JSON), `created_at` | Vortragsläufe mit Tempo, Füllwörtern, Pausen |
| `script_versions` | `version`, `note`, `snapshot`, `file_path`, `created_at` | jede Word-Runde samt Textstand |
| `audio_/video_recordings` | `duration`, `file_size`, `mime_type`, `created_at`, `practice_attempt` | jede Aufnahme, mit Grösse und Zuordnung |

**Der entscheidende Unterschied:** `practice_attempts` ist ein *Verlauf* — eine
Zeile je Versuch, die stehen bleibt. `learning_progress` ist ein *Zustand* —
eine Zeile je Abschnitt, die überschrieben wird. Die Historie kann deshalb
beliebig weit zurück erzählen, *was passiert ist*, aber nicht, *wie sicher ein
Abschnitt vor drei Wochen sass*. Wer die Kurve des Zuverlässigkeitswerts über
die Zeit sehen will, braucht entweder eine zusätzliche Verlaufstabelle oder
eine Rückrechnung aus den Versuchen.

> **Entscheidung, die noch aussteht:** Kurve aus den Versuchen zurückrechnen
> (keine neue Tabelle, aber die Rechnung muss der heutigen Bewertung exakt
> folgen, sonst lügt die Kurve) — oder je Bewertung eine Zeile mitschreiben
> (ehrlich, aber eine Tabelle, die mit jedem Versuch wächst). Ich würde
> zurückrechnen: `modules/scripts/frontend/lib/review.ts` und `modules/scripts/frontend/lib/mistakes.ts` sind reine
> Funktionen und damit prüfbar, und eine Kurve, die nicht zum heutigen Wert
> passt, fiele sofort auf.

Angezeigt wird davon heute: `DeliveryReport` (ein Lauf), `RecordingsList`
(Aufnahmen je Abschnitt), `ScriptVersions` (die Runden). Es gibt **keine**
Seite, die über die Zeit blickt.

---

## Die drei Fragen aus der Notiz

### 1. „Wann hab ich gelernt und mit welchem Erfolg"

Daten vollständig da. Das ist reine Oberflächenarbeit — und der Schritt mit
dem besten Verhältnis von Aufwand zu Nutzen.

Vorschlag: eine Seite `/history` mit

- einem Kalender-Band („an diesen Tagen geübt, so viel"), wie ein
  Beitragsraster — die Frage „habe ich diese Woche überhaupt geübt?" ist die,
  die man täglich stellt;
- einer Liste der Sitzungen, absteigend, je Zeile Datum, Skript, Abschnitt,
  Übungsart, Fehlerzahl;
- Filtern nach Skript und Zeitraum.

Offen: Was ist eine „Sitzung"? `practice_attempts` kennt nur einzelne
Versuche. Mehrere Versuche innerhalb weniger Minuten als eine Sitzung zu
gruppieren ist eine Darstellungsregel, keine Datenänderung — sie gehört in
eine reine Funktion unter `utils/` und wird dort geprüft.

### 2. „Wann benutze ich welche Version"

**Blockiert, bis Schritt 1 läuft** — und erst dann kann die Antwort überhaupt
beginnen, sich zu füllen.

Danach beantwortbar: je Fassung, wie oft und wie erfolgreich damit geübt
wurde; und ob eine neue Runde die Sache besser oder schlechter gemacht hat.
Letzteres ist der eigentliche Gewinn: eine Formulierung, die sich schlechter
lernt als ihre Vorgängerin, sieht man sonst nicht.

Offen, und aus der Notiz nicht zu entnehmen: Meinen Sie mit „benutze" das
**Üben** gegen eine Fassung — oder das **Vortragen** draussen beim Kunden? Das
Zweite steht nirgends in den Daten und bräuchte eine eigene Eingabe („heute
gehalten, mit Fassung 1.3"). Das ist ein anderes Vorhaben als eine Auswertung.

### 3. „Aufnahmen Speicher"

Zu knapp, um daraus zu bauen. Mindestens drei verschiedene Dinge passen darauf:

| Lesart | Was zu tun wäre |
|---|---|
| **Wie viel Platz belegen die Aufnahmen?** | Fast fertig: `/api/account/export/estimate` summiert `file_size` bereits. Eine Übersicht je Skript wäre ein halber Tag. |
| **Aufräumen** | „Behalte je Abschnitt die letzten *n*", „lösche alles vor Datum X". Braucht Regeln und eine sehr klare Rückfrage — hier löscht man Dinge, die man nicht wiederbekommt. |
| **Wohin damit** | Aufnahmen aus dem Dateisystem auf einen anderen Ablageort. Das ist eine Betriebsfrage, kein Funktionswunsch. |

Die erste Lesart ist billig und offensichtlich nützlich. Die zweite würde ich
nicht ohne Ihre Regeln bauen. Die dritte gehört nicht in diesen Plan.

---

## Reihenfolge

Nach jedem Schritt läuft die App.

- [x] **1 — `script_version` an `practice_attempts` und `delivery_runs`.** Erledigt in
      [0.7](../v0-7/index.md#script_version-an-den-übungsversuchen); die Spalte ist `NULL`
      für alles von vorher (unbekannt), nicht leer.
      `AddField`, beide Spalten leer als Vorgabe, dazu in `tables.py`
      freigeben.

      Der Schreibweg ist kleiner als er klingt: eingefügt wird an **einer**
      Stelle, `logAttempt` in `modules/scripts/frontend/lib/progressStore.ts`. Dort kommt das Feld
      hinein, und `RunInput` bekommt es dazu; die drei Seiten, die ein
      `RunInput` bauen — `modules/scripts/frontend/pages/DuePracticePage.svelte`,
      `modules/scripts/frontend/pages/PracticePage.svelte`,
      `modules/scripts/frontend/pages/AudioPracticePage.svelte` — reichen
      `script.current_version` durch. Weil es ein Pflichtfeld in `RunInput`
      wird, meldet der Typprüfer jede Stelle, die es vergisst.

      **Keine Oberflächenänderung** — aber ab hier sammelt sich etwas an, das
      später nicht mehr zu beschaffen ist.
- [ ] **2 — Die Sitzungs-Gruppierung als reine Funktion.** `utils/history.ts`:
      aus Versuchen Sitzungen machen, je Tag zusammenzählen, Erfolg je Sitzung
      ableiten. Vitest, noch nirgends eingebaut — dasselbe Muster wie
      `settingsDraft.ts`.
- [ ] **3 — Seite `/history`, Reiter „Verlauf".** Kalender-Band und
      Sitzungsliste, mit `PageShell`. Liest nur, schreibt nichts.
- [ ] **4 — Filter und Skript-Sicht.** Nach Skript und Zeitraum, und je Skript
      ein Band. Hier zeigt sich, ob die Abfragen ohne Index reichen.
- [ ] **5 — Zuverlässigkeit über die Zeit.** Die Kurve, zurückgerechnet aus den
      Versuchen — mit einem Test, der prüft, dass der letzte Punkt der Kurve
      dem heutigen `learning_progress` entspricht. Ohne diesen Test ist die
      Kurve eine Behauptung.
- [ ] **6 — Fassungen gegeneinander.** Je Fassung Versuche, Fehlerquote und
      Dauer bis „sitzt". Erst sinnvoll, wenn Schritt 1 ein paar Wochen
      gesammelt hat.
- [ ] **7 — Speicherübersicht.** Belegter Platz je Skript und je Abschnitt,
      auf Grundlage dessen, was `/export/estimate` schon rechnet.
- [ ] **8 — Aufräumregeln.** Erst nach Ihrer Antwort, welche Regel gelten soll.

---

## Risiken

1. **Die Kurve darf nicht lügen.** Wird der Zuverlässigkeitswert aus den
   Versuchen zurückgerechnet, muss die Rechnung der heutigen Bewertung folgen —
   sonst zeigt die Historie einen anderen Verlauf, als die App ihn gegangen
   ist. Deshalb der Abgleich gegen `learning_progress` als Test in Schritt 5.
2. **`learning_progress` kennt keine Vergangenheit.** Eine Zeile je Abschnitt,
   überschrieben. Wer das übersieht, baut eine Kurve, die nur einen Punkt hat.
3. **Abfragen über alle Versuche wachsen.** Heute ein paar hundert Zeilen, in
   zwei Jahren zehntausend. `PracticeAttempt.Meta` setzt nur
   `ordering = ["-completed_at"]` — das ist eine Sortierung, **kein Index**.
   Vor Schritt 4 nachsehen, nicht danach.
4. **Zeitzonen.** `USE_TZ = True`, alles liegt in UTC. Ein Kalender-Band
   gruppiert nach *lokalen* Tagen — wer um 00:30 übt, erwartet den Eintrag am
   richtigen Tag. Die Umrechnung gehört in den Browser, nicht in den Server.
5. **Leere Historie sieht kaputt aus.** Ein Konto ohne Versuche braucht einen
   Satz, der erklärt statt eine leere Fläche zu zeigen.

---

## Verifikation

```
npm run check          # 0 Fehler, 0 Warnungen
npm run test
npm run build
npm run audit:palette
cd backend && .venv/bin/python -m pytest scripts
```

**Neue Tests:**

- `utils/history.ts` — Sitzungs-Gruppierung: zwei Versuche in fünf Minuten sind
  eine Sitzung, zwei im Abstand von drei Stunden sind zwei; Tagesgrenze lokal,
  nicht in UTC
- Rückgerechnete Kurve — der letzte Punkt entspricht dem heutigen
  `learning_progress` (der Test aus Risiko 1)
- Backend: `script_version` wird beim Anlegen eines Versuchs übernommen und ist
  für alte Zeilen leer

---

## Was ich für diesen Plan nicht entscheiden konnte

Zwei Fragen, die den Zuschnitt ändern und die ich nicht raten möchte:

1. **„Wann benutze ich welche Version"** — Üben gegen eine Fassung (fällt aus
   Schritt 1 heraus) oder Vortragen beim Kunden (braucht eine eigene Eingabe)?
2. **„Aufnahmen Speicher"** — Übersicht, Aufräumen oder Ablageort?

Schritt 1 ist von beiden unabhängig und sollte unabhängig davon bald laufen.
