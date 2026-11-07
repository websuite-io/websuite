# Kopfzeile

**Status:** ○ geplant · **Art:** System-Modul

Die Leiste oben auf jeder Seite. Heute steckt sie fest im Core (`core/frontend/shell/Shell.svelte`):
links das Logo, daneben der App-Umschalter wie in Nextcloud (`AppLauncher.svelte`, mit Symbol und
Name der App), rechts Hell/Dunkel und das Konto-Menü. Als Modul belegt sie den Steckplatz `header`
(siehe [Core 1.2](../../roadmap/v1-2/index.md#steckplätze-in-der-hülle)).

## Was dazugehört

- **App-Menü** mit Kacheln der Apps und den Einstellungen
- **Unterseiten** der App, in der man ist
- **Hell/Dunkel**, **Konto-Menü** (Abmelden)
- später: **Suche** über alle Apps, **Benachrichtigungen** (z. B. neues Ticket)

## Offen

- Was muss der Core ohne dieses Modul mindestens zeigen? Vorschlag: App-Menü und Abmelden.
- Dürfen Apps Knöpfe in die Kopfzeile stecken (z. B. „Neues Ticket“), oder bleibt sie fest?

Was geplant ist: [Roadmap](roadmap/index.md).
