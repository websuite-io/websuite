# Mitmachen

Danke, dass du modulstack.app verbessern willst. Dieses Repository ist die **veröffentlichte Kopie
des Core**: entwickelt wird er zusammen mit der WebSuite, jede Version kommt als ein Commit hierher.
Ein Pull-Request wird deshalb nicht hier zusammengeführt, sondern von Hand übernommen und kommt mit der
nächsten Version zurück – mit deinem Namen im Commit.

## Fehler und Ideen

Als Issue, mit Version (Einstellungen → Über), Schritten und dem, was du erwartet hast.
**Sicherheitslücken nie als Issue** – wie du sie meldest, steht in [`SECURITY.md`](SECURITY.md).

## Code

- Regeln und Aufbau: [`docs/index.md`](docs/index.md) (White Paper), [`docs/ordnerstruktur.md`](docs/ordnerstruktur.md),
  Design in [`docs/frontend/designrichtlinie.md`](docs/frontend/designrichtlinie.md), Sicherheit in
  [`docs/konzept/sicherheit.md`](docs/konzept/sicherheit.md).
- Grün vor dem Pull-Request: `npm run check`, `npm test`, `.venv/bin/pytest`.
- Jeder Text über `t()`, Deutsch und Englisch.

## Developer Certificate of Origin

Es gibt keine CLA. Mit jedem Commit bestätigst du das [Developer Certificate of Origin 1.1](https://developercertificate.org/):
dass du den Beitrag geschrieben hast oder ihn unter der Lizenz dieses Projekts weitergeben darfst. Dazu trägt
jeder Commit eine Zeile

```
Signed-off-by: Vorname Nachname <mail@example.org>
```

– `git commit -s` setzt sie. Beiträge stehen unter derselben Lizenz wie das Projekt,
**AGPL-3.0-or-later** ([`LICENSE`](LICENSE)).

---

## English

Thanks for helping to improve modulstack.app. This repository is the published copy of the core;
it is developed together with WebSuite. A pull request is therefore not merged here but applied by
hand and comes back with the next version, with your name in the commit.

- **Bugs and ideas:** open an issue with the version (Settings → About), steps and what you expected.
  **Never report vulnerabilities as an issue** — see [`SECURITY.md`](SECURITY.md).
- **Code:** `npm run check`, `npm test` and `.venv/bin/pytest` must pass. Every UI text goes through
  `t()`, in German and English.
- **No CLA:** each commit certifies the [Developer Certificate of Origin 1.1](https://developercertificate.org/)
  with a `Signed-off-by:` line (`git commit -s`). Contributions are licensed under
  **AGPL-3.0-or-later** ([`LICENSE`](LICENSE)).
