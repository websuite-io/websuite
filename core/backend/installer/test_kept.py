"""Pakete merken und nach einem Core-Update wieder einspielen (Einzel-Updates, Stufe 6)."""

import json
import zipfile

from core.backend.installer import kept


def paket(tmp_path, name, version, extra=None):
    path = tmp_path / f"{name}-{version}.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("module.json", json.dumps({"name": name, "version": version, "requires_core": ">=1.0,<2.0"}))
        for inner, content in (extra or {}).items():
            archive.writestr(inner, content)
    return path


def baum(tmp_path, name, version):
    root = tmp_path / "app"
    folder = root / "modules" / name
    folder.mkdir(parents=True)
    (folder / "module.json").write_text(json.dumps({"name": name, "version": version, "requires_core": ">=1.0"}))
    return root


def test_neueres_paket_kommt_nach_dem_kern_update_zurueck(tmp_path):
    daten = tmp_path / "daten"
    kept.remember(daten, paket(tmp_path, "demo", "0.2.0-beta.1", {"neu.txt": "da"}), "demo", "0.2.0-beta.1")
    root = baum(tmp_path, "demo", "0.1.0")  # so setzt der Checkout des Core es zurueck
    eigene = root / "modules" / "demo" / "extensions" / "hand"
    eigene.mkdir(parents=True)
    (eigene / "extension.json").write_text("{}")
    assert kept.restore(root, daten) == ["demo"]
    folder = root / "modules" / "demo"
    assert json.loads((folder / "module.json").read_text())["version"] == "0.2.0-beta.1"
    assert (folder / "neu.txt").read_text() == "da" and (folder / "extensions" / "hand" / "extension.json").exists()
    assert kept.restore(root, daten) == []  # schon da


def test_bringt_der_kern_neueres_bleibt_es_nur_gemerkt(tmp_path):
    """Scheitert das Core-Update und der alte Stand kommt zurueck, wird das Paket wieder gebraucht."""
    daten = tmp_path / "daten"
    kept.remember(daten, paket(tmp_path, "demo", "0.2.0"), "demo", "0.2.0")
    root = baum(tmp_path, "demo", "0.3.0")
    assert kept.restore(root, daten) == []
    assert json.loads((root / "modules" / "demo" / "module.json").read_text())["version"] == "0.3.0"
    assert kept._index(daten) == {"demo": {"version": "0.2.0"}}


def test_fehlendes_modul_kommt_zurueck_fremdes_nicht(tmp_path):
    daten = tmp_path / "daten"
    (tmp_path / "app" / "modules").mkdir(parents=True)
    kept.remember(daten, paket(tmp_path, "nurstore", "1.0.0"), "nurstore", "1.0.0")
    # Ein Paket, das unter falschem Namen abgelegt wurde, wird nicht eingespielt.
    kept.remember(daten, paket(tmp_path, "anders", "1.0.0"), "boese", "1.0.0")
    assert kept.restore(tmp_path / "app", daten) == ["nurstore"]
    assert not (tmp_path / "app" / "modules" / "boese").exists()


def test_vergessen_beim_deinstallieren(tmp_path):
    daten = tmp_path / "daten"
    kept.remember(daten, paket(tmp_path, "demo", "0.2.0"), "demo", "0.2.0")
    kept.forget(daten, "demo")
    assert kept._index(daten) == {}


def _zwei_dateisysteme(monkeypatch, daten):
    """Wie im Container: der Datenordner ist ein eigenes Volume - umbenennen dorthin gibt EXDEV."""
    import errno
    import os

    echt_rename, echt_replace = os.rename, os.replace

    def pruefen(echt):
        def move(src, dst, *args, **kwargs):
            if str(daten) in str(dst) and str(daten) not in str(src):
                raise OSError(errno.EXDEV, "Invalid cross-device link")
            return echt(src, dst, *args, **kwargs)
        return move

    monkeypatch.setattr(os, "rename", pruefen(echt_rename))
    monkeypatch.setattr(os, "replace", pruefen(echt_replace))


def test_papierkorb_auf_anderem_dateisystem(tmp_path, monkeypatch):
    daten = tmp_path / "daten"
    kept.remember(daten, paket(tmp_path, "demo", "0.2.0"), "demo", "0.2.0")
    root = baum(tmp_path, "demo", "0.1.0")
    _zwei_dateisysteme(monkeypatch, daten)
    assert kept.restore(root, daten) == ["demo"]
    assert json.loads((root / "modules" / "demo" / "module.json").read_text())["version"] == "0.2.0"
    alt = list((daten / "trash").iterdir())
    assert len(alt) == 1 and json.loads((alt[0] / "module.json").read_text())["version"] == "0.1.0"


def test_installer_papierkorb_auf_anderem_dateisystem(tmp_path, monkeypatch):
    from core.backend.installer import runner

    daten = tmp_path / "daten"
    root = baum(tmp_path, "demo", "0.1.0")
    ctx = runner.Context(data_dir=daten, root=root, core_version="1.3.1", installed={}, manage=[],
                         build=None, restart=lambda: None)
    _zwei_dateisysteme(monkeypatch, daten)
    trashed = runner._to_trash(ctx, root / "modules" / "demo", "deinstalliert")
    assert not (root / "modules" / "demo").exists() and (trashed / "module.json").exists()


def produkt(root, *module):
    folder = root / "products" / "probe"
    folder.mkdir(parents=True)
    (folder / "product.json").write_text(json.dumps({"name": "probe", "modules": list(module)}))


def test_der_baum_gewinnt_eingebaute_module_kommen_nur_mit_dem_release(tmp_path, monkeypatch):
    """
    Ein Repository (Core 1.3.9): ein gemerktes Paket eines Moduls, das das Produkt ausliefert, wird
    nicht mehr eingespielt - auch wenn es neuer ist -, sondern in den Papierkorb gelegt und vergessen.
    Ein Community-Modul daneben kommt wie bisher zurueck (so ueberlebt es im Volume des Containers).
    """
    monkeypatch.delenv("MODULSTACK_PRODUCT", raising=False)
    daten = tmp_path / "daten"
    kept.remember(daten, paket(tmp_path, "crm", "9.0.0"), "crm", "9.0.0")
    kept.remember(daten, paket(tmp_path, "kunde", "1.0.0"), "kunde", "1.0.0", {"kind": "git", "source": "s-1"})
    root = baum(tmp_path, "crm", "0.8.0")  # der Stand des Release (Image, Tag)
    produkt(root, "crm")
    assert kept.restore(root, daten) == ["kunde"]
    assert json.loads((root / "modules" / "crm" / "module.json").read_text())["version"] == "0.8.0"
    assert set(kept.entries(daten)) == {"kunde"} and kept.entries(daten)["kunde"]["origin"]["kind"] == "git"
    assert not (daten / "packages" / "crm.zip").exists()
    assert any(p.name.startswith("paket-crm-eingebaut-") for p in (daten / "trash").iterdir())
    assert kept.restore(root, daten) == []  # ein zweiter Start: nichts mehr zu tun


def test_erweiterung_eines_eingebauten_moduls_ersetzt_den_baum_nicht(tmp_path, monkeypatch):
    monkeypatch.delenv("MODULSTACK_PRODUCT", raising=False)
    daten = tmp_path / "daten"
    ext = tmp_path / "ext.zip"
    with zipfile.ZipFile(ext, "w") as archive:
        archive.writestr("extension.json", json.dumps({"module": "crm", "name": "x", "version": "2.0.0",
                                                       "requires_core": ">=1.0"}))
    kept.remember(daten, ext, "crm.x", "2.0.0")
    root = baum(tmp_path, "crm", "0.8.0")
    produkt(root, "crm")
    mitgeliefert = root / "modules" / "crm" / "extensions" / "x"
    mitgeliefert.mkdir(parents=True)
    (mitgeliefert / "extension.json").write_text(json.dumps({"module": "crm", "name": "x", "version": "1.0.0"}))
    assert kept.restore(root, daten) == []
    assert json.loads((mitgeliefert / "extension.json").read_text())["version"] == "1.0.0"
