# Skript 0.9 — Video und Teleprompter

**Status:** ○ geplant. Braucht für den Teleprompter am Handy den [Handy-Rahmen aus Core 0.8](../../../../roadmap/v0-8/index.md#der-rahmen-fürs-handy).
Gebaut wird am Mac (über `localhost` sind Kamera und Mikrofon frei); **am Handy prüfbar** erst
mit dem Server aus [Core 1.1](../../../../roadmap/v1-1/index.md) — ohne HTTPS gibt dort kein
Browser Kamera oder Mikrofon frei.

| Punkt | Aufwand | Status |
|---|---|---|
| [Video als eigener Modus](#video-als-eigener-modus) | 3–4,5 Tage | ○ |
| [Teleprompter am Handy](#teleprompter-am-handy) | etwa eine Woche (Funktionsliste: L) | ○ |

Beide Punkte stehen ausführlich im Betriebsplan unter
[„Danach"](../../../../roadmap/v1-1/betrieb.md#11-danach), dort mit den Fallen, die sonst verloren gehen.

## Video als eigener Modus

**Heute.** Video ist **zu etwa 90 % gebaut**: `mediaRecorder.svelte.ts` kann Video
vollständig, `Recording` hat `kind` audio|video, Upload und besitzgeprüfte Auslieferung
stehen, `RecordingsList.svelte` spielt Video ab. Es fehlt eine eigene Route, Hochformat und
die Produktions-Ergonomie. Heute ist Video die dritte Stufe eines Reglers „Mitschnitt" auf
einer Seite namens **„Audio-Üben"**, und der Regler vergisst seine Stellung bei jedem
Neuladen.

**Umsetzung.** Vor der neuen Seite zwei Extraktionen aus `modules/scripts/frontend/pages/AudioPracticePage.svelte`, und
die Seite im gleichen Zug umstellen: `modules/scripts/frontend/lib/scriptRun.svelte.ts` (Laden, Tokenisierung,
Baumpfad) und `modules/scripts/frontend/components/Teleprompter.svelte` (Wortdarstellung, Autoscroll). Dann die
Videoseite mit Hochformat, `facingMode`, Takes je Abschnitt, Download, Vollbild und Wake Lock.

**Dateien.** `modules/scripts/frontend/pages/AudioPracticePage.svelte`,
`modules/scripts/frontend/lib/mediaRecorder.svelte.ts`, neu `modules/scripts/frontend/lib/scriptRun.svelte.ts` und
`modules/scripts/frontend/components/Teleprompter.svelte`.

**Fertig, wenn** eine Aufnahme im Hochformat je Abschnitt auf dem iPhone entsteht, hochlädt
und abspielt — auch nach einem App-Wechsel mitten im Take. Die acht Fallen dafür stehen
unter [Fallen für die Video-Etappe](../../../../roadmap/v1-1/betrieb.md#fallen-für-die-video-etappe-damit-sie-nicht-vergessen-werden).

## Teleprompter am Handy

**Heute.** Die App ist für den Desktop gebaut. Die Übungsseite ist teilweise handytauglich
(Steuerleiste), sonst nichts.

**Umsetzung.** Der **Teleprompter** im Hochformat
([CRM-Funktionsliste, Punkt 26](../../../crm/roadmap/funktionsliste.md#26-mobile-teleprompter--und-aufnahmeansicht)),
gebaut auf `Teleprompter.svelte` aus dem Videopunkt oben. `viewport-fit`, Safe Area und
Touch-Knopfgrössen kommen aus dem Core. Die Lead-Liste mit Anruf-Knopf, der zweite
Handy-Bildschirm aus dem alten Plan, gehört dem [CRM](../../../crm/roadmap/v0-1/index.md).

**Fertig, wenn** sich ein Videoskript am Handy als Teleprompter aufsagen und aufnehmen lässt.
