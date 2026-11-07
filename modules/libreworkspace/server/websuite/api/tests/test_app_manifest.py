from django.test import TestCase

from websuite.api import app_manifest
from websuite.api.app_manifest import ManifestError

MINIMAL = {"manifest_version": 1}


def with_action(**overrides):
    action = {"id": "apply", "title": "Anwenden", "script": "actions/apply.sh"}
    action.update(overrides)
    return {"manifest_version": 1, "actions": [action]}


class ManifestValidationTests(TestCase):
    """The manifest is written by whoever packaged the module and names scripts
    that run as root, so nothing in it is taken on trust."""

    def test_an_empty_manifest_is_valid(self):
        manifest = app_manifest.validate(MINIMAL)
        self.assertEqual(manifest["pages"], [])
        self.assertEqual(manifest["actions"], [])

    def test_an_unknown_version_is_refused(self):
        with self.assertRaises(ManifestError):
            app_manifest.validate({"manifest_version": 99})

    def test_a_page_must_live_under_pages(self):
        for bad in ("actions/apply.sh", "../geheim.html", "/etc/passwd", "manifest.json"):
            with self.assertRaises(ManifestError, msg=bad):
                app_manifest.validate(
                    {"manifest_version": 1, "pages": [{"id": "demo", "file": bad}]}
                )

    def test_a_script_must_live_under_actions(self):
        with self.assertRaises(ManifestError):
            app_manifest.validate(with_action(script="pages/demo.html"))

    def test_traversal_in_a_script_path_is_refused(self):
        with self.assertRaises(ManifestError):
            app_manifest.validate(with_action(script="actions/../../../bin/sh"))

    def test_a_signal_must_look_like_one(self):
        with self.assertRaises(ManifestError):
            app_manifest.validate(with_action(signal="rm -rf /"))
        manifest = app_manifest.validate(with_action(signal="on_module_mcp_installed.sh"))
        self.assertEqual(manifest["actions"][0]["signal"], "on_module_mcp_installed.sh")

    def test_the_user_role_is_declined_with_a_reason(self):
        # The format already carries it, the portal does not honour it yet:
        # /api/v2/tasks/ is administrators-only, so a non-admin could start an
        # action and never see its outcome.
        with self.assertRaises(ManifestError) as caught:
            app_manifest.validate(with_action(required_role="user"))
        self.assertIn("required_role", str(caught.exception))

    def test_an_unknown_role_is_refused(self):
        with self.assertRaises(ManifestError):
            app_manifest.validate(with_action(required_role="root"))

    def test_a_parameter_name_must_become_a_safe_variable(self):
        for bad in ("PATH", "mit-strich", "1zahl", ""):
            with self.assertRaises(ManifestError, msg=bad):
                app_manifest.validate(with_action(params=[{"name": bad}]))

    def test_duplicate_ids_are_refused(self):
        with self.assertRaises(ManifestError):
            app_manifest.validate(
                {
                    "manifest_version": 1,
                    "actions": [
                        {"id": "apply", "script": "actions/a.sh"},
                        {"id": "apply", "script": "actions/b.sh"},
                    ],
                }
            )

    def test_on_change_must_name_a_declared_action(self):
        with self.assertRaises(ManifestError):
            app_manifest.validate(
                {
                    "manifest_version": 1,
                    "config": {"path": ".env", "on_change": "gibtesnicht", "keys": []},
                }
            )

    def test_a_config_path_may_not_escape(self):
        with self.assertRaises(ManifestError):
            app_manifest.validate(
                {"manifest_version": 1, "config": {"path": "../../etc/passwd", "keys": []}}
            )

    def test_too_many_actions_are_refused(self):
        actions = [{"id": f"a{i}", "script": f"actions/a{i}.sh"} for i in range(60)]
        with self.assertRaises(ManifestError):
            app_manifest.validate({"manifest_version": 1, "actions": actions})


class ParameterValidationTests(TestCase):
    """Values from a settings page never reach a shell string; they are handed
    over as LW_ARG_* environment variables and are checked on the way."""

    def _action(self, params):
        return app_manifest.validate(with_action(params=params))["actions"][0]

    def test_a_value_lands_under_a_prefixed_name(self):
        action = self._action([{"name": "mode", "type": "enum", "values": ["soft", "hard"]}])
        env, errors = app_manifest.validate_params(action, {"mode": "soft"})

        self.assertEqual(errors, {})
        self.assertEqual(env, {"LW_ARG_MODE": "soft"})

    def test_a_value_outside_the_enum_is_refused(self):
        action = self._action([{"name": "mode", "type": "enum", "values": ["soft"]}])
        _env, errors = app_manifest.validate_params(action, {"mode": "hart"})
        self.assertIn("mode", errors)

    def test_numbers_are_bounded(self):
        action = self._action([{"name": "timeout", "type": "int", "min": 1, "max": 60}])

        self.assertEqual(app_manifest.validate_params(action, {"timeout": 30})[0]["LW_ARG_TIMEOUT"], "30")
        self.assertIn("timeout", app_manifest.validate_params(action, {"timeout": 600})[1])
        self.assertIn("timeout", app_manifest.validate_params(action, {"timeout": "viele"})[1])

    def test_booleans_become_one_or_zero(self):
        action = self._action([{"name": "debug", "type": "bool"}])
        self.assertEqual(app_manifest.validate_params(action, {"debug": True})[0], {"LW_ARG_DEBUG": "1"})
        self.assertEqual(app_manifest.validate_params(action, {"debug": "false"})[0], {"LW_ARG_DEBUG": "0"})

    def test_a_newline_is_refused(self):
        # It would end the "export LW_ARG_NOTE='...'" line add_task writes.
        action = self._action([{"name": "note", "type": "string", "required": False}])
        _env, errors = app_manifest.validate_params(action, {"note": "harmlos\nrm -rf /"})
        self.assertIn("note", errors)

    def test_a_quote_is_allowed_and_left_to_the_queue_to_escape(self):
        action = self._action([{"name": "note", "type": "string", "required": False}])
        env, errors = app_manifest.validate_params(action, {"note": "Max' Notiz"})
        self.assertEqual(errors, {})
        self.assertEqual(env["LW_ARG_NOTE"], "Max' Notiz")

    def test_a_pattern_is_enforced(self):
        action = self._action([{"name": "name", "type": "string", "pattern": r"^[a-z]+$"}])
        self.assertIn("name", app_manifest.validate_params(action, {"name": "Gross"})[1])

    def test_a_parameter_that_was_never_declared_is_refused(self):
        action = self._action([{"name": "mode", "type": "string", "required": False}])
        _env, errors = app_manifest.validate_params(action, {"admin_password": "x"})
        self.assertIn("admin_password", errors)

    def test_a_missing_required_parameter_is_reported(self):
        action = self._action([{"name": "mode", "type": "string"}])
        _env, errors = app_manifest.validate_params(action, {})
        self.assertIn("mode", errors)

    def test_a_default_fills_in(self):
        action = self._action([{"name": "mode", "type": "string", "default": "soft"}])
        env, errors = app_manifest.validate_params(action, {})
        self.assertEqual(errors, {})
        self.assertEqual(env, {"LW_ARG_MODE": "soft"})
