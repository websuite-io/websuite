"""Installieren und Deinstallieren - mit gespielten Befehlen, ohne npm und ohne Neustart."""

import io
import json
import zipfile
from pathlib import Path

import pytest

from core.backend.installer import jobs, runner
from core.backend.installer.jobs import DONE, FAILED, RESTARTING, SKIPPED
from core.backend.registry.state import ModuleState, read_state, write_state

MODULE_JSON = {"name": "tickets", "label": "Tickets", "version": "1.0.0", "requires_core": ">=1.0"}


def paket(path: Path, eintraege: dict | None = None) -> Path:
    eintraege = eintraege if eintraege is not None else {
        "module.json": json.dumps(MODULE_JSON),
        "__init__.py": "",
        "backend/__init__.py": "",
        "backend/apps.py": 'class C:\n    label = "tickets"\n',
        "frontend/module.ts": "export function register() {}\n",
    }
    with zipfile.ZipFile(path, "w") as z:
        for name, text in eintraege.items():
            z.writestr(name, text)
    return path


class Befehle:
    """Merkt sich jeden Befehl; scheitert, wenn er `fail` enthaelt."""

    def __init__(self, fail: str | None = None):
        self.calls: list[list[str]] = []
        self.fail = fail

    def __call__(self, cmd, env):
        self.calls.append(cmd)
        if self.fail and self.fail in " ".join(cmd):
            return 1, "Error: kaputt\nZeile 2"
        if cmd[0] == "npm":
            Path(env["MODULSTACK_BUILD_DIR"]).mkdir(parents=True)
            (Path(env["MODULSTACK_BUILD_DIR"]) / "index.html").write_text("neu")
        return 0, "ok"

    def ran(self, *words):
        return any(all(w in c for w in words) for c in self.calls)


@pytest.fixture
def welt(tmp_path):
    root = tmp_path / "repo"
    (root / "modules" / "learn").mkdir(parents=True)
    (root / "build" / "app").mkdir(parents=True)
    (root / "build" / "app" / "index.html").write_text("alt")
    data = tmp_path / "data"
    write_state(data, ModuleState(("learn",)))
    return root, data


def kontext(welt, befehle, **anders):
    root, data = welt
    neustarts = []
    vergessen = []
    werte = dict(
        data_dir=data,
        root=root,
        core_version="1.0.0",
        installed={"learn": ()},
        manage=["manage.py"],
        build=["npm", "run", "build"],
        restart=lambda: neustarts.append(True),
        run=befehle,
        forget_settings=vergessen.append,
    )
    werte.update(anders)
    ctx = runner.Context(**werte)
    ctx.neustarts, ctx.vergessen = neustarts, vergessen
    return ctx


def installiere(ctx, path):
    job = runner.new_job("install")
    jobs.acquire(ctx.data_dir, job.id)
    return runner.install(ctx, job, path)


# --- Installieren -----------------------------------------------------------


def test_installieren_von_anfang_bis_neustart(welt, tmp_path):
    befehle = Befehle()
    ctx = kontext(welt, befehle)
    job = installiere(ctx, paket(tmp_path / "t.zip"))

    assert job.status == RESTARTING, job.error
    assert [s.state for s in job.steps] == [DONE] * 6 + ["running"]
    assert (ctx.root / "modules" / "tickets" / "backend" / "apps.py").exists()
    assert read_state(ctx.data_dir).modules == ("learn", "tickets")
    assert befehle.ran("npm") and befehle.ran("migrate") and befehle.ran("check")
    # Das neue Frontend ist eingeschoben, das alte liegt daneben.
    assert (ctx.root / "build" / "app" / "index.html").read_text() == "neu"
    assert (ctx.root / "build" / "app-prev" / "index.html").read_text() == "alt"
    assert ctx.neustarts == [True]
    assert not jobs.busy(ctx.data_dir)
    assert not (tmp_path / "t.zip").exists()


def test_scheitert_das_bauen_bleibt_alles_wie_es_war(welt, tmp_path):
    ctx = kontext(welt, Befehle(fail="npm"))
    job = installiere(ctx, paket(tmp_path / "t.zip"))

    assert job.status == FAILED
    assert job.step("bauen").state == FAILED
    assert "Das Bauen ist gescheitert" in job.error and "kaputt" in job.error
    assert job.step("migrieren").state == SKIPPED
    assert not (ctx.root / "modules" / "tickets").exists()
    assert any(p.name.startswith("tickets-abgebrochen") for p in (ctx.data_dir / "trash").iterdir())
    assert read_state(ctx.data_dir).modules == ("learn",)
    assert (ctx.root / "build" / "app" / "index.html").read_text() == "alt"
    assert ctx.neustarts == []
    assert not jobs.busy(ctx.data_dir)


def test_scheitert_der_probestart_kommen_die_tabellen_wieder_weg(welt, tmp_path):
    befehle = Befehle(fail="check")
    ctx = kontext(welt, befehle)
    job = installiere(ctx, paket(tmp_path / "t.zip"))

    assert job.status == FAILED
    assert befehle.ran("migrate", "tickets", "zero")
    assert read_state(ctx.data_dir).modules == ("learn",)
    assert not (ctx.root / "build" / "app-next").exists()
    assert ctx.neustarts == []


def test_ein_boeses_paket_kommt_nicht_auf_die_platte(welt, tmp_path):
    ctx = kontext(welt, Befehle())
    job = installiere(ctx, paket(tmp_path / "t.zip", {"module.json": json.dumps(MODULE_JSON), "../../x": "boese"}))

    assert job.status == FAILED and job.step("pruefen").state == FAILED
    assert "herauszeigt" in job.error
    assert not (ctx.root / "modules" / "tickets").exists()
    assert not (ctx.root.parent / "x").exists()


def test_ein_schon_vorhandener_ordner_ist_belegt(welt, tmp_path):
    ctx = kontext(welt, Befehle())
    (ctx.root / "modules" / "tickets").mkdir()
    job = installiere(ctx, paket(tmp_path / "t.zip"))
    assert job.status == FAILED and "bereits installiert" in job.error


def test_ohne_bauen_wird_der_schritt_ausgelassen(welt, tmp_path):
    ctx = kontext(welt, Befehle(), build=None)
    job = installiere(ctx, paket(tmp_path / "t.zip"))
    assert job.status == RESTARTING
    assert job.step("bauen").state == SKIPPED
    assert (ctx.root / "build" / "app" / "index.html").read_text() == "alt"


# --- Deinstallieren ---------------------------------------------------------


def deinstalliere(ctx, name, **options):
    job = runner.new_job("uninstall", name, options)
    jobs.acquire(ctx.data_dir, job.id)
    return runner.uninstall(ctx, job)


def test_deinstallieren_mit_tabellen(welt):
    befehle = Befehle()
    ctx = kontext(welt, befehle)
    job = deinstalliere(ctx, "learn", drop_tables=True)

    assert job.status == RESTARTING, job.error
    assert befehle.ran("migrate", "learn", "zero")
    assert befehle.ran("medien_entfernen", "learn")
    assert ctx.vergessen == ["learn"]
    assert not (ctx.root / "modules" / "learn").exists()
    assert read_state(ctx.data_dir) == ModuleState((), frozenset(), frozenset({"learn"}))
    assert ctx.neustarts == [True]


def test_deinstallieren_ohne_tabellen_laesst_die_daten(welt):
    befehle = Befehle()
    ctx = kontext(welt, befehle)
    job = deinstalliere(ctx, "learn")

    assert job.status == RESTARTING
    assert job.step("tabellen").state == SKIPPED
    assert not befehle.ran("zero")
    assert not befehle.ran("medien_entfernen")
    assert ctx.vergessen == []


def test_was_ein_anderes_modul_braucht_bleibt(welt):
    ctx = kontext(welt, Befehle(), installed={"learn": (), "crm": ("learn",)})
    job = deinstalliere(ctx, "learn")
    assert job.status == FAILED and "'crm' braucht 'learn'" in job.error
    assert (ctx.root / "modules" / "learn").exists()


def test_scheitert_der_probestart_kommt_der_ordner_zurueck(welt):
    ctx = kontext(welt, Befehle(fail="check"))
    job = deinstalliere(ctx, "learn")

    assert job.status == FAILED
    assert (ctx.root / "modules" / "learn").exists()
    # Zurueck heisst: installiert, aber abgeschaltet - der sichere Zustand.
    assert read_state(ctx.data_dir) == ModuleState(("learn",), frozenset({"learn"}))


# --- Nach dem Neustart --------------------------------------------------------


def test_fertig_ist_es_erst_wenn_der_neue_server_das_modul_hat():
    job = runner.new_job("install", "tickets")
    job.status = RESTARTING
    assert runner.settle(job, {"learn"}).status == RESTARTING
    assert runner.settle(job, {"learn", "tickets"}).status == DONE

    weg = runner.new_job("uninstall", "learn")
    weg.status = RESTARTING
    assert runner.settle(weg, {"learn"}).status == RESTARTING
    assert runner.settle(weg, set()).status == DONE


def test_nur_ein_auftrag_zur_zeit(tmp_path):
    jobs.acquire(tmp_path, "a")
    with pytest.raises(jobs.JobError, match="schon"):
        jobs.acquire(tmp_path, "b")
    jobs.release(tmp_path)
    jobs.acquire(tmp_path, "b")


# --- Erweiterungen und Aktualisieren ---------------------------------------------

EXT_JSON = {"name": "zitat", "module": "learn", "label": "Zitat", "version": "0.1.0", "requires_core": ">=1.0"}


def erweiterungspaket(path: Path, **daten) -> Path:
    return paket(path, {
        "extension.json": json.dumps({**EXT_JSON, **daten}),
        "__init__.py": "",
        "backend/__init__.py": "",
        "backend/apps.py": 'class C:\n    label = "learn_zitat"\n',
        "frontend/extension.ts": "export function register() {}\n",
    })


def mit_versionen(welt, befehle, **anders):
    return kontext(welt, befehle, versions={"learn": "1.0.0"}, **anders)


def test_erweiterung_wird_im_ordner_ihres_moduls_installiert(welt, tmp_path):
    root, data = welt
    ctx = mit_versionen(welt, Befehle())
    job = installiere(ctx, erweiterungspaket(tmp_path / "e.zip"))
    assert job.status == RESTARTING, job.error
    ziel = root / "modules" / "learn" / "extensions" / "zitat"
    assert (ziel / "extension.json").is_file()
    assert (root / "modules" / "learn" / "extensions" / "__init__.py").is_file()
    assert job.module == "learn.zitat"
    assert job.step("eintragen").state == SKIPPED
    assert read_state(data).modules == ("learn",)  # kein Eintrag noetig


def test_erweiterung_braucht_ihr_modul(welt, tmp_path):
    ctx = mit_versionen(welt, Befehle())
    pfad = paket(tmp_path / "e.zip", {"extension.json": json.dumps({**EXT_JSON, "module": "crm"})})
    job = installiere(ctx, pfad)
    assert job.status == FAILED and "nicht installiert" in job.error


def test_erweiterung_verlangt_ihr_modul_in_version(welt, tmp_path):
    ctx = mit_versionen(welt, Befehle())
    job = installiere(ctx, erweiterungspaket(tmp_path / "e.zip", requires_module=">=2.0"))
    assert job.status == FAILED and "verlangt learn >=2.0" in job.error


def test_erweiterung_mit_falschem_label(welt, tmp_path):
    ctx = mit_versionen(welt, Befehle())
    pfad = paket(tmp_path / "e.zip", {
        "extension.json": json.dumps(EXT_JSON), "backend/apps.py": 'class C:\n    label = "zitat"\n',
    })
    job = installiere(ctx, pfad)
    assert job.status == FAILED and "learn_zitat" in job.error


def test_erweiterung_zweimal_installieren_geht_nicht(welt, tmp_path):
    root, _ = welt
    (root / "modules" / "learn" / "extensions" / "zitat").mkdir(parents=True)
    (root / "modules" / "learn" / "extensions" / "zitat" / "extension.json").write_text(json.dumps(EXT_JSON))
    ctx = mit_versionen(welt, Befehle())
    job = installiere(ctx, erweiterungspaket(tmp_path / "e.zip"))
    assert job.status == FAILED and "aktualisieren statt installieren" in job.error


def aktualisiere(ctx, path, module=""):
    job = runner.new_job("update", module)
    jobs.acquire(ctx.data_dir, job.id)
    return runner.update(ctx, job, path)


def test_modul_aktualisieren_bringt_seine_erweiterungen_mit(welt, tmp_path):
    """
    Erweiterungen kommen mit dem Modul (Grundsatz vom 21.10.2026): was das Paket mitbringt,
    ersetzt die alte Fassung; was nur hier liegt (von Hand hochgeladen), bleibt.
    """
    root, data = welt
    alt = root / "modules" / "learn"
    (alt / "module.json").write_text(json.dumps({"name": "learn", "version": "1.0.0", "requires_core": ">=1.0"}))
    (alt / "alt.txt").write_text("alt")
    for name in ("zitat", "eigen"):
        (alt / "extensions" / name).mkdir(parents=True)
        (alt / "extensions" / name / "extension.json").write_text(json.dumps(EXT_JSON | {"name": name}))
    (alt / "extensions" / "zitat" / "alt.txt").write_text("alt")
    neu = paket(tmp_path / "learn.zip", {
        "module.json": json.dumps({"name": "learn", "version": "1.1.0", "requires_core": ">=1.0"}),
        "neu.txt": "neu",
        "extensions/__init__.py": "",
        "extensions/zitat/extension.json": json.dumps(EXT_JSON | {"version": "0.2.0"}),
    })
    befehle = Befehle()
    job = aktualisiere(mit_versionen(welt, befehle), neu, "learn")
    assert job.status == RESTARTING, job.error
    assert (alt / "neu.txt").is_file() and not (alt / "alt.txt").exists()
    zitat = json.loads((alt / "extensions" / "zitat" / "extension.json").read_text())
    assert zitat["version"] == "0.2.0" and not (alt / "extensions" / "zitat" / "alt.txt").exists()
    assert (alt / "extensions" / "eigen" / "extension.json").is_file()
    assert job.options == {"version": "1.1.0", "previous": "1.0.0"}
    assert befehle.ran("migrate")
    assert any(p.name.startswith("learn-vor-1.1.0") for p in (data / "trash").iterdir())


def test_aktualisieren_scheitert_und_die_alte_fassung_kommt_zurueck(welt, tmp_path):
    root, _ = welt
    alt = root / "modules" / "learn"
    (alt / "module.json").write_text(json.dumps({"name": "learn", "version": "1.0.0", "requires_core": ">=1.0"}))
    (alt / "alt.txt").write_text("alt")
    neu = paket(tmp_path / "learn.zip", {
        "module.json": json.dumps({"name": "learn", "version": "1.1.0", "requires_core": ">=1.0"}),
    })
    job = aktualisiere(mit_versionen(welt, Befehle(fail="check")), neu, "learn")
    assert job.status == FAILED
    assert (alt / "alt.txt").read_text() == "alt"


def test_dieselbe_version_ist_kein_update(welt, tmp_path):
    neu = paket(tmp_path / "learn.zip", {
        "module.json": json.dumps({"name": "learn", "version": "1.0.0", "requires_core": ">=1.0"}),
    })
    job = aktualisiere(mit_versionen(welt, Befehle()), neu, "learn")
    assert job.status == FAILED and "schon installiert" in job.error


def test_aktualisieren_nur_was_installiert_ist(welt, tmp_path):
    job = aktualisiere(mit_versionen(welt, Befehle()), paket(tmp_path / "t.zip"))
    assert job.status == FAILED and "nichts zu aktualisieren" in job.error


def test_paket_passt_nicht_zum_auftrag(welt, tmp_path):
    job = aktualisiere(mit_versionen(welt, Befehle()), paket(tmp_path / "t.zip"), "learn")
    assert job.status == FAILED and "aktualisiert werden sollte 'learn'" in job.error


def test_erweiterung_aktualisieren(welt, tmp_path):
    root, _ = welt
    ordner = root / "modules" / "learn" / "extensions" / "zitat"
    ordner.mkdir(parents=True)
    (ordner / "extension.json").write_text(json.dumps(EXT_JSON))
    ctx = kontext(welt, Befehle(), versions={"learn": "1.0.0", "learn.zitat": "0.1.0"})
    job = aktualisiere(ctx, erweiterungspaket(tmp_path / "e.zip", version="0.2.0"), "learn.zitat")
    assert job.status == RESTARTING, job.error
    assert json.loads((ordner / "extension.json").read_text())["version"] == "0.2.0"


def test_erweiterung_deinstallieren(welt, tmp_path):
    root, data = welt
    ordner = root / "modules" / "learn" / "extensions" / "zitat"
    ordner.mkdir(parents=True)
    (ordner / "extension.json").write_text(json.dumps(EXT_JSON))
    befehle = Befehle()
    ctx = mit_versionen(welt, befehle)
    job = runner.new_job("uninstall", "learn.zitat", {"drop_tables": False})
    jobs.acquire(ctx.data_dir, job.id)
    runner.uninstall(ctx, job)
    assert job.status == RESTARTING, job.error
    assert not ordner.exists()
    assert "learn.zitat" not in read_state(data).disabled
    assert not befehle.ran("zero")


def test_angekommen_nach_dem_update(welt):
    job = runner.new_job("update", "learn", {"version": "1.1.0"})
    job.status = RESTARTING
    assert runner.settle(job, {"learn": "1.0.0"}).status == RESTARTING
    assert runner.settle(job, {"learn": "1.1.0"}).status == DONE


def test_mitgelieferte_erweiterung_muss_passen(welt, tmp_path):
    """Ein Modulpaket bringt seine Erweiterungen mit - braucht eine ein npm-Paket, das der Core
    nicht hat, wird nichts installiert (sonst bräche später der Bau)."""
    eintraege = {
        "module.json": json.dumps(MODULE_JSON),
        "__init__.py": "",
        "backend/__init__.py": "",
        "backend/apps.py": 'class C:\n    label = "tickets"\n',
        "frontend/module.ts": "export function register() {}\n",
        "extensions/__init__.py": "",
        "extensions/chat/extension.json": json.dumps({
            "name": "chat", "module": "tickets", "version": "0.1.0", "requires_core": ">=1.0",
            "npm_dependencies": ["gibt-es-nicht"],
        }),
    }
    ctx = kontext(welt, Befehle())
    job = installiere(ctx, paket(tmp_path / "t.zip", eintraege))
    assert job.status == FAILED and "gibt-es-nicht" in job.error
    assert not (ctx.root / "modules" / "tickets").exists()

    eintraege["extensions/chat/extension.json"] = json.dumps({
        "name": "chat", "module": "tickets", "version": "0.1.0", "requires_core": ">=1.0"})
    job = installiere(kontext(welt, Befehle()), paket(tmp_path / "t2.zip", eintraege))
    assert job.status == RESTARTING, job.error


# --- Ein Repository (Core 1.3.9): eingebaute Module kommen nur mit dem Release ---------------


def test_ein_paket_mit_dem_namen_eines_eingebauten_moduls_wird_abgelehnt(welt, tmp_path):
    """Installieren, aktualisieren: der Baum gewinnt - aus keiner Quelle ein Paket dieses Namens."""
    ctx = kontext(welt, Befehle(), builtin=frozenset({"tickets", "learn"}))
    job = installiere(ctx, paket(tmp_path / "t.zip"))
    assert job.status == FAILED and "gehört zur WebSuite" in job.error
    assert not (ctx.root / "modules" / "tickets").exists()
    neu = {**MODULE_JSON, "name": "learn", "version": "9.0.0"}
    upd = runner.new_job("update", "learn")
    jobs.acquire(ctx.data_dir, upd.id)
    upd = runner.update(ctx, upd, paket(tmp_path / "l.zip", {"module.json": json.dumps(neu)}))
    assert upd.status == FAILED and "gehört zur WebSuite" in upd.error


def test_erweiterung_eines_eingebauten_moduls_wird_abgelehnt(welt, tmp_path):
    ctx = kontext(welt, Befehle(), builtin=frozenset({"learn"}), versions={"learn": "1.0.0"})
    ext = {"module": "learn", "name": "extra", "version": "0.1.0", "requires_core": ">=1.0"}
    job = installiere(ctx, paket(tmp_path / "e.zip", {"extension.json": json.dumps(ext)}))
    assert job.status == FAILED and "eigenes Modul mit depends_on" in job.error
    assert not (ctx.root / "modules" / "learn" / "extensions" / "extra").exists()


def test_herkunft_wird_gemerkt(welt, tmp_path):
    from core.backend.installer import kept

    ctx = kontext(welt, Befehle())
    job = runner.new_job("install", options={"origin": {"kind": "git", "source": "s-1"}})
    jobs.acquire(ctx.data_dir, job.id)
    job = runner.install(ctx, job, paket(tmp_path / "t.zip"))
    assert job.status == RESTARTING, job.error
    assert kept.entries(ctx.data_dir)["tickets"]["origin"] == {"kind": "git", "source": "s-1"}


def test_eingebautes_modul_deinstallieren_laesst_den_code_im_baum_und_wieder_einrichten(welt):
    ctx = kontext(welt, Befehle(), builtin=frozenset({"learn"}))
    (ctx.root / "modules" / "learn" / "module.json").write_text(
        json.dumps({"name": "learn", "version": "1.0.0", "requires_core": ">=1.0"}))
    job = runner.new_job("uninstall", "learn")
    jobs.acquire(ctx.data_dir, job.id)
    job = runner.uninstall(ctx, job)
    assert job.status == RESTARTING, job.error
    assert (ctx.root / "modules" / "learn" / "module.json").exists()
    assert "learn" in read_state(ctx.data_dir).removed

    ctx = kontext(welt, Befehle(), builtin=frozenset({"learn"}), installed={})
    job = runner.new_job("install", "learn", {"builtin": True})
    jobs.acquire(ctx.data_dir, job.id)
    job = runner.install_builtin(ctx, job)
    assert job.status == RESTARTING, job.error
    state = read_state(ctx.data_dir)
    assert "learn" in state.modules and "learn" not in state.removed
    assert job.step("entpacken").state == SKIPPED


def test_nur_eingebautes_laesst_sich_ohne_paket_einrichten(welt):
    ctx = kontext(welt, Befehle(), builtin=frozenset(), installed={})
    job = runner.new_job("install", "learn", {"builtin": True})
    jobs.acquire(ctx.data_dir, job.id)
    job = runner.install_builtin(ctx, job)
    assert job.status == FAILED and "gehört nicht zur WebSuite" in job.error
