# Store

**Aktuelle Version:** v0.2.0 (Beta)

**Status:** 🚧 Version 0.2 (Beta) · **Art:** App (`/store`, Einstellungen `/store/einstellungen`) · Code: [`modules/store/`](../../../modules/store/)

Alles, was sich installieren lässt, an einer Stelle: **Module** — die der WebSuite („In WebSuite
enthalten“) und die aus **Community-Quellen** — und, wenn das Modul
[libreworkspace](../libreworkspace/index.md) eingeschaltet ist, die **Apps des Servers**.
**Erweiterungen** stehen seit dem 21.10.2026 nicht mehr einzeln hier: Sie kommen mit ihrem Modul
und werden in dessen Einstellungen geschaltet ([Grundsatz](../../konzept/erweiterungen.md)). Das
Detailblatt eines Moduls nennt sie unter „Erweiterungen“. Was geplant ist: [Roadmap](roadmap/index.md).

## In WebSuite enthalten und Community

Seit Store 0.2 ([Core 1.3.9 — Ein Repository](../../roadmap/v1-3-9/index.md)):

- **In WebSuite enthalten** ist jedes Modul aus `product.json` → `modules`. Die Karte sagt es unter
  dem Namen, statt eines Knopfes steht dort ein **Schalter Ein/Aus** (wie Einstellungen → Module).
  Das Detailblatt nennt „Updates: kommen mit dem Update von WebSuite“; Herunterladen, Aktualisieren,
  Kanal und Entfernen gibt es hier nicht. Ist ein solches Modul deinstalliert, bietet der Store
  **Einrichten** an — der Code liegt im Baum.
- **Community** ist alles andere, mit Abzeichen „Community“ und der **Herkunft** im Detailblatt: der
  Name der Quelle (verlinkt, nur über `safeHref`), „hochgeladen“ oder „vom Betreiber“. Ein Modul
  aktualisiert sich nur aus der Quelle, aus der es kam; ein hochgeladenes gar nicht von selbst.
- Nennt eine Quelle den Namen eines Moduls der WebSuite, bietet der Store es nicht an — der Baum
  gewinnt; der Installer lehnt ein solches Paket ohnehin ab.

## Community-Quellen

Unter **Store → Einstellungen** (nur Administratoren; Hinzufügen, Ändern, Entfernen mit frischer
Anmeldung; nicht mit API-Schlüssel, nicht in der Demo). Gespeichert in `DATA_DIR/store-sources.json`.
Eine neue Quelle wird einmal geladen und nur gespeichert, wenn das geht.

| Art | Adresse | Versionen | Paket | Prüfung |
|---|---|---|---|---|
| **Katalog** | `https://…/katalog.json` | Einträge im Katalog | Adresse aus dem Katalog (nur `https://`) | SHA-256 aus dem Katalog; Signatur `katalog.json.sig` je Quelle anzeigen oder verlangen |
| **Git-Repository** | `https://github.com/…`, `https://gitlab.com/…` oder Forgejo/Gitea (`https://host/besitzer/repo`) | Tags `v1.2.3` (auch `-beta.N`), die neuesten fünf, Beschreibung aus `module.json` des Tags | Archiv des Tags vom Host (kein git auf dem Server), ein Ordner darin ist die Wurzel, ohne versteckte Dateien neu gepackt | Inhaltsprüfsumme je Tag beim ersten Einspielen gemerkt (ein geänderter Tag wird abgelehnt); Signatur `.websuite/paket.sig` wenn verlangt |
| **ZIP** | hochladen (Store-Kopf, Einstellungen) | die im Paket | die Datei | wie jedes Paket; Herkunft „hochgeladen“ |

- **Schlüssel je Quelle:** eine Zeile `ssh-ed25519 AAAA… name` (nur diese Form, keine Optionen).
  Ohne eigenen Schlüssel gilt für Kataloge `core/keys/allowed_signers`.
- **Nachts automatisch** je Quelle — nur, wenn sie eine Signatur verlangt. Dann reiht der Store nach
  dem Fenster des Core die Updates ihrer Module ein, jedes mit dem Rückweg des Installers.
- **Abrufe:** nur `https://`, nur Ziele im Internet (`public_only`), **keine Weiterleitungen**,
  Größengrenzen vor dem Lesen, nie ein Token. Der Katalog des Betreibers
  (`MODULSTACK_STORE_CATALOG`) bleibt, wie er war: darf eine Datei auf dem Server sein, bekommt
  `MODULSTACK_FORGEJO_TOKEN`, folgt „Nachts automatisch aktualisieren“; seine Adresse sieht nur der
  Administrator.
- **Erweiterungen** aus fremden Quellen gibt es nur als eigenes Modul mit `depends_on`
  ([Eigene App](../../konzept/eigene-app.md)); Erweiterungen eines Moduls der WebSuite kommen mit ihr.

## Wie er aussieht

- **Rahmen:** Seitenleiste mit *Store* und *Einstellungen* (Community-Quellen, ZIP hochladen).
- **Kopf:** die Reiter *Entdecken · Installiert · Updates* (mit Zähler), die Suche und für
  Admins „Katalog neu laden“ und „Paket hochladen“ (.zip, ein Modul).
- **Bühne:** empfohlene Pakete (`featured`), eines nach dem anderen. Sie wechseln alle acht
  Sekunden, halten an, solange die Maus darauf ist, und lassen sich mit den Punkten wählen.
  Zuerst kommt, was der eigene Katalog empfiehlt.
- **Rubriken:** Alle, Module, Server-Apps (je mit Zähler), darunter die Kategorien.
- **Karten:**
  - Symbol, Name, Art, „In WebSuite enthalten“ oder „Community“, ein Satz, Version (bei Updates `alt → neu`)
  - **Beta** neben dem Namen, solange die Fassung nicht abgeschlossen ist — auf der Karte und im
    Detailblatt (dort auch an der Version). Die Angabe kommt aus `stage` in `module.json` (beim
    Paket mit in den Katalog, `npm run module:package`; bei Git aus dem Tag); fehlt sie im Katalog,
    gilt die des installierten Moduls.
  - ein Knopf: *Installieren*, *Aktualisieren*, *Einrichten*, *installiert* oder *gesperrt* (mit Grund) —
    bei Modulen der WebSuite der Schalter Ein/Aus
- **Detailblatt** von der Seite:
  - Beschreibung, Screenshots, „Neu in …“, Version, Bedarf
  - die Rechte in Worten (`db` → „eigene Tabellen in der Datenbank“)
  - Installieren, Aktualisieren, Öffnen, Entfernen
- **Fortschritt:** Läuft eine Installation, zeigt der Store die Schritte des Installers. Am
  Ende startet der Server neu, und die Seite lädt neu.
- **Server-Apps installieren** öffnet dasselbe App-Fenster wie Server → Verwaltung (Rückfrage,
  Hardware-Warnung, Fortschritt); die Quelle stellt dafür `present()`. Führt der Server keine
  Aufgaben aus (nicht eingerichtet, Aufgaben-Dienst steht), sagt das ein Hinweis oben im Store
  (`notice()`), und die Erweiterung lehnt den Auftrag ab, statt ihn ewig warten zu lassen.
- **Server-Apps sichtbar installieren:** oben „Läuft gerade“ mit den Stufen Warteschlange →
  Installation → Fertig, einem Balken, dem Schritt, der gerade läuft (letzte Zeile des
  Protokolls), und dem Protokoll zum Aufklappen; auf der Karte Balken und Schritt statt des
  Knopfes. Am Ende eine Meldung unten rechts. Auch nach dem Neuladen: was auf dem Server noch
  läuft, holt der Store wieder herein. Vertrag dafür in `store.ts`: `watch(taskId)` und
  `taskFor(item)` einer Quelle (`StoreTaskState`).
- **Pflichtmodule** (`required` in `product.json`, heute Dashboard, Desktop und Store) haben
  kein „Entfernen“. Der Server lehnt ihr Deinstallieren ab, abschalten lassen sie sich unter
  Einstellungen → Module.
- **Vom Dashboard aus:** „Hinzufügen“ → „App installieren“ öffnet den Store als Fenster. Nach
  einer Installation lädt die ganze App neu.
- **Symbole der Server-Apps** kommen über die Erweiterung (`/apps/<id>/icon/`), weil
  modulstack.app das Portal nicht erreicht. Fehlt eins, steht ein Ersatzsymbol da.
- **Farbe je Art** aus den Diagrammfarben des Designs: Modul in der Primärfarbe, Erweiterung
  gold, Server-App blau. Das passt in Hell und Dunkel und bei jeder Akzentfarbe.

## Quellen

Der Store zeigt, was die **Store-Quellen** liefern. Das ist ein Vertrag im Core
([`store.ts`](../../../core/frontend/shell/store.ts), `storeSources` in `register()`):

| Quelle | Aus | Liefert | Installiert über |
|---|---|---|---|
| `store.modulstack` | diesem Modul | die Module der WebSuite (Ein/Aus, Einrichten) und die der Community-Quellen (mit den Namen ihrer Erweiterungen), dazu alles Installierte | Installer des Core, dann Neustart |
| `libreworkspace.apps` | [libreworkspace](../libreworkspace/index.md) | Katalog von Libre Workspace mit Bedarf an RAM und Platte | Aufgabe auf dem Server (Aufgaben-Center) |

Der Store kennt libreworkspace nicht. Ist das Modul aus, gibt es seine Quelle nicht, und die
Rubrik „Server-Apps“ fehlt. Fehlt dem Server Platz für eine App, fragt der Store nach
(„Trotzdem installieren“).

## Katalog

`katalog.json` — das Format einer Katalog-Quelle. Der Katalog des Betreibers steht in
`MODULSTACK_STORE_CATALOG` (eine `https://`-Adresse oder ein Pfad auf dem Server); für private
Repositories gibt es `MODULSTACK_FORGEJO_TOKEN`, der nur an den Rechner geht, von dem dieser Katalog
kommt. Ohne Quellen zeigt der Store die Module der WebSuite und was installiert ist.

Das Format steht in [`backend/catalog.py`](../../../modules/store/backend/catalog.py) und im
[Plan](roadmap/v0-1/index.md#katalog). Wichtig sind diese Regeln:

- **Version:** Der Store wählt die neueste Fassung, die zum Core passt (`requires_core`).
- **Erweiterungen** nennt ein Modul unter `extensions` (Namen, von `npm run module:package`
  geschrieben). Einträge mit `kind: "extension"` liest der Katalog noch, der Store zeigt sie
  aber nicht und installiert sie nicht (409).
- **Adresse und Prüfsumme kommen aus dem Katalog**, nie aus dem Browser. Der Server lädt das
  Paket, vergleicht die SHA-256 und reicht es an den Installer.
- **Relative Adressen** gelten relativ zum Katalog. Ein Katalog aus dem Netz darf keine Datei
  auf dem Server nennen.
- **Gesperrt** ist ein Paket mit Grund: der Core passt nicht, oder es fehlt eine Abhängigkeit
  („Braucht zuerst: tickets“).

Ein Community-Paket entsteht mit `npm run module:package -- <ordner>`, samt seiner Erweiterungen,
auf Wunsch mit Signatur und Eintrag in einen Katalog
([Community-Pakete bauen](../../backend/module-verwalten.md#community-pakete-bauen)).

## Offen

- Private Repositories als Quelle (Token je Quelle) — heute nur öffentliche.
- Bilder (`screenshots`) aus fremden Katalogen lädt der Browser vom fremden Rechner; ein Abruf über
  den Server wäre datensparsamer.
