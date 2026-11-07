# -*- coding: utf-8 -*-
import os, sys
# Der Generator liegt in core/tools/.
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "..", "core", "tools"))
from zeichnen import Diagram

d = Diagram("Ein Übungsdurchgang", 1300, 820,
            "Wo die Lernmethode im Code steht — und wer schreiben darf. Stand 4. Oktober 2026.")

d.group("gl", 20, 70, 800, 710, "Der Durchgang")
d.group("gr", 850, 70, 410, 710, "Der Mitschnitt und seine Auswertung")

d.box("q0", 40, 112, 740, 62, "/scripts/practice — die Sitzung", [
    "Die Termine entscheiden, was drankommt; Abschnitte verschiedener Skripte wechseln sich ab —",
    "sie auseinanderzuhalten ist das meiste daran, einen einzeln abrufbar zu machen"], "plain")

d.box("q1",  40, 200, 240, 86, "tippen", [
    "…/[id]/practice",
    "Hinweisstufe oben,",
    "Feld darunter"], "plain")
d.box("q3", 290, 200, 240, 86, "Kette", [
    "…/[id]/master-practice",
    "A, dann A+B,",
    "dann A+B+C"], "plain")
d.box("q2", 540, 200, 240, 86, "sprechen", [
    "…/[id]/audio-practice",
    "Einwand wird gesprochen,",
    "Mitschnitt läuft"], "plain")

d.box("j0", 40, 318, 740, 106, "Was dabei bewertet wird — reine Funktionen, ohne DOM und ohne Datenbank", [
    "cueLevels.ts — fünf Stufen: Volltext → Anfangsbuchstaben → Satzanfänge → nur das Ziel → blind",
    "errorDetection + mistakes — Wortvergleich, Strafen je Fehlerart; nach dem Fehler zeigen, dann Feld leeren",
    "gist.ts — sinngemäß statt wörtlich, pro Abschnitt wählbar (grading = verbatim | gist)",
    "readAlong + speechRecognition / whisperRecognition — Gesagtes gegen die Vorlage",
    "chunkSize · fillers · sectionOrder · numberWords"], "logic")

d.box("ps", 40, 456, 740, 86, "progressStore.ts — die einzige Schreibstelle", [
    "Drei Seiten erzeugen Durchgänge; ohne diese Stelle driften sie auseinander — so hat die",
    "gesprochene Übung einmal gar nichts gewertet. Höchstens zwei Zeilen je Besuch: ein Fehlschlag",
    "beim ersten Fehler, ein Treffer am Ende. Den Termin setzt nur der Treffer."], "logic")

d.box("r1",  40, 574, 360, 100, "review.ts — wann wieder?", [
    "Staffel in Minuten: 0 · 20 · 180 · 1440 ·",
    "4320 · 10080 · 30240 — der erste Tag entscheidet",
    "Zwei saubere Durchgänge hintereinander,",
    "dann erst die nächste Stufe",
    "Ein Fehler fällt auf Stufe 1 zurück, nicht nach ganz unten"], "logic")
d.box("r2", 420, 574, 360, 100, "chain.ts · progressLevels.ts", [
    "SECURE_SCORE = 11 — ab da darf ein Abschnitt",
    "in die Kette",
    "chain_progress merkt sich, wie weit sie reicht",
    "„Gemeistert\" heißt: tippen und sprechen",
    "ScriptProgressMeter zeigt es an"], "logic")

d.box("d1",  40, 700, 360, 62, "learning_progress", [
    "reliability_score · speech_score · clean_streak",
    "cue_level · due_at · interval_min · lapses"], "data")
d.box("d2", 420, 700, 360, 62, "practice_attempts · scripts.chain_progress", [
    "mode · channel · error_count · typed_text",
    "Ein Protokoll, keine Berechnungsgrundlage"], "data")

A, AW = 870, 370
d.box("a1", A, 112, AW, 86, "mediaRecorder.svelte.ts", [
    "Audio oder Video; die Gerätewahl steht",
    "in den Einstellungen und gilt nur hier",
    "Video kann der Recorder längst — es fehlt",
    "die eigene Route"], "logic")
d.box("a2", A, 212, AW, 100, "recordingStorage → POST /api/media", [
    "Datei und Metadaten in einem Request,",
    "in einer Transaktion",
    "upsert_on = \"storage_path\" findet die Zeile",
    "des ersten Schritts wieder, statt eine",
    "zweite Aufnahme daraus zu machen"], "data")
d.box("a3", A, 326, AW, 100, "speechAnalysis → audioMetrics.worker", [
    "Dekodieren braucht den Hauptfaden,",
    "die Messung läuft im Worker",
    "16 kHz mono: die Tonhöhensuche wächst mit",
    "der Abtastrate, Sprache braucht nicht mehr",
    "Tempo · Pausen · Lautstärke · Tonhöhe"], "logic")
d.box("a4", A, 440, AW, 100, "deliveryRules.ts", [
    "langsam reden · Luft holen · laut ·",
    "sauber erkannt · kräftige Tonalität",
    "fillers.ts zählt die Füllwörter dazwischen",
    "Die Schwellen sind Orientierungswerte —",
    "an einer Stelle gesammelt, nicht verstreut"], "logic")
d.box("a5", A, 568, AW, 76, "DeliveryReport · MetricChart", [
    "Verlauf je Regel innerhalb eines Durchgangs",
    "und über die Durchgänge hinweg",
    "RecordingsList spielt Audio und Video ab"], "plain")
d.box("a6", A, 700, AW, 62, "delivery_runs · audio_recordings", [
    "video_recordings — derselbe Weg, anderer Name",
    "Die Dateien liegen besitzgeprüft in media/"], "data")

d.edge("q0", "q1", points=[(160, 188)], src_side="b", dst_side="t")
d.edge("q0", "q3")
d.edge("q0", "q2", points=[(660, 188)], src_side="b", dst_side="t")
d.edge("q1", "j0", points=[(160, 302)], src_side="b", dst_side="t")
d.edge("q3", "j0")
d.edge("q2", "j0", points=[(660, 302)], src_side="b", dst_side="t")
d.edge("j0", "ps")
d.edge("ps", "r1", points=[(220, 558)], src_side="b", dst_side="t")
d.edge("ps", "r2", points=[(600, 558)], src_side="b", dst_side="t")
d.edge("r1", "d1")
d.edge("r2", "d2")
d.edge("q2", "a1", points=[(830, 243), (830, 148)], src_side="r", dst_side="l")
d.edge("a1", "a2")
d.edge("a2", "a3")
d.edge("a3", "a4")
d.edge("a4", "a5")
d.edge("a5", "a6")

d.write(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "4-uebungsdurchgang.drawio.svg"))
