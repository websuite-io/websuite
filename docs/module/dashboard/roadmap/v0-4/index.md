# Dashboard 0.4 — Vorlagen teilen, Vorgabe je Gruppe

**Status:** ✅ fertig (Beta, 30.10.2026). Der erste Schritt auf dem [Weg zu 1.0](../v1-0/index.md).
Braucht Core [1.3.8](../../../../roadmap/v1-3-8/index.md) (Teilen mit Gruppen, Suche über alle Module,
Leistungstest, Hilfe-Verweis).

## Neu in dieser Version

- **Neu:** **Vorlagen teilen:** Unter „Seite → Vorlagen…“ eine Seite als Vorlage speichern, mit Gruppen teilen und Vorlagen anderer als neue Seite anlegen – mit Suche.
- **Neu:** **Startseite für eine Gruppe:** Administratoren (und wer das Recht dazu hat) machen eine geteilte Vorlage zur Startseite der Gruppe; neue Konten starten mit ihr, „Auf Vorgabe zurücksetzen“ holt sie zurück.
- **Neu:** **Hilfe:** Das „?“ in der Kopfzeile führt zur Anleitung „Die Startseite einrichten“.
- **Geändert:** **Keine erfundenen Zahlen in Vorlagen:** Die Vorlagen „Übersicht“, „Betrieb“ und „Kennzahlen“ zeigen nur noch echte Werte – Leads, fällige Übungen, Auswertungen, Erreichbarkeit.
- **Geändert:** **Widgets sagen, was fehlt:** Laden, leer, erst einrichten und Fehler sehen in allen Widgets gleich aus; bei Deck führt Administratoren ein Knopf zu den Verbindungen.
- **Geändert:** **Schneller mit vielen Widgets:** Ein Widget lädt erst, wenn es in die Nähe des sichtbaren Bereichs kommt.
- **Geändert:** **Ansage beim Entfernen:** Bildschirmleser hören, wenn ein Widget entfernt oder seine Größe im Menü geändert wird.
- **Behoben:** **Speichern fehlgeschlagen:** Die Meldung kommt als Hinweis unten rechts und auf Englisch, wenn die Oberfläche englisch ist.

### Backend

- **Neu:** **Tabelle `dashboard_templates`:** teilbar über den Baustein des Core, `default_since` nur mit dem Recht `dashboard.vorgabe` (auch beim Einspielen einer Sicherung), geprüft wie die Anordnung; in Sicherung, Suche, Leistungstest und Demo.
- **Behoben:** **Sicherheit:** Das Wetter hat dieselbe Bremse je Konto wie Dienste und Neuigkeiten; Fehler von Deck und Kalender nennen Konten ohne Adminrecht keine Einzelheiten der Verbindung.
- **Neu:** **Tests:** „aus heißt aus“ für alle sieben Erweiterungen, Vorlagen und Teilen, Demo, Logik der Vorlagen im Browser.

## Punkte

| Punkt | Status |
|---|---|
| Version und `stage` ehrlich (0.3.0 Beta) | ✅ |
| Vorlagen für Seiten, Teilen über `core.Share` | ✅ |
| Vorgabe je Gruppe, „Auf Vorgabe zurücksetzen“ | ✅ |
| Vorlagen ohne Beispielzahlen | ✅ |
| Zustände der Widgets einheitlich (`WidgetNotice`) | ✅ |
| Widgets laden erst sichtbar | ✅ |
| Hilfe „So geht’s“ und „?“ | ✅ |
| Review der Abrufe nach außen und des YAML-Imports | ✅ |

Erledigt: 30.10.2026.

## Review

Geprüft am 30.10.2026: Dienste, Neuigkeiten und Wetter fragen nur Ziele im Internet
(`public_only`; Dienste im eigenen Netz nur mit Freigabe eines Administrators), Dienste und Feeds mit
Gesamtfrist je Abruf und allen Umleitungen; der Router nur mit Sitzung. Der YAML-Import kennt keine
Tags, begrenzt Aliase und Größe, nimmt je Widget nur bekannte Felder und kein `__proto__`; der Server
prüft jede Anordnung und jede Vorlage auf Form, Grenzen und Adressen. Geteilt wird nur über den
Baustein des Core. Zwei Funde, beide behoben mit Test (Commit „Sicherheit: …“).
