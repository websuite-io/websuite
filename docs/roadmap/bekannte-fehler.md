# Bekannte Fehler

Was heute falsch ist — nicht, was fehlt. Was fehlt, steht in den Versionen der
[Roadmap](index.md).

## Ein Haken im Plugin-Plan ist nicht eingelöst

| Seit | Bereich | Status | Behoben in |
|---|---|---|---|
| [0.6](v0-6/index.md#die-plattform-naht-ziehen) | Backend, Datenschicht | offen | — |

**Fehlerbild.** Schritt 2 des [Plugin-Plans](v1-0/plugins.md#teil-a--die-naht-ziehen-kein-neues-verhalten)
versprach „`owned_via` endlich benutzen" — es wird nirgends benutzt.

**Ursache.** Der Haken wurde gesetzt, als die Naht stand, nicht als diese Zusage eingelöst war.

**Nächste Schritte.** Spätestens beim ersten Modul, dessen Zeilen ihr Eigentum über eine andere
Zeile bekommen.

!!! note "Der zweite Haken ist seit 0.7 eingelöst"

    Schritt 6 versprach „`settingsDraft.ts` füllt seine Reiter aus Modulbeiträgen". Bis zur
    [Ordnerstruktur in 0.7](v0-7/index.md#ordnerstruktur-nach-dem-white-paper) war
    `TAB_SECTIONS` ein Literal mit dem fachlichen Reiter `ueben` und `MODULE_ID = 'scripts'`
    stand hart im Core. Jetzt meldet jedes Modul seinen Reiter an.

## Links in den Plänen zeigen ins Leere

| Seit | Bereich | Status | Behoben in |
|---|---|---|---|
| Umbau zur Plattform | Doku | ✅ behoben | [0.7](v0-7/index.md) |

✅ **Erledigt:** Die acht Links auf gelöschte Dateien (`backend/scripts/api.py`,
`src/lib/local/backup.ts`, `src/lib/types.ts`) nennen den alten Pfad jetzt als Text und
verlinken den Nachfolger. `mkdocs build --strict` prüft, dass keine neuen dazukommen. Die
Zeilennummern im [CRM-Plan](../module/crm/roadmap/funktionsliste.md) können weiter verjährt sein — wer ihn überarbeitet,
zieht sie nach.
