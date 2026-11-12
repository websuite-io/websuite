# Version 1.3.11 — Blockeditor und Medien

**Status:** ○ geplant. Am 8.11.2026 aus [1.3.2](../v1-3-2/index.md) hierher verschoben, damit 1.3.2 mit dem
Gebauten (Editionen, Onboarding, signierte Releases) erscheinen kann. Was der Core für das Modul
[Learn](../../module/learn/index.md) braucht – Blockeditor und Medien im Core –, dazu die großen Vorhaben, die seit
1.3 offen sind. Die Pläne liegen weiter bei 1.3.2 bzw. 1.3.

| Punkt | Aufwand | Für | Status |
|---|---|---|---|
| [Ereignisspeicher](../v1-3/ereignisspeicher.md) — alles, was geschieht, allgemein festhalten; Grundlage für KPI und Zeiterfassung; Datenkatalog je Modul | 1–2 Wochen | KPI, Zeiterfassung | ○ aus [1.3](../v1-3/index.md) |
| [Verbindungen je Konto](../v1-3/index.md#verbindungen-je-konto) | 1–2 Tage | tickets (Nextcloud Talk), später Kalender und Mail | ○ aus [1.3](../v1-3/index.md) |
| [Demo auf dem eigenen Server](../v1-3/demo-server.md) — Helpdesk und Frappe CRM auf einem echten Libre Workspace, Aufgaben in Betrieb und Entwicklung | 1–2 Tage | Tickets, CRM, Libre Workspace | ○ aus [1.3](../v1-3/index.md) |
| [Testversion (Demo-Modus)](../v1-3/testversion.md) | ein bis drei Tage | Testversion | ○ aus [1.3](../v1-3/index.md) |
| [Apps: verbinden oder installieren](../v1-3/apps.md) — Docker-Installer, Kacheln wie die Module, Name und Logo änderbar | 1½–2 Wochen | ERPNext, Tickets (Nextcloud), Webseiten (Umami), alle | ○ aus [1.3](../v1-3/index.md) |
| [Module für Aufgaben, Apps als Anbieter](../v1-3/anbieter.md) — Kalender, Mail, Aufgaben, Dateien, Buchhaltung, HR; allein oder mit Nextcloud, Paperless-ngx, ERPNext, Google; Oberfläche eigen, im Fenster oder als Link | 4–6 Wochen | Kalender, Dateien, Mail, HR, Buchhaltung (ERPNext), Tickets | ○ aus [1.3](../v1-3/index.md) |
| [Datenzugriff der Module](../v1-3-2/datenzugriff.md) — unter Einstellungen → Module je Modul festlegen, auf welche Daten anderer Module es zugreift; fremden Code prüfen | 1–1½ Wochen (ohne Stufe 4) | alle Module, Store | ○ Konzept |
| [Blockeditor](../v1-3-2/blockeditor.md) — Blöcke mit Text in Abschnitten, Prüfung am Server (`blockdoc.py`) | 2–2½ Wochen | Learn, später Tickets, Projekt, Software-Doku | ✅ Schritte 1–4 und Palette fertig (Einbettungen, Rich Text später) |
| [Medien im Core](medien.md) — Ablage für Bilder, Video, Audio, Dateien; Rechte über das Modul, Ort je Datensatz | 3½–4 Tage | Learn, Blockeditor, später Skript | ✅ (11.11.2026) |
| [Sicherheitshinweise an alle Server](../v1-3-2/sicherheitshinweise.md) — signierte Hinweise abholen, warnen, auf Wunsch selbst aktualisieren | 4–6 Tage | alle Server, libreworkspace | ○ |
| [Voll-Sicherung](../v1-3-2/voll-sicherung.md), Stufen 2–5 — erstellen, einspielen, frischer Server, Libre Workspace | 1–1½ Wochen | alle, libreworkspace | ○ am 11.11.2026 aus [1.3.2](../v1-3-2/index.md); Stufe 1 (Format) kam mit 1.3.2 |
| [Einzel-Updates](../v1-3-2/einzel-updates.md): das Core-Paket signieren | ½–1 Tag | store, alle Server | ○ am 11.11.2026 aus [1.3.2](../v1-3-2/index.md) |
| [Core und WebSuite trennen](../v1-3-2/core-und-websuite.md), Rest von Stufe 4 — Libre-Workspace-Anmeldung, Installation (`get.sh`), Einrichtung nach `products/websuite/extensions/` | 1 Tag | WebSuite | ○ am 11.11.2026 aus [1.3.2](../v1-3-2/index.md); das Rechtliche kam mit 1.3.2 |

## Für Wissen in Learn

Was der Core für die Wissensdatenbank in [Learn](../../module/learn/wissen.md) (Learn 0.2/0.3) bauen muss:

| Punkt | Für | Status |
|---|---|---|
| Der KI-Chat nutzt auch die eigenen Werkzeuge (`MCP_TOOLS`) mit denselben Rechten wie `/mcp`, Änderndes erst nach Bestätigung | Learn 0.3, KI | ✅ (8.11.2026, kommt schon mit 1.3.2): `core/backend/platform/local_tools.py` – ein Weg für `/mcp` und den Chat; Quelle „WebSuite“ im Chat |
| [Volltext als Baustein](volltext.md) in `database/` (PostgreSQL, gespeicherte Spalte mit Sprache je Zeile, ergänzt die bisherige Suche) | Learn 0.2 | ○ Plan nach EGM-Prüfung (Fassung 2), gebaut mit Learn 0.2 |
| [Vektoren als Baustein](volltext.md#vektoren) (pgvector), Embeddings über eine OpenAI-kompatible Verbindung – eigener Plan | Learn 0.3 | ○ |
| Zugangsdaten der Verbindungen versiegelt speichern (`sealed.py`) | alle Quellen | ✅ (8.11.2026, kommt mit 1.3.2): `SealedTextField`, Migration `0035` verschlüsselt vorhandene; alter Klartext wird noch gelesen |

## Weitere Härtung

Aus dem Sicherheits-Review vom 21.10.2026 und der Prüfung vom 8.11.2026 – zusätzliche Schichten, keine offenen Lücken:

| Punkt | Status |
|---|---|
| Content-Security-Policy mit `script-src` für die App (SvelteKit `kit.csp`) | ○ |
| Python-Pakete mit Hashes (`pip install --require-hashes`), Werkzeuge für Tests getrennt | ✅ (8.11.2026): `requirements.in` → `requirements.txt` mit Hashes (`npm run pip:lock`), Doku-Pakete in derselben Auflösung, `requirements-dev.txt` für pytest und pip-tools; Server, Docker und Doku-Image installieren mit `--require-hashes` |
| Basis-Images per Digest und signierte Images | ○ |
| Store: Signatur für den Katalog des Betreibers als Vorgabe, Hinweis bei unsignierten Quellen | ○ |
| Weitere Härtung bei gespeicherten Verbindungen (Einzelheiten im lokalen Bericht) | ○ |
