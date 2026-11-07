# modulstack.app White Paper

Oct 11, 2026 · @Dustin Ludwig

<div class="grid cards" markdown>

-   :material-monitor-dashboard:{ .lg .middle } **Frontend**

    ---

    SvelteKit als Einzelseitenanwendung: Start, Module anmelden, Design, Einstellungen.

    [:octicons-arrow-right-24: Zum Frontend](frontend/index.md)

-   :material-server:{ .lg .middle } **Backend**

    ---

    Django und django-ninja: Registry, Datenmodell, Einstellungen, Sicherung.

    [:octicons-arrow-right-24: Zum Backend](backend/index.md)

-   :material-puzzle:{ .lg .middle } **Module**

    ---

    Skript, CRM, Desktop, Store, Software-Dokumentation: Funktionen und eigene Roadmap.

    [:octicons-arrow-right-24: Zu den Modulen](module/index.md)

-   :material-map-marker-path:{ .lg .middle } **Roadmap**

    ---

    Was in welcher Version des Core kommt, und die Pläne dazu.

    [:octicons-arrow-right-24: Zur Roadmap](roadmap/index.md)

</div>

!!! note "Stand der Umsetzung"

    Die Ordnerstruktur aus diesem White Paper ist umgesetzt: Core, Module und Produkte liegen in
    eigenen Ordnern, die Erweiterungen im Ordner ihres Moduls, und eine Prüfung im Build hält die Abhängigkeitsregeln
    ein. Was davon gebaut ist und was noch nicht, steht unter
    [Stand der Umsetzung](#stand-der-umsetzung); der echte Baum unter
    [Ordnerstruktur](ordnerstruktur.md).

## Management Summary

modulstack.app ist eine App Basis, die Funktionalität, Security und UI/UX einmal löst und für jede neue Anwendung wiederverwendbar macht. Ein fester Tech Stack aus SvelteKit und Django, ein gemeinsamer Core und darauf aufbauende Module bilden die Architektur. Jede Schicht hat ihren eigenen Ordner, sodass die Ordnerstruktur die App Struktur 1 zu 1 abbildet. Kundenspezifisches Verhalten wird ausschließlich über Erweiterungen ergänzt, nie im Modul Code verändert. Ein neues Projekt wird dadurch zum Zusammenstecken bestehender Teile statt zum Neubau.

Begleitend liegt die Datei [`whitepaper.drawio`](diagrams/whitepaper.drawio) vor, mit den Seiten Schichtenarchitektur, Ordnerstruktur, Modul Anatomie, Erweiterungspunkte, Modul Abhängigkeiten, Request Ablauf, Installation aus dem Store und Integration in bestehende Systeme.

## Problemstellung

Jede Softwareentwicklung kämpft mit denselben drei Dauerbaustellen, und bei jeder neuen App fängt man wieder von vorn an.

- **Funktionalität:** Benutzerverwaltung, Rollen, Einstellungen, Listen, Formulare und Suche werden in jedem Projekt neu gebaut.
- **Security:** Login, Sessions, Rechteprüfung, Passwort Reset und Audit Log sind fehleranfällig, wenn sie pro Projekt neu entstehen.
- **UI und UX:** Komponenten, Layout, Navigation und Zustände werden wiederholt gestaltet und laufen optisch auseinander.

Dazu kommt ein zweites Problem: Kundenwünsche werden oft direkt in den Code geschrieben. Dadurch entstehen Sonderversionen, die sich später nicht mehr aktualisieren lassen.

## Lösungsidee und Leitprinzipien

modulstack.app trennt das, was in jeder App gleich ist (Core), von dem, was eine Fachfunktion ist (Modul), und von dem, was nur für einen Fall gilt (Erweiterung). Daraus ergeben sich sechs Leitprinzipien.

1. **Ein Tech Stack:** SvelteKit im Frontend, Django im Backend, keine Ausnahmen pro Projekt.
2. **Struktur gleich Ordner:** Wer die Ordner sieht, versteht die Architektur.
3. **Abhängigkeit nur nach unten:** Produkt vor Modul vor Core, nie umgekehrt.
4. **Core ist immer dabei, aber optional aktiv:** Der Code ist in jeder App vorhanden, genutzt wird nur, was die App einschaltet.
5. **Modul Code bleibt sauber:** Kundenänderungen gehören in Erweiterungen, damit der Modul Code updatefähig bleibt.
6. **Module sprechen nur über Schnittstellen:** Ein Modul nutzt ein anderes ausschließlich über dessen öffentliche API.

## Architektur in vier Schichten

Die App besteht von unten nach oben aus Core, Modul Code, Erweiterungen und Produkten. Jede Schicht darf nur nach unten schauen.

![Schichtenarchitektur](diagrams/whitepaper-1-schichtenarchitektur.drawio.png)

| Schicht | Inhalt | Darf kennen |
| --- | --- | --- |
| 1 Core (modulstack.app) | Datenbank, Design Modul, Benutzerverwaltung, Login, Rechte, Einstellungen | nichts darüber |
| 2 Modul Code | Fachfunktion eines Moduls, z.B. CRM, Learn, Support, Skript | Core und deklarierte andere Module |
| 3 Erweiterungen | Zusatzfunktion, visuelle Ergänzung oder Integration zu genau einem Modul | sein Modul über Erweiterungspunkte, Core |
| 4 Produkte | WebSuite.io als erstes Produkt, danach weitere Produkte, jeweils als zusammengestellte Apps | Module, Erweiterungen, Core |

Das Diagramm auf Seite Schichtenarchitektur zeigt diese Abhängigkeitsrichtung als Pfeile. Der Core kennt keine Module, ein Modul kennt keine Produkte, und der Modul Code kennt seine Erweiterungen nicht.

## Tech Stack

SvelteKit und Django sind gesetzt. Die Aufgaben sind so verteilt, dass jede Seite tut, was sie am besten kann.

| Bereich | SvelteKit (Frontend) | Django (Backend) |
| --- | --- | --- |
| Aufgabe | Oberfläche, Routing, Zustände | Daten, Geschäftslogik, Rechte |
| Im Core | Design Modul (shadcn Komponenten), Layout, Shell, Login Seiten | Datenbank, Benutzerverwaltung, Authentifizierung, Modul Registry |
| Im Modul | Seiten und Komponenten des Moduls | Models, Services und API des Moduls |
| Verbindung | Typisierte API Aufrufe | REST Schnittstelle pro Modul |

Jedes Modul bringt damit einen Frontend Teil und einen Backend Teil mit, die zusammen in einem Modulordner liegen. Betrieben wird modulstack.app auf Docker, unabhängig davon, womit die Container gehostet werden.

## modulstack.app — der Core

Der Core enthält alles, was in jeder App gleich ist. Er ist in jeder App im Code vorhanden, aktiv wird nur, was die App in ihrer Konfiguration einschaltet.

- **Datenbank:** Basis Modelle, Mandanten, Migrationen und Zugriffsschicht.
- **Design Modul:** shadcn Komponenten, Farben, Typografie, Layout und Navigation als eine einzige Quelle für UI und UX.
- **Benutzerverwaltung:** Benutzer, Gruppen, Rollen, Rechte.
- **Login und Security:** Anmeldung, Sessions, Passwort Reset, Zwei Faktor, Rate Limits, Audit Log.
- **Plattformdienste:** Einstellungen, Benachrichtigungen, Datei Ablage, Modul Registry.

Damit ist die Security Baustelle einmal zentral gelöst. Module können Rechteprüfung und Login nicht umgehen, weil sie nur über den Core an Daten und Oberfläche kommen.

## Module

Ein Modul ist eine Fachfunktion, die auf dem Core aufsetzt. Es besteht immer aus zwei Teilen: dem Modul Code (dem Core des Moduls) und den Erweiterungen. Beide liegen im Ordner des Moduls unter modules, die Erweiterungen dort im Unterordner extensions.

![Modul-Anatomie](diagrams/whitepaper-3-modul-anatomie.drawio.png)

- **Modul Code:** Die Funktion, die für alle Kunden gleich ist. Backend (Models, Services, API), Frontend (Seiten, Komponenten) und eine öffentliche Schnittstelle für andere Module.
- **Erweiterungen:** Alles, was nur für einen Fall gilt oder optional ist. Sie liegen im Unterordner extensions des Moduls, und ein Modul Update ersetzt alles im Modulordner außer diesem Unterordner. So überschreibt ein Update sie nicht.
- **Manifest:** Eine Beschreibung des Moduls mit Name, Version, benötigtem Core, Abhängigkeiten, Rechten und Erweiterungspunkten.

Beispiele aus deinen Skizzen sind CRM, Learn, Support, KI Chatbot und Skript. Der KI Chatbot ist dabei ein Modul, das das Learn Modul und das Support Modul nutzt. Das Learn Modul bringt außerdem eine eigene Inhaltshierarchie mit: App, Modul, Section und Lektion. Diese Hierarchie ist ein Datenmodell innerhalb von Learn und nicht die Struktur von modulstack.app selbst.

## Erweiterungen

Erweiterungen verändern oder ergänzen ein Modul, ohne dessen Modul Code anzufassen. Jede Erweiterung ist ein eigener Ordner mit eigenem Manifest und eigener Version, und sie gehört zu genau einem Modul. Sie liegt im Ordner dieses Moduls unter extensions und damit getrennt vom Modul Code.

**Grundsatz seit 21. Oktober 2026:** Funktionen, die nicht jeder Kunde braucht, werden als Erweiterung gebaut. Sie kommen mit ihrem Modul (im selben Paket, mit jedem Update) und werden in den Einstellungen des Moduls ein- und ausgeschaltet. Der Store zeigt nur Module und Apps. Ausführlich: [Funktionen als Erweiterungen](konzept/erweiterungen.md).

| Typ | Wirkung | Beispiel im CRM |
| --- | --- | --- |
| Funktional | Neue Logik oder Regel im Backend | Automatische Lead Bewertung |
| Visuell | Zusätzliche Seite, Button oder Komponente im Frontend | Eigene Pipeline Ansicht |
| Integration Software | Anbindung eines externen Systems | Sync mit einem anderen CRM |
| Integration Modul | Einbindung eines anderen Moduls | Skript Modul im CRM |

In den Skizzen sind drei Erweiterungsplätze (V1, V2, V3) gezeichnet. Hier werden sie als drei unabhängige Erweiterungen verstanden, die jeweils eine eigene Version tragen und einzeln aktiviert oder deaktiviert werden können. Erweiterungen dürfen sich nicht gegenseitig voraussetzen, es sei denn, sie deklarieren es im Manifest.

## Ordnerstruktur

Die Ordner folgen den Schichten: core für den Core, modules für die Fachfunktionen, je Modul ein Ordner mit dem Modul Code und den Erweiterungen im Unterordner extensions, products für die fertigen Apps. Ordnernamen nutzen Unterstriche, damit sie als Python Pakete importierbar bleiben.

![Ordnerstruktur](diagrams/whitepaper-2-ordnerstruktur.drawio.png)

```text
modulstack/
├── core/
│   ├── backend/                 Django Projekt und Core Apps
│   │   ├── config/              Einstellungen, URLs, Aktivierung
│   │   ├── database/            Basis Modelle, Mandanten, Migrationen
│   │   ├── accounts/            Benutzer, Rollen, Login, Rechte
│   │   ├── registry/            Modul Registry, Manifest Prüfung
│   │   ├── installer/           Installation aus dem Store
│   │   └── platform/            Einstellungen, Benachrichtigungen, Dateien
│   └── frontend/                SvelteKit Basis
│       ├── design/              shadcn Komponenten, Design Tokens
│       ├── shell/               Layout, Navigation, Slots
│       └── auth/                Login und Passwort Seiten
├── modules/                     je Modul ein Ordner: Modul Code und Erweiterungen
│   ├── crm/
│   │   ├── module.json          Manifest des Moduls
│   │   ├── backend/             Django App: Models, Services, API
│   │   ├── frontend/            Svelte Seiten und Komponenten
│   │   ├── public/              Öffentliche Schnittstelle
│   │   └── extensions/          Erweiterungen, getrennt vom Modul Code
│   │       ├── lead_scoring/    extension.json, backend, frontend
│   │       ├── crm_sync/        Integration anderes CRM
│   │       └── scripts_bridge/  Integration Skript Modul
│   ├── learn/
│   ├── support/
│   ├── ki_chatbot/
│   └── scripts/
├── products/
│   ├── websuite/                product.json: aktive Module und Erweiterungen
│   └── websuite/
├── docs/
└── tools/                       Generatoren, Prüfskripte
```

Die Regel dahinter: Wer ein Modul entfernt, löscht seinen Ordner in modules, mitsamt seinen Erweiterungen. Wer eine Erweiterung entfernt, löscht ihren Ordner unter extensions. Ein Update des Moduls ersetzt alles in seinem Ordner außer extensions. Es bleibt kein Rest im Core oder in anderen Modulen zurück.

## Logikergänzungen

Damit die Struktur im Alltag hält, braucht sie ein paar feste Regeln. Sie sind Vorschläge, die deine Skizzen konsequent zu Ende denken.

### Abhängigkeitsregeln

- Der Core importiert nie aus modules oder products.
- Ein Modul importiert nur aus dem Core und aus der public Schnittstelle eines deklarierten anderen Moduls.
- Modul Abhängigkeiten sind zyklenfrei. Der KI Chatbot darf Learn und Support nutzen, Learn darf den KI Chatbot nicht nutzen.
- Der Modul Code importiert nie aus seinen eigenen Erweiterungen.
- Eine Erweiterung importiert nur aus ihrem Modul (über Erweiterungspunkte), aus dem Core und aus deklarierten Modulen.

![Modul-Abhängigkeiten](diagrams/whitepaper-5-modul-abhaengigkeiten.drawio.png)

Diese Regeln lassen sich automatisch prüfen, zum Beispiel mit einem Import Linter in tools, der im Build fehlschlägt.

### Manifest

Jedes Modul hat eine module.json, jede Erweiterung eine extension.json. Sie macht die Struktur maschinenlesbar.

```json
{
  "name": "crm",
  "version": "1.2.0",
  "requires_core": ">=1.0,<2.0",
  "depends_on": [],
  "permissions": ["crm.view", "crm.edit", "crm.admin"],
  "extension_points": ["contact.form", "contact.detail.tabs", "deal.created"],
  "public_api": ["contacts.search", "contacts.create"]
}
```

### Registry und Aktivierung

Beim Start liest die Registry im Core alle Manifeste, prüft Versionen und Abhängigkeiten und bindet nur aktive Module und Erweiterungen ein. Aktiv ist, was im product.json des Produkts oder in der Kundenkonfiguration steht. Fehlt eine Abhängigkeit, startet die App nicht und nennt den Grund.

### Erweiterungspunkte

Erweiterungen greifen nur an Stellen ein, die das Modul ausdrücklich anbietet.

![Erweiterungspunkte](diagrams/whitepaper-4-erweiterungspunkte.drawio.png)

| Seite | Mechanismus | Zweck |
| --- | --- | --- |
| Backend | Hooks und Signale, z.B. deal.created | Logik vor oder nach einem Ereignis |
| Backend | Zusatzfelder und Validierungsregeln | Datenmodell kundenspezifisch erweitern |
| Backend | Adapter Schnittstellen | Externe Software oder anderes Modul anbinden |
| Frontend | Slots in Seiten, z.B. contact.detail.tabs | Neuer Button, Tab oder Bereich |
| Frontend | Zusätzliche Routen | Zusätzliche Seite |

### Daten und Migrationen

Jedes Modul besitzt seine Tabellen mit eigenem Präfix und eigenen Migrationen. Fremdschlüssel zeigen nur auf Core Entitäten (Benutzer, Mandant) oder auf Modul Tabellen, wenn das Modul deklariert davon abhängt. Erweiterungen bringen ihre Tabellen mit eigenem Präfix und eigenen Migrationen mit, damit sie sich sauber entfernen lassen.

### Rechte und Security

Rechte stehen im Manifest und werden bei der Aktivierung im Core registriert. Jede API Route eines Moduls läuft durch die Authentifizierung und Rechteprüfung des Core. Eine Erweiterung kann Rechte hinzufügen, aber keine bestehenden Rechte des Moduls abschwächen.

![Request-Ablauf](diagrams/whitepaper-6-request-ablauf.drawio.png)

### Versionierung

Core, Module und Erweiterungen folgen Semantic Versioning. Das requires\_core Feld verhindert, dass ein Modul mit einem inkompatiblen Core startet. Ändert sich ein Erweiterungspunkt, steigt die Hauptversion des Moduls.

### Konfiguration pro Kunde

Ein Kunde ist eine Konfiguration: Welche Module, welche Erweiterungen, welches Branding. Kundenspezifischer Code liegt als eigene Erweiterung im Unterordner extensions des jeweiligen Moduls, sodass der Modul Code unverändert aktualisiert werden kann.

## Beispiel: CRM für einen Kunden

Der Kunde bekommt ein CRM, das ein anderes CRM anbindet und ein Skript Modul nutzt.

1. Das Produkt bindet den Core und das Modul crm ein. Login, Benutzer und Design kommen automatisch aus dem Core.
2. Der Modul Code von crm liefert Kontakte, Deals und Pipeline unverändert aus modules/crm.
3. Die Erweiterung crm\_sync liegt in modules/crm/extensions und synchronisiert Kontakte über einen Adapter mit dem fremden CRM.
4. Die Erweiterung scripts\_bridge nutzt die public Schnittstelle des Moduls scripts und zeigt Skripte über einen Slot im Kontakt Detail an. Dafür steht scripts in depends\_on der Erweiterung.
5. Ein Update des Moduls crm ersetzt den Ordner modules/crm außer modules/crm/extensions. Die Erweiterungen bleiben unberührt und werden gegen die neue Version geprüft.

Das Diagramm Erweiterungspunkte zeigt diesen Ablauf grafisch.

## Produkte: WebSuite.io und weitere

Aus dem Core entstehen mehrere Produkte. WebSuite.io ist das erste Projekt, in dem modulstack.app eingesetzt wird; weitere Produkte folgen.

| Baustein der WebSuite | Rolle |
| --- | --- |
| Learn | Lernmodul mit Inhaltshierarchie |
| KI Chatbot | Nutzt Learn und Support als Wissensquelle |
| WebDesk | Fachmodul der Suite |
| Store | Fachmodul der Suite |
| Einstellung | Konfiguration der Suite |
| LibreWorkspace Integration | Modul [Libre Workspace](module/libreworkspace/index.md): die Server-Basis von WebSuite, unverändert erweitert |

**Seit dem 17. Oktober 2026 gilt: WebSuite = modulstack.app + Libre Workspace.** WebSuite ist offen (AGPL 3.0, `websuite-io/websuite`), der Name bleibt eine geschützte Marke; der Core heißt **modulstack.app** — siehe [Namen](namen.md). Alles, was man im Browser sieht, ist modulstack.app; Libre Workspace ist die Server-Basis darunter (Benutzer, Apps, Backups) und bleibt **unverändert** — modulstack.app erweitert es über das Modul [Libre Workspace](module/libreworkspace/index.md), ohne eine seiner Dateien zu ändern, damit neue Versionen ohne Zusammenführen übernommen werden. Das bisherige WebSuite-Frontend wandert vollständig in Module (Desktop, Store, Libre Workspace). Der Plan: [WebSuite zusammenführen](roadmap/v1-3/websuite.md).

modulstack.app selbst bleibt von Libre Workspace unabhängig: andere Produkte laufen ohne es, mit eigener Anmeldung und auf eigenem Server ([Core 1.1](roadmap/v1-1/index.md)). Für WebSuite ist die Libre-Workspace-Anbindung deshalb ein Modul, kein Teil des Core. Die Aufgaben von WebDesk und Store stehen inzwischen bei den Modulen [Desktop](module/desktop/index.md) und [Store](module/store/index.md).

## Installation und Store

Module und Erweiterungen sollen sich aus der Software heraus nachinstallieren lassen, auch öffentliche aus einem Store. Backend und Frontend verhalten sich dabei verschieden.

### Backend: Django Apps

Jedes Modul und jede Erweiterung mit Backend Teil ist eine Django App, also ein normales Python Paket mit Models, Migrationen, URLs und Signalen. Es gibt keinen Kompiliervorgang. Die Registry trägt die App in INSTALLED\_APPS ein, führt die Migrationen aus und startet die Django Prozesse neu, weil Django seine Apps nur beim Start liest. Die Entdeckung kann über Ordner oder über Python Entry Points laufen.

### Frontend: SvelteKit baut zur Build Zeit

Svelte Dateien werden beim Build in JavaScript übersetzt. Ein neu installiertes Modul ist deshalb erst nach einem Build sichtbar. Zwei Wege stehen offen:

| Weg | Funktionsweise | Aufwand | Geeignet für |
| --- | --- | --- | --- |
| Build bei der Installation | Vite liest alle Modulordner, ein Build Job baut das Frontend neu | gering | Start, eigene und geprüfte Module |
| Vorkompilierte Bundles | Erweiterung liefert fertiges JavaScript, die Shell lädt es zur Laufzeit | hoch | Öffentliche Erweiterungen, später |

### Ablauf einer Installation

1. Der Nutzer wählt ein Modul oder eine Erweiterung im Store.
2. Der Installer lädt das Paket herunter und prüft Signatur und Prüfsumme.
3. Das Manifest wird gegen Core Version und Abhängigkeiten geprüft.
4. Der Inhalt landet in modules, eine Erweiterung im Unterordner extensions ihres Moduls.
5. Die Migrationen laufen, die Registry trägt das Paket ein.
6. Das Frontend wird gebaut, die Prozesse starten neu.
7. Bei einem Fehler wird die Installation zurückgerollt.

![Installation aus dem Store](diagrams/whitepaper-7-installation-store.drawio.png)

In einer Docker Umgebung ist der saubere Weg ein Update Job, der das Image mit den neuen Ordnern neu baut, statt in einem laufenden Container zu schreiben.

### Sicherheit bei öffentlichen Erweiterungen

Backend Code von Dritten läuft in Python mit vollen Rechten und lässt sich nicht isolieren. Die Rechte im Manifest sind nur eine Deklaration. Ein öffentlicher Store braucht deshalb Signierung, eine Prüfung der Pakete und klare Hinweise für den Nutzer. Frontend Code von Dritten kann in iframes gekapselt werden.

## Integration in bestehende Systeme

modulstack.app lässt sich vor ein bestehendes Softwareprojekt setzen. Das Frontend übernimmt modulstack.app, Funktionen und Daten können zunächst im alten Backend bleiben und werden per API angebunden. Das ist das Strangler Fig Muster: Funktionen wandern Schritt für Schritt vom alten System in Module.

### Zielbild

Beide Systeme laufen als getrennte Docker Container hinter einem Reverse Proxy. SvelteKit spricht nur mit dem modulstack.app Backend, und dieses dient als Gateway zum alten Backend. Security und Rechteprüfung bleiben so im Core. Das alte Backend kann Django oder etwas ganz anderes sein, entscheidend ist nur seine API. Die Diagrammseite Integration Bestandssystem zeigt den Datenfluss.

![Integration in ein Bestandssystem](diagrams/whitepaper-8-integration-bestandssystem.drawio.png)

### Zusätzliche Regeln

1. **Provider Interface:** Der Modul Code greift nicht direkt auf Tabellen zu, sondern über eine Schnittstelle (Port). Der Standard Adapter nutzt die modulstack.app Datenbank. Eine Integration Erweiterung liefert einen zweiten Adapter, der das alte Backend per API anspricht. Fachlogik und Frontend des Moduls bleiben gleich, egal wo die Daten liegen.
2. **Datenhoheit pro Modul:** Für jedes Modul wird festgelegt, wo die Daten führend liegen (siehe Tabelle).
3. **Externe Anmeldung:** Der Core unterstützt OIDC oder SSO, damit Benutzer nicht doppelt verwaltet werden. Rechte des alten Systems werden auf modulstack.app Rechte abgebildet.
4. **Core in Teile trennen:** Frontend Shell und Design Modul sind auch ohne Benutzerverwaltung und Datenbank des Core nutzbar.
5. **Anti Corruption Layer:** Der Adapter übersetzt alte Datenmodelle in modulstack.app Modelle. Nichts vom alten Modell darf in den Modul Code gelangen.
6. **Fehlerverhalten:** Timeouts, begrenzte Wiederholungen und klare Fehlermeldungen sind Pflicht, wenn das alte System langsam ist oder ausfällt.

| Modus | Funktionsweise | Vorteil | Nachteil |
| --- | --- | --- | --- |
| Proxy live | Jede Anfrage geht an das alte Backend | Immer aktuell, einfach | Abhängig von dessen Verfügbarkeit |
| Proxy mit Cache | Antworten werden kurz zwischengespeichert | Schneller, entlastet das alte System | Daten können kurz veraltet sein |
| Sync | Daten werden kopiert und abgeglichen | Schnell, unabhängig | Konfliktbehandlung nötig |
| modulstack.app führend | Daten liegen in modulstack.app, das alte System wird abgelöst | Sauberes Endziel | Migration der Daten nötig |

### Ordner des Adapters

```text
modules/crm/extensions/
└── legacy_crm_adapter/
    ├── extension.json           Typ: Provider, ersetzt den Standard Provider von crm
    ├── backend/
    │   ├── client.py            API Client zum alten System
    │   ├── mapper.py            Mapping alter und neuer Datenmodelle
    │   └── provider.py          Implementiert das Provider Interface von crm
    └── config/                  URL und Zugangsdaten über Umgebungsvariablen
```

### Migrationspfad

1. modulstack.app wird als Frontend vor das alte System gesetzt, alle Daten laufen über Adapter.
2. Einzelne Funktionen werden als eigene Module neu gebaut.
3. Die Datenhoheit wird pro Modul von Proxy auf Sync und danach auf modulstack.app führend umgestellt.
4. Der Adapter wird entfernt, sobald das Modul seine Daten selbst hält.

### Risiken

- Es gibt keine Transaktionen über zwei Systeme, nur eventuelle Konsistenz.
- Das Mapping zwischen den Datenmodellen ist der größte Aufwand.
- Die Qualität der alten API entscheidet, wie sauber der Adapter wird.

## Vorteile, Risiken und Gegenmaßnahmen

Der Hauptvorteil: Bei einer neuen App entfällt ein großer Teil von UI und UX, Funktionalität und Security, weil der Core sie schon liefert.

| Risiko | Folge | Gegenmaßnahme |
| --- | --- | --- |
| Core wird zu groß | Jede App schleppt unnötigen Code mit | Strenge Aufnahmeregel: nur was in jeder App gebraucht wird |
| Core Änderung bricht Module | Updates werden riskant | Semantic Versioning, requires\_core, Contract Tests |
| Zu viele Erweiterungspunkte | Struktur wird unübersichtlich | Erweiterungspunkte nur bei echtem Bedarf anbieten und dokumentieren |
| Erweiterungen kollidieren | Unvorhersehbares Verhalten | Deklarierte Reihenfolge, Konflikt Prüfung in der Registry |
| Abhängigkeitsregeln werden umgangen | Struktur verfällt über die Zeit | Automatischer Import Linter im Build |
| Ein Mensch pflegt alles | Engpass bei Pflege und Updates | Generator für neue Module, klare Dokumentation, Automatisierung |

## Stand der Umsetzung

Stand 11. Oktober 2026, Version 0.7. Das erste Produkt ist `modulstack_app` mit genau einem Modul,
„Skript üben" (`modules/scripts`). Den Baum zeigt die Seite [Ordnerstruktur](ordnerstruktur.md).

| Aus diesem White Paper | Stand |
|---|---|
| Ordner `core`, `modules`, `products`; Erweiterungen in `modules/<modul>/extensions` | ✅ umgesetzt |
| Core mit Datenbank, Benutzern, Login, Einstellungen, Design und Registry | ✅ umgesetzt — Konto, Passwort und Sicherung sind aus dem Modul in den Core gezogen |
| Ein Modul bringt Backend und Frontend in einem Ordner mit | ✅ `modules/scripts/backend` und `…/frontend` |
| `module.json` je Modul | ✅ mit `name`, `version`, `requires_core`, `depends_on`, `permissions`, `extension_points`, `public_api` |
| `product.json`: was aktiv ist, entscheidet das Produkt | ✅ Backend und Frontend lesen es; ein Produkt ohne Module startet auch |
| Registry prüft Version und Abhängigkeiten, sonst startet die App nicht und nennt den Grund | ✅ `core/backend/registry/activation.py` |
| Import Linter im Build | ✅ `core/tools/check-layers.mjs` und `test_layers.py`, ohne Ausnahmeliste |
| Der Core kennt seine Module nicht | ✅ auch die Einstellungsseite und die Sicherung nicht mehr — Module melden ihren Reiter und ihre Tabellennamen an |
| Öffentliche Schnittstelle `public/` | ✅ „Skript üben" gibt dem CRM Skriptbaum und Laden — geprüft über `depends_on` |
| Erweiterungen | ✅ geladen seit Core 1.3, geschaltet in den Einstellungen des Moduls, im Paket des Moduls ([Grundsatz](konzept/erweiterungen.md)) |
| Erweiterungspunkte (Hooks, Slots) | ○ nicht gebaut — `extension_points` ist leer |
| Rollen und Rechte aus dem Manifest | ○ nicht gebaut — es gilt eine Regel: Eigentum |
| Mandanten, OIDC/SSO, Zwei-Faktor, Audit Log | ○ nicht gebaut |
| Installation aus dem Store | ○ Teil B des [Plugin-Plans](roadmap/v1-0/plugins.md); die Paketprüfung steht |

Drei Abweichungen, alle begründet unter [Ordnerstruktur](ordnerstruktur.md#drei-abweichungen-vom-white-paper):
`src/routes/` bleibt als Hülle des Produkts, weil SvelteKit genau einen Routenordner kennt; und
der Frontend-Core hat zu `design`, `shell` und `auth` noch `api` und `platform`; und `tools/`
liegt mit den Daten des Betriebs unter `core/` statt auf oberster Ebene. Dazu ein
Unterschied in der Benennung: das ZIP-Paket eines künftigen Plugins beschreibt sich mit
`manifest.json` (geprüft von `core/backend/installer/manifest.py`), ein Modul im Repository mit
`module.json`. Beides soll zusammenwachsen, wenn Plugins gebaut werden.

## Roadmap und offene Entscheidungen

1. Core Grundgerüst: Django Projekt, SvelteKit Shell, Design Modul mit shadcn, Login und Benutzerverwaltung.
2. Registry und Manifest Format festlegen, Import Linter einrichten.
3. Erstes Referenzmodul bauen, empfohlen ist das CRM, weil es Erweiterungen und Modul Integration zeigt.
4. Modul Generator in tools, der Ordner, Manifest und Grundcode anlegt.
5. Erste Erweiterungen (Sync, Skript Brücke) als Praxistest der Erweiterungspunkte.
6. Erstes Produkt WebSuite.io zusammenstellen, danach weitere Produkte.

Offene Entscheidungen:

- [ ] Mandantenfähigkeit: Eine Instanz pro Kunde oder mehrere Mandanten in einer Instanz?
- [ ] Lagern Module und Core in einem Repository (Monorepo) oder in getrennten?
- [ ] Wie werden Erweiterungen verteilt: als Ordner im Repository oder als installierbare Pakete?
- [ ] Welche Produkte folgen nach WebSuite.io, und in welcher Reihenfolge?
