# -*- coding: utf-8 -*-
import os, sys
# Der Generator liegt in core/tools/.
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "core", "tools"))
from zeichnen import Diagram

d = Diagram("Das Datenmodell", 1300, 690,
            "Eine Datenbank, getrennt über Djangos App-Label. Jede Zeile erbt Owned. Stand 4. Oktober 2026.")

C1, C2, C3, C4, W = 40, 350, 660, 970, 270

# --- Plattform ---
d.box("u",   C1,  90, W, 56, "auth.User  (Django)", [
    "Konto, Passwort, Session-Anmeldung"], "core")
d.box("us",  C1, 176, W, 76, "core.UserSettings", [
    "1:1 zum Konto",
    "theme (JSON) · theme_saved_at",
    "brightness · accent"], "core")
d.box("ms",  C1, 282, W, 76, "core.ModuleSettings", [
    "module · values (JSON)",
    "unique(user, module)",
    "Eine Zeile je Modul, kein gemeinsamer Blob"], "core")
d.box("own", C1, 388, W, 100, "Owned — was jede Tabelle rechts teilt", [
    "id: UUID — der Browser vergibt sie,",
    "eine Sicherung bringt ihre eigene mit",
    "user · created_at",
    "for_user() ist die eine Eigentumsprüfung;",
    "test_ownership.py prüft jedes Modell"], "note")
d.box("ai",  C1, 518, W, 76, "Kein Geheimnis in der Datenbank", [
    "AiProviderSettings (api_key im Klartext)",
    "ist seit 0.7 gelöscht — kein Code rief",
    "je einen solchen Dienst auf"], "note")

# --- Skript ---
d.box("sc", C2,  90, W, 118, "Script", [
    "title · description · tags[]",
    "root_section_id · default_grading",
    "chain_progress · current_version",
    "mastery_achieved · notes_enabled"], "module")
d.box("se", C2, 250, W, 140, "ScriptSection", [
    "section_text · section_order · title · goal",
    "grading: verbatim | gist",
    "key_words[] · key_points[] · note",
    "pos_x / pos_y — Lage im Gesprächsbaum",
    "links_to_script_id — Sprung ins andere Skript"], "module")
d.box("sb", C2, 430, W, 86, "ScriptBranch", [
    "Die Antwort der Gegenseite, als Kante",
    "from_section → to_section · label",
    "position · from_handle · to_handle"], "module")
d.box("so", C2, 556, W, 86, "ScriptOpenAnswer", [
    "Eine Antwort, die kein Zweig abdeckt",
    "from_section · answer_text · resolved",
    "continued_to_section"], "module")

# --- Fassungen und Fortschritt ---
d.box("sv", C3,  90, W, 118, "ScriptVersion", [
    "version · note",
    "snapshot (JSON) — Abschnitte und Zweige,",
    "wie sie damals standen",
    "file_path · file_name",
    "unique(script, version)"], "module")
d.box("sf", C3, 250, W, 90, "ScriptFile", [
    "Die Word-Vorlage einer Fassung",
    "bucket · path · file · mime_type",
    "unique(user, path)"], "data")
d.box("lp", C3, 380, W, 118, "LearningProgress    1:1 zum Abschnitt", [
    "reliability_score (tippen)",
    "speech_score (sprechen)",
    "clean_streak · cue_level 1–5 · lapses",
    "last_practiced · due_at · interval_min"], "logic")
d.box("pa", C3, 540, W, 90, "PracticeAttempt", [
    "mode · channel: typed | spoken",
    "error_count · typed_text · completed_at"], "logic")

# --- Mitschnitt und Vortrag ---
d.box("dr", C4,  90, W, 118, "DeliveryRun", [
    "Ein gesprochener Durchgang durchs Skript,",
    "gemessen an den fünf Vortragsregeln",
    "metrics (JSON) — Werte und Verlauf je Regel",
    "Gehört dem Skript, nicht dem Abschnitt"], "data")
d.box("rec", C4, 380, W, 118, "Recording", [
    "kind: audio | video",
    "→ zwei Tabellennamen auf einem Modell",
    "section · practice_attempt (beide nullbar)",
    "file · duration · file_size · mime_type"], "data")
d.box("hint", C4, 540, W, 90, "Zwei Namen, ein Modell", [
    "audio_recordings und video_recordings sind",
    "dasselbe Modell mit fixed={\"kind\": …} —",
    "die Seiten, die sie lesen, merken nichts davon"], "note")

d.edge("u", "us")
d.edge("us", "ms")
d.edge("sc", "se", "sections")
d.edge("se", "sb", "from/to_section")
d.edge("se", "so", points=[(330, 320), (330, 599)], src_side="l", dst_side="l")
d.edge("sc", "sv")
d.edge("sv", "sf", "über file_path", dashed=True)
d.edge("se", "lp", points=[(645, 320), (645, 439)], src_side="r", dst_side="l")
d.edge("se", "pa", points=[(625, 320), (625, 585)], src_side="r", dst_side="l")
d.edge("sc", "dr", points=[(485, 70), (1105, 70)], src_side="t", dst_side="t")
d.edge("pa", "rec", points=[(940, 585), (940, 439)], src_side="r", dst_side="l")

d.write(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "3-datenmodell.drawio.svg"))
