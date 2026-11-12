# Einzel-Updates: Core, Module und Erweiterungen

**Stand:** Plan vom 22. Oktober 2026. Gehört zu [Core 1.3.2](index.md). Baut auf
[Update-Kanäle](../v1-3/kanaele.md) (Core 1.3), [Repositories](../v1-3/repositories.md) und dem
[Store](../../module/store/index.md) auf.

!!! note "Seit 30.10.2026 nur für Community-Module – siehe [1.3.9 — Ein Repository](../v1-3-9/index.md)"
    Die Module der WebSuite liegen im Repository der WebSuite und kommen mit deren Update; der Store
    lädt sie nicht mehr einzeln. Kanal je Modul, Updates finden, nachts automatisch und das
    Wiedereinspielen nach einem Update gelten weiter — für Module aus Community-Quellen.

**Gewünscht (22.10.2026):** Einmal installieren — danach kommen Updates **je Bestandteil**: der
Core, jedes Modul, jede Erweiterung für sich, sobald eine neue Version erscheint. Heute gibt es
eine große Beta, in die alles hineinkommt. Alpha, Beta und Release gelten weiter; jedes Paket
sagt, welchen Core es mindestens braucht und auf welchem es zuletzt getestet wurde.

**Entschieden (22.10.2026):**

- **Neubau auf dem Server.** Nach einem Modul-Update baut der Server die gemeinsame Oberfläche
  neu, wie der Store es heute schon tut (Node ist installiert, 1–3 Minuten). Das ersetzt für
  Module den Grundsatz „gebaut wird nie auf dem Server“; der Core kommt weiter fertig gebaut.
  Vorgebaute Module, die zur Laufzeit laden, sind eine mögliche spätere Stufe — nicht geplant.
- **Kanal des Servers, je Modul änderbar.** Der Kanal unter Einstellungen → Updates gilt für
  Core, Module und Erweiterungen; einzelne Module lassen sich abweichend stellen (etwa CRM auf
  Beta, alles andere Release). Erweiterungen folgen ihrem Modul.

## Was ein Paket über sich sagt

| Feld | In | Bedeutung | Prüfung |
|---|---|---|---|
| `version` | module.json, extension.json | `0.7.0` — die Stufe steht nicht hier, sondern im Tag | wie heute |
| `stage` | beide | `alpha`, `beta` oder `release` (Vorgabe) — **neu: `alpha`** | Abzeichen in Store und Info |
| `requires_core` | beide | Bereich, in dem es läuft: `">=1.3.3,<2.0"` | **hart**: außerhalb lädt und installiert es nicht (wie heute) |
| `tested_core` | beide, **neu** | die höchste Core-Version, auf der es getestet wurde: `"1.7.0"` | **weich**: läuft der Server mit einem neueren Core, steht „nicht mit Core 1.8 getestet“ daneben |
| `requires_module`, `tested_module` | extension.json (`tested_module` **neu**) | dasselbe gegenüber dem eigenen Modul | wie oben |

Beim Freigeben setzt das Werkzeug `tested_core` auf den Core, gegen den gerade getestet wurde —
niemand pflegt das von Hand.

## Versionen und Kanäle

- **Tags je Paket** mit Stufe: im Core-Repository `crm-v0.7.0-beta.2` (heute schon `crm-v0.6.0`
  ohne Stufe), im eigenen Repository des Moduls `v0.7.0-beta.2`. **Erweiterungen** kommen mit
  ihrem Modul (Grundsatz der Projektregeln): eine geänderte Erweiterung ist eine neue Version des
  Moduls, kein eigenes Paket (geändert am 22.10.2026 gegenüber dem ersten Entwurf). Die
  Regel für „neueste Version im Kanal“ ist dieselbe wie beim Core (`platform/channels.py`).
- **Katalog** (`katalog.json`): Versionen mit Stufe (`0.7.0-beta.2`), je Version `requires_core`,
  `tested_core`, Prüfsumme; Erweiterungen bekommen eigene Einträge mit `requires_module`.
- **Kanal je Modul:** `update.json` bekommt neben `channel` die Abweichungen
  (`"modules": {"crm": "beta"}`); der Store zeigt und ändert sie je Modul.

## Updates finden und einspielen

1. **Finden:** der Zeitplan `store.updates` fragt den Katalog (alle paar Stunden und nachts); je
   installiertem Paket die neueste Version im Kanal, deren `requires_*` passt. Einstellungen →
   Updates listet Core, Module und Erweiterungen mit installiert / neu / Kanal / „getestet mit“ —
   und was neu ist (`news` im Katalog, aus „Neu in dieser Version“ der Roadmap des Moduls).
2. **Einspielen** über den vorhandenen Installer (`core/backend/installer/`): prüfen, entpacken,
   Oberfläche **einmal** neu bauen, migrieren, Probestart, tauschen, sonst Rückweg. Mehrere
   Updates in einem Lauf: erst Core, dann Module, dann Erweiterungen, ein Neubau am Ende.
3. **Automatisch:** mit „nachts automatisch“ auch die Module und Erweiterungen, je mit eigenem
   Rückweg. Ein Core-Update wartet, solange ein installiertes Modul den neuen Core nicht
   zulässt (`requires_core`) — die App sagt, welches.
4. **Core-Update erhält die Module:** heute setzt `git checkout <tag>` den ganzen Baum samt
   `modules/` zurück, und die vorgebaute Oberfläche kennt nur die Module des Core-Pakets. Danach
   stellt der Updater die installierten Pakete in ihrer Version wieder her (aus `modules.json`
   und dem Paket-Zwischenspeicher, als Dienst-Benutzer) und baut die Oberfläche neu.

## Sicherheit

- Einspielen bleibt **heikel**: von Hand nur Administratoren, frisch angemeldet, nicht mit
  API-Schlüssel; der Installer läuft als Dienst-Benutzer, nie als root.
- Sobald Updates **automatisch** kommen, reicht die Prüfsumme aus demselben Katalog nicht mehr:
  Pakete und Katalog werden **signiert**, der öffentliche Schlüssel steht im Core
  ([Store 0.2](../../module/store/roadmap/index.md)); ohne gültige Signatur nichts automatisch.

## Stufen

| Stufe | Was | Aufwand | Status |
|---|---|---|---|
| 1 | Angaben: `tested_core`, `tested_module`, `stage` mit `alpha`; Prüfung beim Start und Installieren, Hinweis „nicht getestet mit …“ in Info und Store | ½–1 Tag | ✅ |
| 2 | Versionen mit Stufe in Core, Katalog und Werkzeug: `module:release -- <name> alpha\|beta\|stable`, `tested_core` automatisch ins Paket; Erweiterungen mit ihrem Modul | 1–2 Tage | ✅ |
| 3 | Kanal je Modul (`update.json` → `modules`), der Store wählt die beste Version im Kanal | 1 Tag | ✅ |
| 4 | Updates finden und in Einstellungen → Updates zeigen; je Paket und „alle“ einspielen (nacheinander, Zeitplan `store.updates`) | 2 Tage | ✅ |
| 5 | Nachts automatisch je Bestandteil, Reihenfolge Core → Module → Erweiterungen, Core wartet auf passende Module | 1–2 Tage | ✅ |
| 6 | Core-Update stellt die installierten Pakete wieder her und baut neu | 1–2 Tage | ✅ |
| 7 | Signierte Pakete und Katalog ([Store 0.2](../../module/store/roadmap/index.md)) — Voraussetzung für Stufe 5 bei Paketen von außen | 1–2 Tage | ✅ Katalog |

✅ **Erledigt** (22.10.2026), Stufe 1: `activation.py` liest `tested_core`/`tested_module` (Form
1.2.3, sonst startet es nicht) und `stage` mit `alpha`; `untested(laufend, getestet)` für den
Hinweis. Info (`/api/info`: `stage`, `tested_core`, `untested`) und Store (`testedCore`, `untested`,
Abzeichen „Alpha“) zeigen es; der Katalog prüft dieselben Felder; der Doku-Bau kennt „(Alpha)“.
Tests: `registry/test_activation.py` (`test_getestet_mit_kern`, Stufen).

✅ **Erledigt** (22.10.2026), Stufe 2: `activation.parse_version`/`version_key` verstehen
`1.2.3-beta.4` (für `requires_core` zählt `1.2.3`, sortiert Alpha < Beta < Release), der Katalog
nimmt solche Versionen; `release-module.mjs` zählt Vorabversionen (`nextPrerelease`), gibt
`stable` nur von einer Beta mit gleichem Stand heraus und schreibt Version, Stufe und
`tested_core` ins Paket (`packModule(…, { manifest })`). Das Werkzeug erkennt `websuite` als
Core-Repository. Tests: `releaseModule.test.ts`, `test_versionen_mit_stufe`, Store.

✅ **Erledigt** (22.10.2026), Stufe 3 (seit 24.10.2026 in `platform/update_state.py`; die Endpunkte sind die Erweiterung `core.updates`): `updates_api.module_channels`/`channel_for`/
`set_module_channel` (Abweichungen in `update.json` → `modules`; „Kanal speichern“ des Servers
lässt sie stehen; root liest sie nicht). Der Store bietet nur Versionen im Kanal des Moduls an
(`catalog.in_channel`, `best_version(…, channel)`) — ein Server auf Release sieht keine Beta.
`PUT /api/store/channel/{modul}` (Administrator, frisch angemeldet), im Detail des Stores ein
Wähler „Kanal: wie der Server / Release / Beta / Alpha“. Tests: `modules/store/backend/test_api.py`.

✅ **Erledigt** (22.10.2026), Stufe 4: `modules/store/backend/updates.py` — `available()` (je
installiertem Modul die neueste passende Fassung im Kanal), Warteschlange `DATA_DIR/store-updates.json`,
Zeitplan `store.updates` (jede Minute, solange etwas wartet; der Installer kennt nur einen Auftrag
zur Zeit, jedes Update läuft mit seinem eigenen Rückweg). `GET /api/store/updates`,
`POST /api/store/updates` (`{"keys": […]}` oder `{"all": true}`; Administrator, frisch angemeldet).
Unter Einstellungen → Updates der Abschnitt „Module“ (Platz `updates.packages`, gefüllt vom
Store). Noch baut jedes Update die Oberfläche neu — „ein Neubau für alle“ ist offen.
Tests: `modules/store/backend/test_api.py`.

✅ **Erledigt** (22.10.2026), Stufe 5: Ist „Nachts automatisch aktualisieren“ an, reiht der
Zeitplan `store.updates.nightly` nach dem Fenster des Core (4:15–5:45, einmal je Nacht) alle
Updates der Module ein; `store.updates` spielt sie nacheinander ein. Lässt ein installiertes Modul
die neueste Core-Version nicht zu (`requires_core`), setzt die App `hold` in `update.json`
(`updates_api.refresh_hold`, stündlich `core.updates.hold` und beim Öffnen der Seite) — der
root-Updater wartet dann **nachts** (`--auto`), „Jetzt aktualisieren“ geht weiter; die Seite nennt
die Module. Wirkt auf einem Server erst mit der neuen root-Kopie von `update.sh`
([Betrieb](../../backend/betrieb.md#härtung-der-dienste)). Tests: `test_channels.py`,
`test_deploy_haertung.py`, Store.

✅ **Erledigt** (22.10.2026), Stufe 6: Der Installer legt jedes erfolgreich eingespielte Paket in
`DATA_DIR/packages/` ab (`installer/kept.py`, vergessen beim Deinstallieren). Das Core-Update
checkt mit `--force` aus (geänderte Moduldateien halten es nicht mehr auf), spielt danach als
Dienst-Benutzer jedes gemerkte Paket wieder ein, das neuer ist als das im Baum, und baut die
Oberfläche dann neu statt die vorgebaute zu nehmen; auch beide Rückwege stellen sie wieder her.
Ohne Django, vor dem Laden der Module; jedes Paket wird erneut geprüft (`check_archive`). Wirkt mit
der neuen root-Kopie von `update.sh`. Tests: `installer/test_kept.py`, `test_deploy_haertung.py`.

✅ **Erledigt** (22.10.2026), Stufe 7: Signiert wird der **Katalog** (er nennt die Prüfsumme jedes
Pakets) mit einer SSH-Signatur (Entscheidung: SSH statt minisign, der private Schlüssel bleibt auf
dem Mac). `core/backend/platform/signatures.py` prüft mit `ssh-keygen -Y verify` gegen
`core/keys/allowed_signers` (Zweck `modulstack-katalog`); der Store lädt `katalog.json.sig` mit,
nachts spielt er nur aus einem gültig signierten Katalog ein, von Hand mit Hinweis;
`MODULSTACK_STORE_REQUIRE_SIGNATURE=1` verlangt sie immer. Das Werkzeug signiert beim Freigeben
(`MODULSTACK_SIGNING_KEY`), `npm run katalog:sign` von Hand. Anleitung:
[Katalog signieren](../../backend/module-verwalten.md#katalog-signieren). Tests: Store
(gültig, verändert, falscher Zweck, verlangt), `signCatalog.test.ts`.

**Noch zu tun (Betreiber):** Schlüssel anlegen und in `core/keys/allowed_signers` eintragen — bis dahin
ist kein Katalog signiert, und nachts spielt kein Server Module von selbst ein.

**Offen:** auch das Core-Paket (`websuite-prebuilt.tar.gz`) signieren und im root-Updater prüfen.

**Offen (Entscheidung):** In `modulstack-crm-modul` ist `main` kein Vorfahr des heutigen Stands —
die Verläufe sind auseinandergelaufen (vermutlich beim Umzug nach `websuite`). Das Werkzeug pusht
dort deshalb nichts. Entweder die Modul-Repositories einmal neu aufsetzen (heutigen Stand als
neuen `main`) oder die Module erst mit der echten Trennung veröffentlichen.

**Fertig, wenn** ein Server nach einmaliger Installation ein neues Dashboard-Modul (Beta) nachts
von selbst einspielt, während der Core auf Release bleibt, und die Info-Seite zu jedem Paket
Version, Kanal und „getestet mit Core“ zeigt.
