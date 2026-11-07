# -*- coding: utf-8 -*-
import os, sys
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "quelle"))
from zeichnen import Diagram

d = Diagram("Überblick — die zwei Hälften", 1300, 880,
            "Browser und Server, und was zwischen ihnen auf der Leitung liegt. Stand 4. Oktober 2026.")

d.group("gb", 20, 70, 520, 780, "Browser — SvelteKit als Einzelseiten-Anwendung (ssr = false, adapter-static)")
d.group("gs", 700, 70, 520, 780, "Server — Django 6.1 + django-ninja")

X, W = 40, 480
d.box("b1", X, 110, W, 58, "src/app.html + Inline-Skript", [
    "Design, Helligkeit und Akzentfarbe stehen vor dem ersten Zeichnen",
    "— sonst blitzt die Vorgabe auf (THEME_STYLE_ID hält beide Seiten zusammen)"], "plain")
d.box("b2", X, 184, W, 68, "+layout.svelte — der Rahmen", [
    "Seitenleiste · Kopfzeile · Auth-Wächter (authResolved) · ConfirmDialog · Toaster",
    "registerBuiltins() läuft hier, vor der Vorlage — das Gegenstück zu Djangos ready()"], "core")
d.box("b3", X, 268, W, 62, "Modul-Registry", [
    "registry.ts rechnet (prüfbar) · registry.svelte.ts hält den $state",
    "builtins.ts meldet an · AppSidebar und /dashboard lesen nur href"], "core")
d.box("b4", X, 346, W, 92, "Routen — SPA, fallback index.html", [
    "/login · /dashboard (Modulübersicht)",
    "/scripts · /scripts/import · /scripts/practice (Termine, skriptübergreifend)",
    "/scripts/[id] · …/edit · …/practice · …/audio-practice · …/master-practice",
    "/settings · (geplant: /m/[plugin]/[...rest] für geladene Bündel)"], "plain")
d.box("b5", X, 454, W, 80, "Lernlogik — reine Funktionen, ohne DOM", [
    "review (Staffel, Termine) · cueLevels (Hinweisstufen) · chain (Verkettung)",
    "gist · mistakes · errorDetection · chunkSize · fillers · sectionOrder",
    "22 Vitest-Dateien: Staffeln kann man nicht ansehen, nur durchrechnen"], "logic")
d.box("b6", X, 550, W, 80, "Medien und Sprache im Browser", [
    "mediaRecorder (Audio/Video) · audioMetrics.worker (Tempo, Pausen, Tonhöhe)",
    "speechRecognition (Web Speech) · whisperRecognition (transformers.js, lokal)",
    "monaco (CSS-Editor) · @xyflow/svelte (Gesprächsbaum) · jszip (Sicherung)"], "logic")
d.box("b7", X, 646, W, 72, "Datenschicht — api/db.ts → api/restClient.ts", [
    "Ein Ausschnitt des PostgREST-Dialekts: .from().select().eq().order()",
    "27 Dateien sprechen ihn; deshalb war der Umzug weg vom Browser-Speicher bezahlbar",
    "csrf.ts liest Djangos Zeichen aus dem Cookie zurück"], "data")
d.box("b8", X, 734, W, 72, "Was im Browser bleibt", [
    "localStorage: Design, Helligkeit, Akzent, Geräte-Wahl — Gerätesachen",
    "IndexedDB nur im Test (test/fake-db/ spricht denselben Dialekt),",
    "kein zweiter Betriebsmodus: die App läuft nur gegen den Server"], "plain")

d.box("wire", 556, 390, 128, 160, "fetch /api", [
    "same-origin",
    "Session-Cookie",
    "X-CSRFToken",
    "",
    "Vite-Proxy (dev)",
    "Caddy (geplant)"], "wire")

XS, WS = 720, 480
d.box("s1", XS, 110, WS, 54, "modulstack_api/urls.py", [
    "/admin/ und /api/ — keine Seitenroute, das Frontend liegt statisch beim Proxy"], "core")
d.box("s2", XS, 180, WS, 62, "core/api.py — eine NinjaAPI", [
    "auth=django_auth (Session + CSRF) · IntegrityError → 400 mit lesbarem Satz",
    "Schleife über ROUTERS statt handgeschriebener Liste"], "core")
d.box("s3", XS, 258, WS, 88, "Plattform-Endpunkte", [
    "/api/auth — anmelden, abmelden, me, Passwort",
    "/api/db/<tabelle> — core/db_api.py, kennt kein einziges Modell",
    "/api/settings — Konto und Module in einer Transaktion",
    "core/backup.py — Rahmen der Sicherung (Format, Reihenfolge, Aufräumen)"], "core")
d.box("s4", XS, 362, WS, 76, "core/registry.py — wo Module sich eintragen", [
    "TABLES · TABLE_OWNERS · ROUTERS · BACKUPS",
    "Gefüllt in AppConfig.ready(), gelesen erst im Request",
    "Doppelter Name scheitert laut (RegistryError), nicht still"], "core")
d.box("s5", XS, 454, WS, 88, "Modul scripts — heute App, morgen Plugin", [
    "apps.py ready(): register_tables(TABLES) · register_router /auth, /account, /media",
    "register_backup(ScriptsBackup())",
    "tables.py: 10 Tabellen als Table(...) — columns, readonly, fixed, owned_via",
    "Die Plattform kennt das Modul nicht; das Modul meldet sich bei ihr"], "module")
d.box("s6", XS, 558, WS, 72, "Modelle", [
    "core: Owned (UUID, user, created_at) · UserSettings · ModuleSettings",
    "scripts: Script, ScriptSection, ScriptBranch, ScriptVersion, ScriptFile,",
    "ScriptOpenAnswer, LearningProgress, PracticeAttempt, Recording, DeliveryRun"], "module")
d.box("s7", XS, 646, WS, 56, "SQLite — backend/db.sqlite3", [
    "Eine Datenbank für alle Module, getrennt über Djangos App-Label",
    "PostgreSQL ist geplant (todos/TODO-Betrieb.md), noch nicht gebaut"], "data")
d.box("s8", XS, 718, WS, 88, "backend/media/ — Dateien", [
    "recordings/<jahr>/<monat>/… Audio- und Video-Mitschnitte",
    "script-files/… die Word-Vorlage einer importierten Fassung",
    "Nie öffentlich: jeder Lesezugriff wird besitzgeprüft und dann",
    "per X-Accel-Redirect an den Proxy abgegeben — Django streamt nicht selbst"], "data")

d.edge("b7", "wire", points=[(620, 682)], src_side="r", dst_side="b")
d.edge("wire", "s1", points=[(620, 137)], src_side="t", dst_side="l")
d.edge("s3", "s4", "")
d.edge("s5", "s4", "meldet an", points=[(1252, 498), (1252, 400)], src_side="r", dst_side="r")
d.edge("s5", "s6", "")
d.edge("s6", "s7", "")
d.edge("b2", "b3", "")
d.edge("b3", "b4", "")

d.write(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "1-ueberblick.drawio.svg"))
