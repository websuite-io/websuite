# Store 0.2 — In WebSuite enthalten, Community-Quellen

**Status:** 🚧 Beta (30.10.2026), gebaut und getestet. Entschieden am 30.10.2026 mit [Core 1.3.9 — Ein Repository](../../../../roadmap/v1-3-9/index.md);
braucht Core 1.3.9 (eingebaute Module erkennen, Herkunft eines Pakets). Ersetzt den bisherigen Plan
„Öffentliche Pakete von Dritten: Signatur, Prüfung“.

Die Module der WebSuite liegen im selben Repository wie der Core und kommen mit dem Update der
WebSuite. Der Store lädt sie nicht mehr aus einem Katalog; er zeigt sie als **„In WebSuite
enthalten“** und schaltet sie ein und aus. Alles andere kommt aus **Community-Quellen**, die ein
Administrator hinterlegt — deutlich als fremd markiert, mit Herkunft.

## Neu in dieser Version

- **Neu:** **In WebSuite enthalten:** Module der WebSuite zeigt der Store mit Schalter Ein/Aus; ein deinstalliertes richtet „Einrichten“ wieder ein. Ihre Updates kommen mit der WebSuite.
- **Neu:** **Community-Quellen:** unter Store → Einstellungen einen Katalog oder ein Git-Repository hinterlegen; jeder Tag ist eine Version.
- **Neu:** **Herkunft:** fremde Module tragen das Abzeichen „Community“, das Detailblatt nennt die Quelle.
- **Neu:** **Signatur je Quelle** und nachts automatisch aktualisieren, nur mit Signatur.
- **Geändert:** **Der Store hat Einstellungen** in einer Seitenleiste; ZIP hochladen steht auch dort.

### Backend

- **Neu:** **`sources.py`:** Quellen in `DATA_DIR/store-sources.json`; Abrufe nur `https://`, `public_only`, ohne Weiterleitungen, mit Größengrenzen.
- **Neu:** **Git:** Tags über die API von Forgejo/Gitea, GitHub und GitLab, Archiv des Tags neu gepackt, Inhaltsprüfsumme je Tag gemerkt, `.websuite/paket.sig`.
- **Geändert:** **Router nur mit Sitzung** (`session_only`) - kein API-Schlüssel, keine Demo.

## Punkte

| Punkt | Status |
|---|---|
| [Eingebaute Module](#eingebaute-module): „In WebSuite enthalten“, Ein/Aus, Hinweis statt Update, wieder einrichten | ✅ |
| [Quellen hinterlegen](#quellen-hinterlegen): Einstellungen des Store, nur Admin, frisch angemeldet, nur Sitzung, nicht in der Demo | ✅ |
| [Katalog-Adresse](#katalog-adresse) (`katalog.json`, Signatur je Quelle wahlweise oder Pflicht) | ✅ |
| [Git-Repository](#git-repository) (Forgejo/Gitea, GitHub, GitLab — Tags als Versionen, Archiv des Tags) | ✅ |
| [ZIP hochladen](#zip-hochladen) — wie bisher, mit Herkunft „Hochgeladen“ | ✅ |
| [Automatische Updates je Quelle](#automatische-updates-je-quelle) — nur auf Tags, nur mit Signatur | ✅ |
| [Prüfungen](#prüfungen): derselbe Installer für jeden Weg, Namen der WebSuite abgelehnt | ✅ |
| Sicherheit: SSRF, keine Weiterleitungen, Zip-Slip und Bomben, Signatur; Tests, Review | ✅ |

## Eingebaute Module

- Eingebaut ist, was `product.json` unter `modules` nennt. Karte und Detailblatt zeigen
  „In WebSuite enthalten“, die Version aus dem Baum und einen Schalter Ein/Aus (wie Einstellungen →
  Module). Kein Herunterladen, kein „Aktualisieren“ — der Hinweis „Kommt mit dem Update der
  WebSuite“.
- Ist ein eingebautes Modul deinstalliert, bietet der Store **Einrichten** an: der Code liegt im
  Baum, der Installer trägt es ein und baut neu.
- Kanal je Modul gibt es nur noch für Community-Module.

## Quellen hinterlegen

Einstellungen des Store (`/store/einstellungen`, `settingsHref`): Liste der Quellen mit Art,
Adresse, Signatur und automatischen Updates; „Quelle hinzufügen“ im Dialog; Entfernen. Gespeichert in
`DATA_DIR/store-sources.json`. Hinterlegen, ändern und entfernen nur Administratoren, frisch
angemeldet, nur mit Sitzung (der Router des Store ist `session_only`), auf einer Demo gesperrt.
Eine Quelle aus der Umgebung (`MODULSTACK_STORE_CATALOG`) erscheint dort fest, als „vom Betreiber“.

## Katalog-Adresse

`https://…/katalog.json` im bekannten Format (`catalog: 1`, [Store 0.1](../v0-1/index.md#katalog)).
Nur `https://`, abgerufen mit `public_only` (keine Ziele im eigenen Netz), keine Weiterleitungen.
Signatur `katalog.json.sig` daneben, geprüft gegen den Schlüssel der Quelle (eine Zeile
`ssh-ed25519 …`) oder, ohne eigenen Schlüssel, gegen `core/keys/allowed_signers`. Je Quelle
wählbar: Signatur nur anzeigen oder verlangen. Pakete im Katalog nur aus dem Netz, SHA-256 Pflicht.

## Git-Repository

Ein öffentliches Repository, das **ein** Modul enthält (`module.json` an der Wurzel):

- **Versionen** sind Tags der Form `v1.2.3` oder `1.2.3` (auch `-beta.N`), gelesen über die API des
  Hosts (Forgejo/Gitea `/api/v1`, GitHub `api.github.com`, GitLab `/api/v4`).
- **Beschreibung** aus `module.json` des Tags (Datei roh vom Host).
- **Paket** ist das Archiv des Tags (`…/archive/<tag>.zip`, `codeload.github.com`, `…/-/archive/…`) —
  kein git auf dem Server. Der Server prüft das Archiv vor dem Entpacken, nimmt den einen Ordner
  darin als Wurzel und packt ohne versteckte Dateien neu.
- **Prüfsumme:** die Inhaltsprüfsumme jedes Tags wird beim ersten Einspielen gemerkt; ändert sich
  ein Tag danach, lehnt der Store ab.
- **Signatur** (wenn verlangt): `.websuite/paket.sig` im Tag, eine SSH-Signatur über die
  Inhaltsprüfsumme (`npm run module:package -- … --sign`), geprüft gegen den Schlüssel der Quelle.

## ZIP hochladen

Bleibt (Store-Kopf und Einstellungen → Module). Ein hochgeladenes Modul trägt die Herkunft
„Hochgeladen“ und erscheint wie die anderen Community-Module.

## Automatische Updates je Quelle

Schalter je Quelle. Nachts (nach dem Fenster des Core) reiht der Store die Updates der Module dieser
Quelle ein — nur aus Tags bzw. Katalogversionen im Kanal, nur wenn die Quelle **eine Signatur
verlangt** und sie gültig ist. Jedes Update läuft mit dem Rückweg des Installers.

## Prüfungen

Jeder Weg — Katalog, Git, ZIP, Store-API — endet im selben Installer (`enqueue_package`): Archiv
vor dem Entpacken, `module.json` nach den Regeln des Starts, `requires_core`, `depends_on`,
`npm_dependencies`, Rechte (`permissions`). Dazu: Name eines eingebauten Moduls → abgelehnt;
Erweiterungspakete nur für Community-Module, nicht aus Quellen.

Erledigt (30.10.2026): `modules/store/backend/sources.py`, `api.py` (Quellen, Einrichten, Herkunft),
`updates.py` (nur Community, nachts je Quelle), Oberfläche `StoreLayout`, `SettingsPage`, Karten und
Detailblatt. Tests: `test_sources.py` (Rechte, frische Anmeldung, nur Sitzung, Demo, Adressen,
eigenes Netz, Weiterleitung, kein Token, Git mit Tags, veränderter Tag, Zip-Slip, Bombe, Name der
WebSuite, Signatur, Werkzeug und Store rechnen gleich), `test_api.py`, `look.test.ts`.

**Review (30.10.2026), behoben mit Test:** die Webseite eines Pakets stand roh im `href` (jetzt
`safeHref`); die Adresse des Betreiber-Katalogs stand in der Herkunft jedes Eintrags; was an einer
Quelle klemmt, sahen alle Konten. Bewusst so: Bilder (`screenshots`) aus fremden Katalogen lädt der
Browser vom fremden Rechner; nur öffentliche Repositories (kein Token je Quelle).
