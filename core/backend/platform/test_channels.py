"""Update-Kanaele: die neueste Version je Kanal, auch als Skript fuer root (`modulstack-update`)."""

import subprocess
import sys
from pathlib import Path

from core.backend.platform import channels

TAGS = ["v1.2.0", "v1.3.0-beta.2", "v1.3.0-beta.10", "v1.3.0-alpha.7", "scripts-v0.8.1", "v1.3.0-beta.9"]


def test_beta_ist_numerisch_sortiert_und_release_schlaegt_seine_betas():
    assert channels.latest(TAGS, "beta") == "v1.3.0-beta.10"
    assert channels.latest(TAGS + ["v1.3.0"], "beta") == "v1.3.0"
    assert channels.latest(TAGS + ["v1.3.0", "v1.3.1-beta.1"], "beta") == "v1.3.1-beta.1"


def test_ein_kanal_enthaelt_die_stabileren():
    assert channels.latest(TAGS, "release") == "v1.2.0"
    assert channels.latest(TAGS, "alpha") == "v1.3.0-beta.10"
    assert channels.latest(["v1.3.0-alpha.7"], "beta") is None


def test_fremde_tags_zaehlen_nicht():
    assert channels.latest(["scripts-v0.8.1", "v1.3", "v1.3.0-rc.1", "latest"], "alpha") is None


def test_sicherheitsupdate_mit_vierter_stelle():
    # Wartungslinien (Core 1.3.13): v1.3.2.1 ist neuer als v1.3.2 und aelter als v1.3.3.
    assert channels.newer("v1.3.2.1", "v1.3.2")
    assert channels.newer("v1.3.2.2", "v1.3.2.1")
    assert channels.newer("v1.3.3", "v1.3.2.9")
    assert channels.newer("v1.3.2.1", "v1.3.2.1-beta.3")
    assert channels.parse("v1.3.2.0") == channels.parse("v1.3.2")
    assert channels.stage_of("v1.3.2.1") == "release"
    assert channels.latest(["v1.3.2", "v1.3.2.1", "v1.3.2.1-beta.1"], "business") == "v1.3.2.1"
    for tag in ["v1.3.2.1.1", "v1.3.2.", "v1.3.2.x"]:
        assert channels.parse(tag) is None, tag


def test_nach_unten_wartet():
    # Laeuft eine Beta und der Kanal ist Release, ist die neueste Release-Version aelter: kein Update.
    assert not channels.newer(channels.latest(TAGS, "release"), "v1.3.0-beta.10")
    assert channels.newer("v1.3.0", "v1.3.0-beta.10")
    assert not channels.newer("v1.3.0-beta.10", "v1.3.0-beta.10")
    assert channels.newer("v1.3.0-beta.10", None)
    assert not channels.newer(None, "v1.3.0")


def test_als_skript_mit_ls_remote():
    script = Path(channels.__file__)
    remote = "abc\trefs/tags/v1.3.0-beta.3\nabd\trefs/tags/v1.3.0-beta.3^{}\nabe\trefs/tags/v1.3.0-beta.12\n"
    run = lambda *args, stdin="": subprocess.run(  # noqa: E731
        [sys.executable, "-I", str(script), *args], input=stdin, capture_output=True, text=True)
    assert run("latest", "beta", stdin=remote).stdout.strip() == "v1.3.0-beta.12"
    assert run("latest", "release", stdin=remote).stdout == ""
    assert run("newer", "v1.3.0", "v1.3.0-beta.12").returncode == 0
    assert run("newer", "v1.2.0", "v1.3.0-beta.12").returncode == 1
    assert run("stage", "v1.3.0-beta.12").stdout.strip() == "beta"
    assert run("latest", "gamma").returncode == 2
