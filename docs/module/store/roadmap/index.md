# Roadmap: Store

**Aktuelle Version:** v0.2.0 (Beta) — steht in
[`modules/store/module.json`](../../../../modules/store/module.json).

Das Modul zählt seine Versionen selbst. Jede Version nennt die Core-Version, die sie braucht;
was der Core dafür bauen muss, steht in der [Roadmap von modulstack.app](../../../roadmap/index.md).

| Version | Ziel | Braucht Core | Status |
|---|---|---|---|
| [1.0](v1-0/index.md) | Zurückrollen, Was ist neu je Fassung, Veröffentlichen per Action, Englisch — [Weg zu 1.0](../../weg-zu-1-0.md) | 1.3.2 + 1.3.8 | ○ geplant |
| 0.3 | Einzel-Updates: Versionen mit Stufe, Kanal je Modul, Updates finden und einspielen, nachts automatisch ([Plan im Core](../../../roadmap/v1-3-2/einzel-updates.md)) — seit 30.10.2026 nur für Community-Module, in 0.2 aufgegangen | 1.3.2 (Einzel-Updates) | ✅ in 0.2 |
| [0.2](v0-2/index.md) | In WebSuite enthalten, Community-Quellen (Katalog, Git-Repository, ZIP) — [Ein Repository](../../../roadmap/v1-3-9/index.md) (bis 30.10.2026: „Öffentliche Pakete von Dritten“) | 1.3.9 | 🚧 Beta |
| 0.1.1 | Im App-Umschalter als „+“ am Ende (`appStore`, [Kopfzeile wie in Nextcloud](../../../roadmap/v1-3/index.md#app-umschalter-wie-in-nextcloud)) | 1.0.2 | ✅ fertig |
| [0.1](v0-1/index.md) | Katalog der verfügbaren Module (seit 21.10.2026 ohne einzelne Erweiterungen, [Grundsatz](../../../konzept/erweiterungen.md)), dazu die Apps des Servers ([WebSuite](../../../roadmap/v1-3/websuite.md)); Installieren mit einem Klick | 1.3 (Erweiterungen laden, Installieren aus dem Katalog, Store-Quellen) | 🚧 in Arbeit |

✅ fertig · 🚧 in Arbeit · ○ geplant

## Englisch

Gewünscht am 18. Oktober 2026: Der Core ist seit 1.3 auf Deutsch und Englisch
([zwei Sprachen](../../../roadmap/v1-3/lizenz-und-sprachen.md#zwei-sprachen)), dieses Modul noch nicht. Kommt mit der nächsten Version des
Moduls. Die Texte der Oberfläche kommen mit `messages` in `register()`. Beschreibungen aus `katalog.json` brauchen zweisprachige Felder (`summary_en`, `description_en` oder ein Objekt je Sprache). Wie es geht: [Sprachen](../../../frontend/sprachen.md).
