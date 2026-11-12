# Lizenzen, Einrichtung und zwei Sprachen

**Stand:** 18. Oktober 2026. Gehört zu [Core 1.3](index.md).

Gewünscht am 18. Oktober 2026:

1. eine Seite in den Einstellungen, auf der man die Lizenzen lesen kann, mit einer deutschen
   Kurzfassung;
2. eine Bestätigung der Lizenz beim Einrichten, bevor die Software genutzt wird. Die
   Kurzfassung steht dort als Punkte mit Überschrift und kurzem Text, ein Knopf zeigt die
   ganze Lizenz groß;
3. die Software auf Deutsch und Englisch.

## Entschieden

| Frage | Entscheidung |
|---|---|
| Wofür Gebühren? | **Nur für die Marke.** Der Code bleibt AGPL-3.0-or-later: ändern, kommerziell nutzen und für andere betreiben sind frei. Wer **WebSuite markenmäßig** nutzt, also als eigenen Produktnamen („WebSuite Cloud"), mit Logo oder als „offizieller Partner", braucht eine Markenlizenz ([ADDITIONAL-TERMS.md](../../../licenses/ADDITIONAL-TERMS.md) 7(e), [Markenrichtlinie](../../../licenses/TRADEMARKS.md), [Open Source und Marke](repositories.md#open-source-und-marke)). Eine Gebühr entsteht nur durch einen Vertrag, nie durch Hosten oder sachliche Nennung ([Partnermodell](../../../licenses/COMMERCIAL-LICENSING.md)). |
| Wer bestätigt, wann? | Ein Administrator, **einmal je Installation**, in der Einrichtung beim ersten Start. Je Fassung: ändert sich die Kurzfassung, fragt die Einrichtung neu. |
| Wie viel Englisch jetzt? | **Mechanik und Core.** Die Module folgen je mit einer eigenen Version. |

**Was die Bestätigung rechtlich ist.** Die AGPL verbietet Gebühren auf den Code
(Abschnitt 10). Nach Abschnitt 9 muss sie niemand annehmen, um die Software auszuführen. Die
Zustimmung hält deshalb fest, dass die Bedingungen gelesen sind, vor allem die zur Marke.
Die Kurzfassung ersetzt die Lizenz nicht; es gilt der volle Text.

## Lizenzen und Einrichtung

✅ **Erledigt** (18. Oktober 2026):

- **Einstellungen → Über**
  ([`LicenseSettings.svelte`](../../../core/frontend/platform/license/LicenseSettings.svelte)):
  - die Kurzfassung in sieben Punkten (Lizenz, Ändern, kommerziell, für andere betreiben,
    Marke, Hinweise, Gewährleistung);
  - die drei Volltexte;
  - wer wann welche Fassung bestätigt hat;
  - die fremden Komponenten.

  Der Fuß jeder Seite verlinkt dorthin. ADDITIONAL-TERMS 7(b) verweist jetzt darauf statt
  auf „Info".
- **Volltexte:** Der Server liefert sie aus den Dateien im Repository aus
  (`/api/license/text/<name>`), es gibt keine Kopie:
  - `LICENSE` und `COPYRIGHT.md` an der Wurzel, denn dort erkennen Forgejo und Lizenz-Scanner
    die Lizenz;
  - in `licenses/` die Zusätze nach Abschnitt 7, die Markenrichtlinie (`TRADEMARKS.md`) und
    das Partnermodell (`COMMERCIAL-LICENSING.md`). Die beiden letzten sind Entwürfe vom
    18. Oktober 2026 und kamen als Erweiterung der Lizenz dazu.

  Der Dialog ist am Handy ganzseitig. Mit den neuen Texten wurde der Punkt „Marke" der
  Kurzfassung angepasst, und `LICENSE_VERSION` ist `2026-10-18.2`. Eine Einrichtung, die die
  erste Fassung bestätigt hat, fragt deshalb neu.
- **Einrichtung** `/einrichtung` ([`SetupPage.svelte`](../../../core/frontend/platform/SetupPage.svelte)):
  1. Sprache;
  2. Lizenz: Kurzfassung, „Ganze Lizenz lesen", Haken, „Zustimmen und weiter";
  3. fertig.
- **Sperre:** Bis die Lizenz bestätigt ist, leitet die Hülle Administratoren zur Einrichtung.
  Alle anderen sehen „Dieser Server wird noch eingerichtet". App-Umschalter, Steckplätze und
  Fenster fehlen so lange. Gespeichert wird in `DATA_DIR/license.json`
  ([`license.py`](../../../core/backend/platform/license.py), `LICENSE_VERSION`).
  Bestätigen darf nur `is_staff`.

**Offen:**

- **Schritte der Module:** libreworkspace 0.3 hängt Setup-Code, Apps und DNS als Schritte an
  ([libreworkspace 0.3](../../module/libreworkspace/roadmap/v0-3/index.md)). Davor muss die
  Einrichtung öffentlich werden, denn der Assistent läuft, bevor es ein Konto gibt
  ([Öffentliche Seiten](index.md#öffentliche-seiten)).
- **Sperre am Server:** Schlüssel und MCP sind heute nicht gesperrt. Sie setzen eine
  eingerichtete Installation voraus.
- **Quellcode-Link** (AGPL 13) auf der Lizenzseite, sobald das Repository öffentlich ist.

## Zwei Sprachen

✅ **Grundlage und Core erledigt** (18. Oktober 2026), siehe [Sprachen](../../frontend/sprachen.md):

- **Mechanik** `core/frontend/i18n/`, ohne Bibliothek, nach dem Vorbild des
  WebSuite-Assistenten:
  - `t(key, vars)` mit Rückfall auf Deutsch und auf den Schlüssel;
  - Texte je Bereich in `messages/`, Deutsch und Englisch nebeneinander;
  - ein Test, dass beide Sprachen dieselben Schlüssel und Platzhalter haben.
- **Sprache am Konto:** `user_settings.language` (leer = Browser), Abschnitt „Sprache" unter
  Darstellung, erster Schritt der Einrichtung. Eine Kopie im Browser setzt `lang` vor dem
  ersten Zeichnen.
- **Core auf DE/EN:** Kopfzeile, Anmeldung, Einstellungen, Einrichtung und Lizenz.
- **Module** bringen ihre Texte mit `messages` in `register()` mit, nur unter ihrer
  Kennung.

**Offen:**

- **Die Module.** Je eine Version in ihrer Roadmap:

  | Modul | Was |
  |---|---|
  | [Skript](../../module/skript/roadmap/index.md#englisch) | die meisten Texte des Produkts |
  | [CRM](../../module/crm/roadmap/index.md#englisch) | ✅ mit CRM 0.2 |
  | [Dashboard](../../module/dashboard/roadmap/index.md#englisch) | Widgets |
  | [Store](../../module/store/roadmap/index.md#englisch) | Katalog-Texte kommen aus `katalog.json` (zweisprachige Felder) |
  | [Desktop](../../module/desktop/roadmap/index.md#englisch) | Taskleiste, Fenster |
  | [libreworkspace](../../module/libreworkspace/roadmap/index.md#englisch) | Verwaltung; die Fehlercodes der Erweiterung übersetzt die Oberfläche |
- **Meldungen des Servers** bleiben vorerst deutsch. Später entweder `LocaleMiddleware` mit
  Übersetzungen in Django oder Fehlercodes, die die Oberfläche übersetzt (wie es die
  Erweiterung von libreworkspace schon vorsieht).
- **Die Doku** bleibt deutsch.
