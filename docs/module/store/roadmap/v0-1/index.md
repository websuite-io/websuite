# Store 0.1 — Module, Erweiterungen und Server-Apps installieren

**Status:** 🚧 gebaut, es fehlt das Katalog-Repository. Braucht [Core 1.3](../../../../roadmap/v1-3/index.md#store-erweiterungen-katalog):
Erweiterungen laden, Installieren aus dem Katalog, Store-Quellen.

Im Store lässt sich alles installieren, was es für modulstack.app gibt: **Module**,
**Erweiterungen** von Modulen und, wenn das Modul [libreworkspace](../../../libreworkspace/index.md)
eingeschaltet ist, die **Apps des Servers** (Nextcloud, Matrix …). Ohne libreworkspace gibt es
die Rubrik „Server-Apps“ nicht.

| Punkt | Status |
|---|---|
| [Katalog](#katalog) (`katalog.json` im Repository `websuite-io/modulstack-katalog`) | ✅ Format und Laden; das Repository fehlt noch |
| [Quellen](#quellen): modulstack.app-Katalog, Server-Apps aus libreworkspace | ✅ |
| [Oberfläche](#oberfläche): Bühne, Rubriken, Karten, Detailblatt, Installiert, Updates | ✅ |
| [Installieren, aktualisieren, deinstallieren](#installieren) über den Installer des Core | ✅ gebaut und getestet, im Browser noch nicht ausgeführt |
| Einstellungen → Module: Installieren zieht in den Store, dort bleiben Ein/Aus und Deinstallieren | ✅ (Erweiterungen seit 21.10.2026 in den Einstellungen ihres Moduls) |
| [Nur Module und Apps](#nur-module-und-apps): Erweiterungen kommen mit dem Modul | ✅ |

**Entschieden (17. Oktober 2026):**

- Der Store ist ein **eigenes Modul** (App „Store“).
- Die Pakete beschreibt **eine Datei `katalog.json`** in einem eigenen Repository, ein Kanal
  je Produkt.
- Den **Lader für Erweiterungen** baut der Core jetzt.
- Installieren geschieht **im Store**.
- Das Design ist ein **App-Store mit Bühne**.

## Katalog

`katalog.json`, ein Kanal je Produkt (die offene Ausgabe „Modulstack Workspace“ oder der
Marken-Build „WebSuite“). Die Adresse steht in `MODULSTACK_STORE_CATALOG`. Für die privaten
Repositories gibt es den Lese-Token `MODULSTACK_FORGEJO_TOKEN`.

```json
{
  "catalog": 1,
  "channel": "workspace",
  "packages": [
    {
      "kind": "module",
      "name": "ticket",
      "label": "Ticket",
      "summary": "Anfragen von Kunden in einem Postfach",
      "description": "…",
      "icon": "Ticket",
      "category": "Zusammenarbeit",
      "author": "OpenMoto",
      "homepage": "https://…",
      "screenshots": ["https://…/1.png"],
      "featured": true,
      "versions": [
        {"version": "0.1.0", "requires_core": ">=1.0.2,<2.0", "depends_on": [],
         "permissions": ["db"], "url": "https://…/ticket-0.1.0.zip", "sha256": "…",
         "changes": "Erste Fassung"}
      ]
    },
    {"kind": "extension", "module": "dashboard", "name": "zitat", "…": "…"}
  ]
}
```

Der Server lädt das Paket, vergleicht die SHA-256 mit dem Katalog und gibt es an den
Installer. Eine Signatur kommt mit 0.2 (Pakete von Dritten).

## Quellen

Eine Quelle ist ein Vertrag im Core (`storeSources`, wie Widgets und Fenster). Sie liefert
Einträge mit Art, Name, Symbol, Beschreibung und Zustand und kann installieren und entfernen.

- **modulstack.app** (aus dem Store selbst): Module und Erweiterungen aus `katalog.json`, dazu,
  was installiert ist.
- **Server-Apps** (aus libreworkspace): der Katalog von Libre Workspace mit Bedarf an RAM und
  Platte. Installiert wird als Aufgabe auf dem Server, der Fortschritt steht im Aufgaben-Center.

Der Store kennt libreworkspace nicht. Ist das Modul aus, gibt es seine Quelle nicht.

## Oberfläche

- **Entdecken:**
  - eine **Bühne** mit hervorgehobenen Paketen (`featured`)
  - darunter **Rubriken** als Chips (Alle, Module, Erweiterungen, Server-Apps) und Kategorien
  - **Karten** im Raster mit Symbol, Name, Art, Kurzbeschreibung und Zustand
    (Installieren / Installiert / Update)
- **Installiert** und **Updates** (mit Zähler) als eigene Reiter.
- **Detailblatt** von der Seite:
  - Beschreibung, Screenshots, Version und Änderungen
  - Rechte (`permissions`), Abhängigkeiten, Bedarf bei Server-Apps
  - Knopf mit Fortschritt
- Farbe je Art aus den Diagrammfarben des Designs. Am Handy eine Spalte, das Blatt als
  Vollbild.

## Installieren

| Art | Wie |
|---|---|
| Modul | Installer des Core (`install` aus dem Katalog, neu: `update`), danach Bauen und Neustart |
| Erweiterung | kommt im Paket ihres Moduls; ein einzelnes Paket nur über „Paket hochladen“, nicht aus dem Katalog |
| Server-App | `POST /api/libreworkspace/v2/apps/<id>/action/` als Aufgabe auf dem Server |

Abhängigkeiten, die fehlen, nennt der Store und bietet sie zuerst an.

✅ **Stand** (17. Oktober 2026): Der Store läuft mit beiden Quellen. Im Browser geprüft mit einem
Beispielkatalog und den echten Server-Apps aus der Dev-VM (37 Apps): Bühne, Rubriken, Suche,
Updates (`0.1.0 → 0.1.1`), Gesperrtes mit Grund, Detailblatt und Handy. Das Installieren
selbst ist durch Tests abgedeckt (Laden, Prüfsumme, Auftrag an den Installer, Token nur für
den Rechner des Katalogs). Im Browser ausgeführt wurde es nicht, weil es den Repo-Ordner
verändert. Beim Testen behoben: Ein Klick auf den Text einer Karte öffnete das Blatt nicht,
Bilder aus dem Portal von Libre Workspace fehlten (jetzt Ersatzsymbol), und Farbtöne
verschoben sich beim Mischen in oklch.

## Nur Module und Apps

✅ **Erledigt:** 21.10.2026 — Store zeigt keine Erweiterungen mehr, `/api/store/install` lehnt
ein Erweiterungspaket ab (409), das Detailblatt eines Moduls nennt seine Erweiterungen.

Gewünscht am 21. Oktober 2026 als Grundsatz ([Funktionen als Erweiterungen](../../../../konzept/erweiterungen.md)):
Erweiterungen kommen immer mit ihrem Modul und werden in dessen Einstellungen geschaltet. Im Store
stehen deshalb nur noch Module und Apps.

- **Katalog:** `GET /api/store/catalog` lässt Einträge mit `kind: "extension"` und installierte
  Erweiterungen weg; ein Modul bringt `extensions` mit (Namen; installiert die echten, sonst die
  aus dem Katalog).
- **Paket:** `pack-module` packt `extensions/` mit ein; `release-module` schreibt die Namen in den
  Katalog.
- **Oberfläche:** keine Rubrik „Erweiterungen“ mehr; im Detailblatt „Erweiterungen: …“.

