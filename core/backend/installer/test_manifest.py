"""
Die Tuerschwelle.

Was hier durchkommt, wird danach entpackt und ausgefuehrt. Diese Datei ist
deshalb vor allem eine Sammlung von Angriffen - jeder Test, der *nicht*
fehlschlaegt, waere eine Luecke.
"""

import io
import json
import zipfile

import pytest

from core.backend.installer import manifest as m


def gutes_manifest(**ueberschreibungen):
    data = {
        "name": "tickets",
        "label": "Tickets",
        "version": "1.0.0",
        "requires_core": ">=1.0,<2.0",
        "permissions": ["db"],
    }
    data.update(ueberschreibungen)
    return json.dumps(data)


def installierbar(spec, **anders):
    werte = dict(core_version="1.0.0", taken=set(), installed=set(), npm_packages=set())
    werte.update(anders)
    m.check_installable(spec, **werte)


# --- Form -------------------------------------------------------------------


def test_ein_gutes_manifest_geht_durch():
    spec = m.parse_manifest(gutes_manifest())

    assert spec.name == "tickets"
    assert spec.label == "Tickets"
    assert spec.permissions == ("db",)


def test_kaputtes_json_wird_abgelehnt():
    with pytest.raises(m.ManifestError, match="JSON"):
        m.parse_manifest("{das ist kein json")


def test_ein_array_statt_eines_objekts_wird_abgelehnt():
    with pytest.raises(m.ManifestError):
        m.parse_manifest("[]")


@pytest.mark.parametrize("fehlt", ["name", "version", "requires_core"])
def test_pflichtfelder(fehlt):
    data = json.loads(gutes_manifest())
    del data[fehlt]

    with pytest.raises(m.ManifestError):
        m.parse_manifest(json.dumps(data))


@pytest.mark.parametrize(
    "name",
    [
        "a",               # zu kurz (ab zwei Zeichen, etwa `ki`)
        "Tickets",         # Grossbuchstabe
        "1tickets",        # beginnt mit Ziffer
        "lead-scoring",    # Bindestrich: kein Python-Paket
        "tickets_",        # endet mit Unterstrich
        "a" * 40,          # zu lang
        "../tickets",
        "tick ets",
    ],
)
def test_ungueltige_namen(name):
    with pytest.raises(m.ManifestError, match="kein gueltiger Modulname"):
        m.parse_manifest(gutes_manifest(name=name))


@pytest.mark.parametrize(
    "name", ["core", "admin", "auth", "media", "settings", "sessions", "contenttypes", "dashboard"]
)
def test_vom_kern_belegte_namen(name):
    with pytest.raises(m.ManifestError, match="belegt"):
        m.parse_manifest(gutes_manifest(name=name))


def test_jedes_installierte_app_label_ist_belegt():
    """Die Liste gegen die Wirklichkeit, nicht gegen sich selbst.

    Jedes Django-App-Label ist entweder vom Core reserviert oder gehoert einem
    installierten Modul - dann ist es fuer `check_installable` belegt. Wer eine
    App zu `INSTALLED_APPS` hinzufuegt, ohne dass eins davon gilt, oeffnet eine
    Luecke: ein Paket mit diesem Namen braechte den Server beim Neustart nicht
    mehr hoch.
    """
    from django.apps import apps
    from django.conf import settings

    module = {spec.name for spec in settings.PRODUCT.modules}
    # Erweiterungen: belegt ueber `taken` im Installer (`<modul>_<name>`).
    module |= {ext.app_label for ext in settings.PRODUCT.extensions}
    fehlend = sorted(
        config.label
        for config in apps.get_app_configs()
        if config.label not in m.RESERVED_IDS and config.label not in module
    )
    assert fehlend == [], f"Diese App-Labels sind weder reserviert noch ein Modul: {fehlend}"


def test_unbekannte_berechtigung_wird_abgelehnt_statt_ignoriert():
    with pytest.raises(m.ManifestError, match="Berechtigung"):
        m.parse_manifest(gutes_manifest(permissions=["db", "root"]))


def test_eine_unverstaendliche_kernbedingung_wird_abgelehnt():
    with pytest.raises(m.ManifestError, match="versteht der Core nicht"):
        m.parse_manifest(gutes_manifest(requires_core="^1.0"))


# --- Passt es zu diesem Server? ----------------------------------------------


def test_ein_passendes_paket_geht_durch():
    installierbar(m.parse_manifest(gutes_manifest()))


def test_ein_schon_installierter_name_wird_abgelehnt():
    with pytest.raises(m.ManifestError, match="bereits installiert"):
        installierbar(m.parse_manifest(gutes_manifest()), taken={"tickets"})


def test_falscher_kern_nennt_beide_versionen():
    with pytest.raises(m.ManifestError, match=r"verlangt den Core >=1.0,<2.0, hier läuft 0.8.0"):
        installierbar(m.parse_manifest(gutes_manifest()), core_version="0.8.0")


def test_fehlende_abhaengigkeit():
    spec = m.parse_manifest(gutes_manifest(depends_on=["crm"]))
    with pytest.raises(m.ManifestError, match="braucht 'crm'"):
        installierbar(spec)
    installierbar(spec, installed={"crm"})


def test_npm_pakete_muss_der_kern_schon_haben():
    spec = m.parse_manifest(gutes_manifest(npm_dependencies=["jszip", "linkify"]))
    with pytest.raises(m.ManifestError, match="linkify"):
        installierbar(spec, npm_packages={"jszip"})
    installierbar(spec, npm_packages={"jszip", "linkify"})


# --- Pfade im Archiv --------------------------------------------------------


@pytest.mark.parametrize(
    "name",
    [
        "../../etc/passwd",
        "../x",
        "/etc/passwd",
        "//etc/passwd",
        "a/../../b",             # Ausbruch in der Mitte, nicht am Anfang
        "a/b/../../../c",
        "..",
        ".",
        "",
        "C:/Windows/system32",
        "C:\\Windows\\system32",
        "..\\..\\windows",       # Backslash-Variante
        "a\\..\\..\\b",
        "x\x00.js",              # Nullbyte
    ],
)
def test_gefaehrliche_eintragsnamen(name):
    assert m.is_safe_member(name) is False


@pytest.mark.parametrize(
    "name",
    [
        "manifest.json",
        "frontend/plugin.js",
        "backend/migrations/0001_initial.py",
        "a/b/c/d.txt",
        "datei mit leerzeichen.js",
        "ümlaut.js",
        "..nicht-wirklich/x.js",   # beginnt mit Punkten, ist aber kein ..
        "a..b/c.js",
    ],
)
def test_harmlose_eintragsnamen(name):
    assert m.is_safe_member(name) is True


# --- Das Archiv als Ganzes --------------------------------------------------


def archiv(eintraege, *, symlinks=()):
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as z:
        for name, inhalt in eintraege:
            z.writestr(name, inhalt)
        for name, ziel in symlinks:
            info = zipfile.ZipInfo(name)
            # S_IFLNK | 0777, so wie `zip --symlinks` es schreibt.
            info.external_attr = (0o120777 << 16)
            z.writestr(info, ziel)
    puffer.seek(0)
    return zipfile.ZipFile(puffer)


def test_ein_gesundes_archiv_geht_durch():
    z = archiv([("module.json", gutes_manifest()), ("frontend/module.ts", "export {}")])

    bericht = m.check_archive(z)

    assert len(bericht.members) == 2
    assert bericht.unpacked_bytes > 0


def test_ein_ausbruch_im_archiv_wird_abgelehnt():
    z = archiv([("module.json", gutes_manifest()), ("../../etc/passwd", "boese")])

    with pytest.raises(m.ManifestError, match="herauszeigt"):
        m.check_archive(z)


def test_eine_symbolische_verknuepfung_wird_abgelehnt():
    """
    Ein Symlink zeigt nach dem Entpacken, wohin er will - ein spaeterer
    Schreibzugriff ginge dann dorthin statt ins Plugin-Verzeichnis.
    """
    z = archiv([("module.json", gutes_manifest())], symlinks=[("link", "/etc/passwd")])

    with pytest.raises(m.ManifestError, match="Verknüpfung"):
        m.check_archive(z)


def test_zu_viele_eintraege_werden_abgelehnt():
    z = archiv([(f"datei{i}.txt", "x") for i in range(m.MAX_ENTRIES + 1)])

    with pytest.raises(m.ManifestError, match="Einträge"):
        m.check_archive(z)


def test_eine_zip_bombe_wird_abgelehnt():
    """Ein kleines Archiv, das beim Entpacken die Platte fuellt."""
    z = archiv([("gross.bin", "\0" * (m.MAX_UNPACKED_BYTES + 1))])

    with pytest.raises(m.ManifestError, match="entpackt"):
        m.check_archive(z)


def test_ein_unplausibles_kompressionsverhaeltnis_wird_abgelehnt():
    # Unter der Groessengrenze, aber 4 MB Nullen packen sich auf wenige Bytes.
    z = archiv([("a.bin", "\0" * (4 * 1024 * 1024))])

    with pytest.raises(m.ManifestError, match="komprimiert"):
        m.check_archive(z)


def test_ein_zu_grosses_archiv_wird_abgelehnt_ohne_es_zu_lesen():
    z = archiv([("module.json", gutes_manifest())])

    with pytest.raises(m.ManifestError, match="größer"):
        m.check_archive(z, archive_bytes=m.MAX_ARCHIVE_BYTES + 1)


def test_die_pruefung_laeuft_vor_dem_entpacken():
    """
    Der eigentliche Punkt der Reihenfolge.

    `check_archive` darf nichts schreiben - es liest nur das Inhaltsverzeichnis.
    Wer erst entpackt und dann prueft, hat die Datei schon auf der Platte.
    """
    z = archiv([("module.json", gutes_manifest()), ("../ausbruch", "x")])

    with pytest.raises(m.ManifestError):
        m.check_archive(z)

    # Das Archiv ist danach immer noch lesbar - es wurde nichts verbraucht.
    assert "module.json" in z.namelist()


# --- module.json und Aufbau aus dem Archiv ----------------------------------


def test_manifest_wird_aus_dem_archiv_gelesen():
    z = archiv([("module.json", gutes_manifest())])

    assert m.read_manifest_from(z).name == "tickets"


def test_ein_archiv_ohne_manifest_wird_abgelehnt():
    z = archiv([("frontend/module.ts", "export {}")])

    with pytest.raises(m.ManifestError, match="module.json"):
        m.read_manifest_from(z)


def test_ein_gepackter_ordner_statt_seines_inhalts_wird_erklaert():
    """An der Wurzel, nicht irgendwo im Baum - und die Meldung sagt, wie man packt."""
    z = archiv([("tickets/module.json", gutes_manifest())])

    with pytest.raises(m.ManifestError, match="npm run pack"):
        m.read_manifest_from(z)


def test_node_modules_gehoert_nicht_ins_paket():
    z = archiv([("module.json", gutes_manifest()), ("node_modules/x/index.js", "")])

    with pytest.raises(m.ManifestError, match="gehört nicht hinein"):
        m.check_layout(z, m.parse_manifest(gutes_manifest()))


def test_backend_braucht_apps_py_mit_dem_namen_als_label():
    spec = m.parse_manifest(gutes_manifest())
    ohne = archiv([("module.json", gutes_manifest()), ("backend/__init__.py", "")])
    with pytest.raises(m.ManifestError, match="apps.py"):
        m.check_layout(ohne, spec)

    falsch = archiv([("backend/apps.py", 'class C:\n    label = "anders"\n')])
    with pytest.raises(m.ManifestError, match="label = 'anders'"):
        m.check_layout(falsch, spec)

    richtig = archiv([("backend/apps.py", 'class C:\n    label = "tickets"\n')])
    m.check_layout(richtig, spec)
