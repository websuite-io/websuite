# Erweiterungen von „Skript üben“

Hier liegen die Erweiterungen dieses Moduls: je eine in einem eigenen Ordner, mit eigener
`extension.json` und eigener Version. Seit 0.12: `whisper` (Erkennung auf dem Gerät) und `word`
(.docx lesen und schreiben); seit 0.13: `video` (Teleprompter und Aufnahme) und `coach` (KI-Rückmeldung,
`depends_on: ["ki"]`) ([Skript 0.13](../../../docs/module/skript/roadmap/v0-13/index.md)).
Die Plätze, an denen sie sich anmelden, stehen in `modules/scripts/public/` (`registerLocalRecognition`,
`registerScriptReader`, `registerScriptExporter`, `registerScriptMode`, Platz `scripts.run.feedback`).

```text
extensions/
└── <erweiterung>/
    ├── extension.json
    ├── backend/
    └── frontend/
```

Erweiterungen kommen im Paket des Moduls und mit jedem Update; geschaltet werden sie in den
Einstellungen des Moduls ([Grundsatz](../../../docs/konzept/erweiterungen.md)). Der
Modulcode importiert nie von hier; eine Erweiterung importiert aus dem Core, aus sich selbst
und aus `modules/scripts/public/` (und dem `public/` der Module in `depends_on` des Moduls oder
der Erweiterung). Das prüfen
`core/tools/check-layers.mjs` und `core/backend/registry/test_layers.py`.

Die Regeln im Ganzen:
[Ordnerstruktur](../../../docs/ordnerstruktur.md#erweiterungen).
