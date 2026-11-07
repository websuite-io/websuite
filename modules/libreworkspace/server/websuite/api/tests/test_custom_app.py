import json
import os
import shutil
import stat
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings

from websuite.api import app_roots, custom_app, views_apps
from websuite.api import tasks as task_utils

LOCAL_AUTH = dict(
    AUTH_LDAP_ENABLED=False,
    AUTHENTICATION_BACKENDS=["django.contrib.auth.backends.ModelBackend"],
)
PASSWORD = "pw-for-tests"

MODULES = "unix.unix_scripts.unix.get_software_modules"
UNINSTALL = "unix.unix_scripts.unix.uninstall_addon"
TRIGGER = "unix.unix_scripts.unix.trigger_cron_service"

COMPOSE = "services:\n  web:\n    image: nginx\n    restart: unless-stopped\n"


def spec(**overrides):
    base = {
        "id": "meins",
        "name": "Meine App",
        "description": "Etwas Eigenes",
        "author": "Administrator",
        "source": "compose",
        "compose": COMPOSE,
        "git_url": "",
        "git_ref": "",
        "git_path": "docker-compose.yml",
        "git_token": "",
        "expose": False,
        "subdomain": "",
        "port": None,
        "ram_mb": 0,
        "disk_mb": 0,
        "disable_iframe": False,
    }
    base.update(overrides)
    return base


class CustomAppBase(TestCase):
    def setUp(self):
        cache.clear()

        self.base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.base, True)

        self.modules = os.path.join(self.base, "modules")
        self.tokens = os.path.join(self.base, "tokens")
        self.caddyfile = os.path.join(self.base, "Caddyfile")
        os.makedirs(self.modules)
        with open(self.caddyfile, "w", encoding="utf-8") as handle:
            handle.write("cloud.example.de {\n    reverse_proxy localhost:8080\n}\n")

        for patcher in (
            patch.object(app_roots, "MODULES_DIR", self.modules),
            patch.object(custom_app, "CADDYFILE", self.caddyfile),
            patch.object(custom_app, "TOKEN_DIR", self.tokens),
            # Copies icons into /var/www and touches the task queue; not this
            # test's business.
            patch.object(custom_app, "_refresh", lambda app_id: None),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def read(self, app_id, name):
        with open(os.path.join(self.modules, app_id, name), encoding="utf-8") as handle:
            return handle.read()


class ValidationTests(CustomAppBase):
    """Every value here ends up in a directory name or inside a shell script."""

    def test_a_sound_specification_passes(self):
        with patch(MODULES, return_value=[]):
            self.assertEqual(custom_app.validate(spec()), {})

    def test_the_id_must_be_a_safe_word(self):
        for bad in ("", "Gross", "1zahl", "mit leerzeichen", "../etc", "a" * 40, "unter_strich"):
            with patch(MODULES, return_value=[]):
                self.assertIn("id", custom_app.validate(spec(id=bad)), bad)

    def test_an_existing_directory_blocks_the_id(self):
        os.makedirs(os.path.join(self.modules, "meins"))
        with patch(MODULES, return_value=[]):
            self.assertIn("id", custom_app.validate(spec()))

    def test_a_known_system_module_blocks_the_id(self):
        # get_software_modules() lists ids whose directory may not exist yet;
        # taking one would shadow a real module later.
        with patch(MODULES, return_value=[{"id": "nextcloud"}]):
            self.assertIn("id", custom_app.validate(spec(id="nextcloud")))

    def test_the_compose_file_must_declare_services(self):
        with patch(MODULES, return_value=[]):
            self.assertIn("compose", custom_app.validate(spec(compose="nur: text\n")))
            self.assertIn("compose", custom_app.validate(spec(compose="  {kaputt\n")))
            self.assertIn("compose", custom_app.validate(spec(compose="")))

    def test_only_https_repositories_are_accepted(self):
        for bad in (
            "git@github.com:user/repo.git",
            "file:///etc/passwd",
            "http://example.com/repo.git",
            "https://example.com/repo.git; rm -rf /",
            "https://example.com/$(whoami)",
        ):
            with patch(MODULES, return_value=[]):
                errors = custom_app.validate(spec(source="git", compose="", git_url=bad))
                self.assertIn("git_url", errors, bad)

    def test_a_plain_repository_url_is_accepted(self):
        with patch(MODULES, return_value=[]):
            errors = custom_app.validate(
                spec(source="git", compose="", git_url="https://github.com/nutzer/projekt.git")
            )
        self.assertEqual(errors, {})

    def test_the_compose_path_may_not_escape_the_clone(self):
        with patch(MODULES, return_value=[]):
            errors = custom_app.validate(
                spec(
                    source="git",
                    compose="",
                    git_url="https://github.com/nutzer/projekt.git",
                    git_path="../../etc/passwd",
                )
            )
        self.assertIn("git_path", errors)

    def test_a_taken_subdomain_is_refused(self):
        with patch(MODULES, return_value=[]):
            errors = custom_app.validate(spec(expose=True, subdomain="cloud", port=9000))
        self.assertIn("subdomain", errors)

    def test_a_taken_port_is_refused(self):
        with patch(MODULES, return_value=[]):
            errors = custom_app.validate(spec(expose=True, subdomain="meins", port=8080))
        self.assertIn("port", errors)

    def test_an_address_needs_label_and_port(self):
        with patch(MODULES, return_value=[]):
            errors = custom_app.validate(spec(expose=True))
        self.assertIn("subdomain", errors)
        self.assertIn("port", errors)


class GeneratedFilesTests(CustomAppBase):
    """What ends up on disk has to satisfy conventions the portal checks blindly."""

    def build(self, **overrides):
        message = custom_app.build(spec(**overrides), "Administrator")
        self.assertIsNone(message, message)
        return os.path.join(self.modules, spec(**overrides)["id"])

    def test_the_expected_files_appear(self):
        self.build()
        present = set(os.listdir(os.path.join(self.modules, "meins")))
        self.assertEqual(
            present,
            {
                "meins.conf",
                "setup_meins.sh",
                "remove_meins.sh",
                "rebuild_meins.sh",
                "update_meins.sh",
                "meins.svg",
                "docker-compose.yml",
            },
        )

    def test_the_conf_is_named_after_the_directory(self):
        # get_all_addon_modules() and get_config_of_addon() open <id>/<id>.conf
        # blindly; any other name makes the app invisible or throws.
        self.build()
        self.assertTrue(os.path.isfile(os.path.join(self.modules, "meins", "meins.conf")))

    def test_the_conf_does_not_claim_to_be_a_system_module(self):
        # system_module would make it undeletable, iconless and tileless.
        self.build()
        conf = self.read("meins", "meins.conf")
        self.assertNotIn("system_module", conf)
        self.assertIn('custom_app="true"', conf)
        self.assertIn('id="meins"', conf)
        self.assertIn('name="Meine App"', conf)

    def test_without_an_address_the_url_stays_empty(self):
        self.build()
        self.assertIn('url=""', self.read("meins", "meins.conf"))

    def test_the_setup_script_creates_the_marker_directory(self):
        # /root/<id> existing is what "installed" means to the whole portal.
        self.build()
        self.assertIn("mkdir -p /root/meins", self.read("meins", "setup_meins.sh"))

    def test_compose_finds_the_domain_in_its_env_file(self):
        # Vorlagen der Module nennen ${DOMAIN} (AP_FRONTEND_URL …). Das naechtliche Update laeuft
        # ohne $DOMAIN - darum steht sie in der .env, die docker compose selbst liest.
        self.build()
        setup = self.read("meins", "setup_meins.sh")
        self.assertIn("""printf 'DOMAIN=%s\\nIP=%s\\n' "$DOMAIN" "$IP" >> /root/meins/.env""", setup)
        self.assertLess(setup.index("/root/meins/.env"), setup.index(" up -d"))

    def test_a_failed_setup_leaves_nothing_behind(self):
        # /root/<id> existing is what "installed" means. An aborted setup that
        # left it there would give an app that cannot be installed again and
        # cannot be deleted either.
        self.build()
        setup = self.read("meins", "setup_meins.sh")

        self.assertIn("trap aufraeumen ERR", setup)
        self.assertIn("rm -rf /root/meins", setup)
        self.assertIn("down --volumes", setup)
        # Cleared once everything worked, so a later failure does not wipe a
        # running app.
        self.assertIn("trap - ERR", setup)
        self.assertLess(setup.index("trap aufraeumen ERR"), setup.index("mkdir -p /root/meins"))

    def test_the_scripts_are_executable(self):
        self.build()
        for name in ("setup_meins.sh", "remove_meins.sh", "rebuild_meins.sh", "update_meins.sh"):
            path = os.path.join(self.modules, "meins", name)
            self.assertTrue(os.access(path, os.X_OK), name)
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o755, name)

    def test_the_other_files_are_readable(self):
        # write_atomic goes through mkstemp, which leaves 0600 behind -- a .conf
        # nothing but root can read would be a surprise nobody looks for.
        self.build()
        for name in ("meins.conf", "docker-compose.yml", "meins.svg"):
            path = os.path.join(self.modules, "meins", name)
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o644, name)

    def test_the_compose_file_arrives_byte_for_byte(self):
        # The old generator ran it through Jinja2 and envsubst, which ate {{ }}
        # and every $VAR in it.
        tricky = "services:\n  web:\n    image: nginx\n    environment:\n      - A=${HOME}\n      - B={{ nicht }}\n"
        custom_app.build(spec(compose=tricky), "Administrator")
        self.assertEqual(self.read("meins", "docker-compose.yml"), tricky)

    def test_an_icon_is_always_written(self):
        # cards.py builds the tile path from the icon extension; without a file
        # the desktop shows a broken image.
        self.build()
        self.assertIn("<svg", self.read("meins", "meins.svg"))

    def test_an_address_produces_a_caddy_block(self):
        custom_app.build(spec(expose=True, subdomain="meins", port=9000), "Administrator")

        caddy = self.read("meins", "Caddyfile")
        self.assertIn("meins.SED_DOMAIN {", caddy)
        self.assertIn("reverse_proxy localhost:9000", caddy)

        setup = self.read("meins", "setup_meins.sh")
        self.assertIn("libre-workspace-register-domain meins.$DOMAIN", setup)
        self.assertIn("cat Caddyfile >> /etc/caddy/Caddyfile", setup)
        # A restart rebinds the ports and loses against the still-running
        # process; a hiccup there must not tear the installation down either.
        self.assertIn("systemctl reload caddy", setup)
        # A failed setup takes the address with it.
        self.assertIn("libre-workspace-remove-webserver-entry meins.$DOMAIN", setup)
        self.assertIn('url="meins"', self.read("meins", "meins.conf"))

    def test_without_an_address_nothing_touches_caddy(self):
        self.build()
        self.assertFalse(os.path.exists(os.path.join(self.modules, "meins", "Caddyfile")))
        self.assertNotIn("caddy", self.read("meins", "setup_meins.sh").lower())

    def test_the_remove_script_cleans_up_everything(self):
        custom_app.build(spec(expose=True, subdomain="meins", port=9000), "Administrator")
        remove = self.read("meins", "remove_meins.sh")

        self.assertIn("down --volumes", remove)
        self.assertIn("rm -rf /root/meins", remove)
        self.assertIn("libre-workspace-remove-webserver-entry meins.$DOMAIN", remove)

    def test_the_update_script_gives_up_when_nothing_is_installed(self):
        # The nightly sweep runs it for every directory, installed or not.
        self.build()
        self.assertIn("[ -d /root/meins ] || exit 0", self.read("meins", "update_meins.sh"))

    def test_the_rebuild_script_keeps_the_data(self):
        """v0.6: rebuilding recreates the containers, it never removes the app."""
        self.build()
        rebuild = self.read("meins", "rebuild_meins.sh")
        self.assertNotIn("--volumes", rebuild)
        self.assertNotIn("rm -rf", rebuild)
        self.assertNotIn("remove_meins.sh", rebuild)
        self.assertIn("up -d --force-recreate", rebuild)
        self.assertIn("pull", rebuild)

    def test_an_untouched_old_rebuild_script_is_upgraded(self):
        self.build()
        path = os.path.join(self.modules, "meins", "rebuild_meins.sh")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(custom_app._legacy_rebuild("meins"))

        self.assertTrue(custom_app.upgrade_rebuild("meins"))
        self.assertNotIn("remove_meins.sh", self.read("meins", "rebuild_meins.sh"))

    def test_an_edited_rebuild_script_is_left_alone(self):
        self.build()
        path = os.path.join(self.modules, "meins", "rebuild_meins.sh")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("#!/bin/bash\necho mein eigenes Skript\n")

        self.assertFalse(custom_app.upgrade_rebuild("meins"))
        self.assertIn("mein eigenes Skript", self.read("meins", "rebuild_meins.sh"))


class GitAppTests(CustomAppBase):
    def build(self, **overrides):
        message = custom_app.build(
            spec(
                source="git",
                compose="",
                git_url="https://github.com/nutzer/projekt.git",
                **overrides,
            ),
            "Administrator",
        )
        self.assertIsNone(message, message)

    def test_the_repository_is_cloned_and_started(self):
        self.build()
        setup = self.read("meins", "setup_meins.sh")

        self.assertIn("git_lw clone --depth 1 https://github.com/nutzer/projekt.git /root/meins", setup)
        self.assertIn("/root/meins/docker-compose.yml up -d --build", setup)
        # No compose file of our own in the module: it comes with the clone.
        self.assertFalse(os.path.exists(os.path.join(self.modules, "meins", "docker-compose.yml")))

    def test_rebuilding_a_git_app_pulls_and_recreates(self):
        self.build()
        rebuild = self.read("meins", "rebuild_meins.sh")
        self.assertIn("pull --ff-only", rebuild)
        self.assertIn("up -d --build --force-recreate", rebuild)
        self.assertNotIn("rm -rf", rebuild)

    def test_a_branch_is_passed_on(self):
        self.build(git_ref="stabil")
        self.assertIn("--branch stabil", self.read("meins", "setup_meins.sh"))

    def test_a_deeper_compose_path_is_declared_in_the_manifest(self):
        # Otherwise the container section would look for it at the default place.
        self.build(git_path="deploy/compose.yml")

        manifest = json.loads(self.read("meins", os.path.join("portal", "manifest.json")))
        self.assertEqual(manifest["compose"], {"root": "instance", "path": "deploy/compose.yml"})
        self.assertIn("/root/meins/deploy/compose.yml", self.read("meins", "setup_meins.sh"))

    def test_the_token_lives_outside_both_file_roots(self):
        self.build(git_token="ghp_geheim123")

        path = custom_app.token_path("meins")
        self.assertTrue(path.startswith(self.tokens))
        with open(path, encoding="utf-8") as handle:
            self.assertEqual(handle.read().strip(), "ghp_geheim123")

        # Outside both file roots, so the browser cannot list it and the
        # containment check cannot be talked into reaching it.
        module = os.path.join(self.modules, "meins")
        self.assertFalse(path.startswith(module + os.sep))
        self.assertFalse(path.startswith("/root/"))
        self.assertNotIn("meins.token", [entry["path"] for entry in app_roots.walk(module)])

    def test_the_token_file_is_readable_only_by_root(self):
        self.build(git_token="ghp_geheim123")
        mode = os.stat(custom_app.token_path("meins")).st_mode
        self.assertEqual(stat.S_IMODE(mode), 0o600)

    def test_the_token_never_appears_in_a_generated_script(self):
        # It goes through a credential helper, so it does not land in
        # .git/config either.
        self.build(git_token="ghp_geheim123")
        for name in ("setup_meins.sh", "update_meins.sh", "meins.conf"):
            self.assertNotIn("ghp_geheim123", self.read("meins", name), name)
        self.assertIn("credential.helper", self.read("meins", "setup_meins.sh"))

    def test_the_update_script_pulls(self):
        self.build()
        self.assertIn("pull --ff-only", self.read("meins", "update_meins.sh"))


@override_settings(**LOCAL_AUTH)
class CustomAppEndpointTests(CustomAppBase):
    """POST /api/v2/apps/ and DELETE /api/v2/apps/<id>/"""

    def setUp(self):
        super().setUp()
        self.tasks_dir = os.path.join(self.base, "tasks")
        for folder in task_utils.ALL_DIRS:
            os.makedirs(os.path.join(self.tasks_dir, folder))
        patcher = patch.object(task_utils, "TASKS_DIR", self.tasks_dir)
        patcher.start()
        self.addCleanup(patcher.stop)
        cache.delete(views_apps.CATALOG_CACHE_KEY)

    def _login(self, admin=True):
        User = get_user_model()
        if admin:
            User.objects.create_superuser(username="Administrator", password=PASSWORD)
            self.client.login(username="Administrator", password=PASSWORD)
        else:
            User.objects.create_user(username="max", password=PASSWORD)
            self.client.login(username="max", password=PASSWORD)

    def _modules(self, *args, **kwargs):
        """A module list built from the temporary directory."""
        out = []
        for name in sorted(os.listdir(self.modules)):
            out.append(
                {
                    "id": name,
                    "name": name,
                    "installed": name in getattr(self, "installed", ()),
                    "rebuild_function_available": True,
                    "automaticUpdates": True,
                }
            )
        return out

    def _post(self, **overrides):
        with patch(MODULES, side_effect=self._modules), patch(
            "addon_center.utils.get_all_available_addons", return_value=[]
        ):
            return self.client.post(
                "/api/v2/apps/",
                data=json.dumps(spec(**overrides)),
                content_type="application/json",
            )

    def _delete(self, app_id="meins"):
        with patch(MODULES, side_effect=self._modules), patch(
            "addon_center.utils.get_all_available_addons", return_value=[]
        ), patch(UNINSTALL, return_value=None) as uninstall, patch(TRIGGER):
            response = self.client.delete(f"/api/v2/apps/{app_id}/")
        return response, uninstall

    # -- permissions -------------------------------------------------------

    def test_anonymous_cannot_create(self):
        self.assertEqual(self._post().status_code, 403)
        self.assertEqual(os.listdir(self.modules), [])

    def test_a_plain_user_cannot_create(self):
        self._login(admin=False)
        self.assertEqual(self._post().status_code, 403)
        self.assertEqual(os.listdir(self.modules), [])

    # -- creating ----------------------------------------------------------

    def test_creating_answers_with_the_new_app(self):
        self._login()
        response = self._post()

        self.assertEqual(response.status_code, 201)
        payload = response.json()
        self.assertEqual(payload["id"], "meins")
        self.assertTrue(payload["custom_app"])
        self.assertTrue(payload["has_files"])
        self.assertFalse(payload["installed"])
        # Nothing is installed yet -- the window offers that next.
        self.assertEqual(payload["actions"], ["install"])

    def test_a_rejected_specification_writes_nothing(self):
        self._login()
        response = self._post(id="Gross")

        self.assertEqual(response.status_code, 400)
        self.assertIn("id", response.json()["error"]["fields"])
        self.assertEqual(os.listdir(self.modules), [])

    def test_the_same_id_is_refused_the_second_time(self):
        self._login()
        self.assertEqual(self._post().status_code, 201)
        second = self._post()

        self.assertEqual(second.status_code, 400)
        self.assertIn("id", second.json()["error"]["fields"])

    # -- deleting ----------------------------------------------------------

    def test_deleting_removes_a_generated_app(self):
        self._login()
        self._post()

        response, uninstall = self._delete()

        self.assertEqual(response.status_code, 202)
        uninstall.assert_called_once_with("meins")

    def test_a_shipped_module_may_not_be_deleted(self):
        self._login()
        os.makedirs(os.path.join(self.modules, "nextcloud"))
        with open(os.path.join(self.modules, "nextcloud", "nextcloud.conf"), "w") as handle:
            handle.write('id="nextcloud"\nname="Nextcloud"\n')

        response, uninstall = self._delete("nextcloud")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"]["code"], "not_allowed")
        uninstall.assert_not_called()

    def test_an_installed_app_has_to_be_uninstalled_first(self):
        self._login()
        self._post()
        self.installed = ("meins",)

        response, uninstall = self._delete()

        # Deleting the scripts first would strand containers and Caddy block.
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "still_installed")
        uninstall.assert_not_called()

    def test_the_token_goes_with_the_app(self):
        self._login()
        self._post(
            source="git",
            compose="",
            git_url="https://github.com/nutzer/projekt.git",
            git_token="ghp_geheim123",
        )
        self.assertTrue(os.path.isfile(custom_app.token_path("meins")))

        self._delete()

        self.assertFalse(os.path.exists(custom_app.token_path("meins")))
