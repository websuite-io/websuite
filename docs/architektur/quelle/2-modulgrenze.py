# -*- coding: utf-8 -*-
import os, sys
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "quelle"))
from zeichnen import Diagram

d = Diagram("Die Modulgrenze", 1260, 920,
            "Was die Plattform ist, was ein Modul ist — und was vom Plugin-Vertrag schon steht. Stand 4. Oktober 2026.")

d.group("gk", 20, 70, 560, 476, "Core — kennt kein Modul")
d.group("gm", 660, 70, 560, 476, "Modul „Skript üben\" — meldet sich an")

K, W = 40, 520
d.box("k1", K, 112, W, 86, "core/registry.py", [
    "register_table() · register_router() · register_backup()",
    "TABLES · TABLE_OWNERS · ROUTERS · BACKUPS",
    "Nicht leerbar: ein Modul wird abgeschaltet, indem es nicht in",
    "INSTALLED_APPS steht — nicht, indem jemand einen Eintrag entfernt"], "core")
d.box("k2", K, 210, W, 86, "core/tables.py — die Form einer Tabelle", [
    "Table(model, columns, readonly, fixed, owned_via,",
    "      column_source, upsert_on)",
    "Die vier Sonderfälle standen früher als isinstance(row, Recording)",
    "im generischen Layer — erst seitdem ist /api/db modulneutral"], "core")
d.box("k3", K, 308, W, 62, "core/db_api.py · settings_api.py · backup.py", [
    "Kennen kein einziges Modell. Was kein Modul angemeldet hat,",
    "existiert für den Browser nicht (Http404 statt stiller Leerliste)"], "core")
d.box("k4", K, 382, W, 62, "core/models.py", [
    "Owned (abstrakt) · UserSettings · ModuleSettings",
    "Weil Owned abstrakt ist, kostete der Umzug nach core keine Migration"], "core")
d.box("k5", K, 456, W, 70, "Frontend-Core", [
    "registry.ts (rechnet) · registry.svelte.ts (hält) · builtins.ts",
    "AppSidebar und /dashboard lesen nur id, label, icon, href, children",
    "platform/types.ts — was in jedem Modul dasselbe bedeutet"], "core")

M = 680
d.box("m1", M, 112, W, 86, "scripts/apps.py — ready()", [
    "register_tables(TABLES, module=\"scripts\")",
    "register_router(\"/auth\" · \"/account\" · \"/media\")",
    "register_backup(ScriptsBackup())",
    "Django ruft es einmal: nach den Modellen, vor der ersten Anfrage"], "module")
d.box("m2", M, 210, W, 86, "scripts/tables.py — 10 Tabellen", [
    "scripts · script_sections · script_branches · script_versions",
    "script_open_answers · learning_progress · practice_attempts",
    "delivery_runs · audio_recordings · video_recordings",
    "Die letzten beiden sind zwei Namen auf einem Modell (fixed={kind})"], "module")
d.box("m3", M, 308, W, 62, "scripts/account.py · media.py · backup_io.py", [
    "Konto, Mitschnitte und der Sicherungsbeitrag — sie hängen an den",
    "Modellen dieses Moduls und bleiben deshalb hier"], "module")
d.box("m4", M, 382, W, 62, "scripts/models.py", [
    "10 fachliche Modelle von Owned — die Eigentumsprüfung gibt es geschenkt",
    "Dazu AiProviderSettings: nur über den Admin, nie über /api/db"], "module")
d.box("m5", M, 456, W, 70, "modules/scripts/module.ts", [
    "modules.register({ id: \"scripts\", icon: \"FileText\",",
    "                   href: \"/scripts\", order: 10, builtin: true })",
    "modules/scripts/types.ts — was nur in diesem Modul etwas bedeutet"], "module")

d.edge("m1", "k1", "register_*()")
d.edge("m5", "k5", "modules.register()")

d.group("gp", 20, 580, 1200, 310,
        "Teil B — der Vertrag für fremde Plugins (todos/TODO-Plugin.md, Schritte 10–14)")
P1, P2, P3, PW = 40, 445, 850, 360
d.box("p1", P1, 620, PW, 128, "core/manifest.py — die Türschwelle", [
    "Steht schon, samt test_manifest.py:",
    "· parse_manifest: Kennungsmuster, reservierte",
    "  Namen, apiVersion, Berechtigungen",
    "· check_compatible: exakte Svelte-Fassung —",
    "  zwei Laufzeiten scheitern sonst lautlos",
    "· check_archive: Pfadausbruch, Symlinks,",
    "  ZIP-Bombe — geprüft vor dem Entpacken"], "core")
d.box("p2", P2, 620, PW, 128, "Schritt 10 — SDK und Lader", [
    "@modulstack/sdk als eigener Einstiegspunkt",
    "Import-Map in app.html (eine Svelte-Laufzeit)",
    "Sammelroute m/[plugin]/[...rest]",
    "Auslieferung über /api/plugins/<id>/<datei>,",
    "nach dem Muster von media.py",
    "— noch nicht gebaut"], "planned")
d.box("p3", P3, 620, PW, 128, "Schritt 11 — „Skript üben\" wird Plugin", [
    "app_label bleibt scripts → keine Datenmigration",
    "Nebengewinn: 26 MB ONNX-WASM und 4 MB Monaco",
    "wandern aus dem Core ins Modul; wer nur das CRM",
    "benutzt, lädt sie nie",
    "— noch nicht gebaut"], "planned")
d.box("p4", P1, 760, PW, 108, "Schritt 12 — ein zweites Plugin", [
    "hello: ein Modell, eine Tabelle, eine Seite,",
    "ein Einstellungs-Abschnitt",
    "Beweist den Vertrag, ohne dass der Core",
    "angefasst werden muss",
    "— noch nicht gebaut"], "planned")
d.box("p5", P2, 760, PW, 108, "Schritt 13 — Installationsoberfläche", [
    "Reiter „Plugins\" in den Einstellungen",
    "Entpacken, migrieren, neu starten — der Neustart",
    "ist unvermeidlich (Djangos App-Registry friert ein)",
    "Zielordner immer aus der geprüften Kennung",
    "— noch nicht gebaut"], "planned")
d.box("p6", P3, 760, PW, 108, "Schritt 14 — Signatur und Rechte", [
    "Berechtigungen durchsetzen: db · media ·",
    "network · settings",
    "Unbekanntes wird abgelehnt, nicht ignoriert",
    "Jede Ablehnung mit einem Satz, der sagt,",
    "was zu tun ist — noch nicht gebaut"], "planned")

d.write(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "2-modulgrenze.drawio.svg"))
