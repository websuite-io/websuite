# -*- coding: utf-8 -*-
import os, sys
# Der Generator liegt in core/tools/.
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "core", "tools"))
from zeichnen import Diagram

d = Diagram("Die Modulgrenze", 1260, 920,
            "Was die Plattform ist, was ein Modul ist — und was vom Plugin-Vertrag schon steht. Stand 11. Oktober 2026.")

d.group("gk", 20, 70, 560, 476, "Kern — kennt kein Modul")
d.group("gm", 660, 70, 560, 476, "Modul „Skript üben\" — meldet sich an")

K, W = 40, 520
d.box("k1", K, 112, W, 86, "core/backend/registry", [
    "register_table() · register_router() · register_backup()",
    "TABLES · TABLE_OWNERS · ROUTERS · BACKUPS",
    "activation.py liest product.json und module.json vor dem Start —",
    "ein Modul fehlt, wenn das Produkt es nicht nennt, nicht durch Entfernen"], "core")
d.box("k2", K, 210, W, 86, "database/tables.py — die Form einer Tabelle", [
    "Table(model, columns, readonly, fixed, owned_via,",
    "      column_source, upsert_on)",
    "Die vier Sonderfälle standen früher als isinstance(row, Recording)",
    "im generischen Layer — erst seitdem ist /api/db modulneutral"], "core")
d.box("k3", K, 308, W, 62, "db_api · settings_api · account · backup", [
    "Kennen kein einziges Modell. Was kein Modul angemeldet hat,",
    "existiert für den Browser nicht (Http404 statt stiller Leerliste)"], "core")
d.box("k4", K, 382, W, 62, "database/ · platform/models.py (label core)", [
    "Owned (abstrakt) · UserSettings · ModuleSettings",
    "Owned ist abstrakt: kein Umzug dieser Klasse kostet eine Migration"], "core")
d.box("k5", K, 456, W, 70, "core/frontend", [
    "registry.ts (rechnet) · registry.svelte.ts (hält) · Einstellungen",
    "Leiste, Übersicht und Einstellungsseite lesen nur, was angemeldet ist",
    "platform/types.ts — was in jedem Modul dasselbe bedeutet"], "core")

M = 680
d.box("m1", M, 112, W, 86, "modules/scripts/backend/apps.py — ready()", [
    "register_tables(TABLES, module=\"scripts\")",
    "register_router(\"/media\")",
    "register_backup(ScriptsBackup())",
    "Django ruft es einmal: nach den Modellen, vor der ersten Anfrage"], "module")
d.box("m2", M, 210, W, 86, "tables.py — 10 Tabellen", [
    "scripts · script_sections · script_branches · script_versions",
    "script_open_answers · learning_progress · practice_attempts",
    "delivery_runs · audio_recordings · video_recordings",
    "Die letzten beiden sind zwei Namen auf einem Modell (fixed={kind})"], "module")
d.box("m3", M, 308, W, 62, "media.py · backup_io.py", [
    "Mitschnitte und der Sicherungsbeitrag samt file_stats. Konto und",
    "Passwort gehören seit dem Umbau nach dem White Paper dem Kern"], "module")
d.box("m4", M, 382, W, 62, "models.py", [
    "10 fachliche Modelle von Owned — die Eigentumsprüfung gibt es geschenkt",
    "Seit 0.7 ohne AiProviderSettings: kein Schlüssel im Klartext mehr"], "module")
d.box("m5", M, 456, W, 70, "modules/scripts/frontend/module.ts", [
    "modules.register({ id: \"scripts\", icon: \"FileText\",",
    "                   href: \"/scripts\", order: 10, builtin: true })",
    "+ settings (Reiter „Üben“) · backupLabels"], "module")

d.edge("m1", "k1", "register_*()")
d.edge("m5", "k5", "modules.register()")

d.group("gp", 20, 580, 1200, 310,
        "Teil B — der Vertrag für fremde Plugins (Roadmap 1.0, Schritte 10–14)")
P1, P2, P3, PW = 40, 445, 850, 360
d.box("p1", P1, 620, PW, 128, "installer/manifest.py — die Türschwelle", [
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
    "wandern aus dem Kern ins Modul; wer nur das CRM",
    "benutzt, lädt sie nie",
    "— noch nicht gebaut"], "planned")
d.box("p4", P1, 760, PW, 108, "Schritt 12 — ein zweites Plugin", [
    "hello: ein Modell, eine Tabelle, eine Seite,",
    "ein Einstellungs-Abschnitt",
    "Beweist den Vertrag, ohne dass der Kern",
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
