# Öffentliche Schnittstelle von „Skript üben“

Was andere Module und Erweiterungen von diesem Modul benutzen dürfen — und **nur** das.
Alles andere in `modules/scripts/` ist innen und darf sich ohne Ankündigung ändern.

| Datei | Was | Wer nutzt es |
|---|---|---|
| `index.ts` | `buildTree`, `continuationsFrom`, `initialPath`, `sectionName`, die Typen dazu; `listPhoneScripts()`, `loadScriptTree()` | die Anrufansicht des CRM |
| `index.ts` | Bedeutung beim Anruf (0.11): `OUTCOMES` (`value` + `labelKey`), `outcomeLabelKey()`, `pathOutcomes(tree, path, chosenBranchIds?)`, `OutcomeKey`, `PathOutcome`; `outcome` an `ScriptBranch`, `ScriptSection` und `Continuation` | die Anrufansicht des CRM (Status und Termin) |
| `__init__.py`, `demo.py` | `create_demo_phone_script(user)` | `manage.py crm_demo` |
| `index.ts` | Plätze für Erweiterungen: `registerLocalRecognition`, `registerScriptReader`/`registerScriptExporter`, `registerScriptMode`/`extensionModes`, `saveRecording`, `useVideoRecorder`, `RunFeedbackProps` | `scripts.whisper`, `scripts.word`, `scripts.video`, `scripts.coach` |
| `components.ts` | `RecordingsList` (eigene Aufnahmen eines Skripts) | `scripts.video` |
| `visible.py` | `visible_script_title(user, id)`, `visible_sections(user, script_id, section_ids)` - nur sichtbare Skripte | CRM-Anrufe, `scripts.coach` |

Wer hier etwas hinzufügt, trägt es auch unter `public_api` in `module.json` ein. Ein anderes
Modul darf es nur benutzen, wenn es `scripts` in seinem `depends_on` führt — das prüfen
`core/tools/check-layers.mjs` und `core/backend/registry/test_layers.py`.
