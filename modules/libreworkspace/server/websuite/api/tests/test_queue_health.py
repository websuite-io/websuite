"""Aufgaben nur annehmen, wenn der Server sie auch ausführt."""

import os
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from websuite.api import queue_health

from . import REAL_STATE

LOCAL_AUTH = dict(
    AUTH_LDAP_ENABLED=False,
    AUTHENTICATION_BACKENDS=["django.contrib.auth.backends.ModelBackend"],
)
PASSWORD = "pw-for-tests"


def conf(text: str) -> str:
    handle, path = tempfile.mkstemp()
    with os.fdopen(handle, "w") as out:
        out.write(text)
    return path


class ConfiguredFlagTests(TestCase):
    def test_reads_the_flag_like_the_service(self):
        self.assertTrue(queue_health.is_configured(conf('export LINUX_ARBEITSPLATZ_CONFIGURED="True"\n')))
        self.assertTrue(queue_health.is_configured(conf("LIBRE_WORKSPACE_CONFIGURED=True\n")))
        self.assertFalse(queue_health.is_configured(conf("export LINUX_ARBEITSPLATZ_CONFIGURED=False\n")))
        self.assertFalse(queue_health.is_configured(conf("# LINUX_ARBEITSPLATZ_CONFIGURED=True\n")))
        self.assertFalse(queue_health.is_configured("/gibt/es/nicht"))

    def test_state_names_what_is_missing(self):
        with patch.object(queue_health, "is_configured", lambda: False):
            self.assertIn("eingerichtet", REAL_STATE()["reason"])
        with patch.object(queue_health, "is_configured", lambda: True), patch.object(
            queue_health, "service_running", lambda: False
        ):
            self.assertIn("libre-workspace-service", REAL_STATE()["reason"])
        with patch.object(queue_health, "is_configured", lambda: True), patch.object(
            queue_health, "service_running", lambda: True
        ):
            self.assertEqual(REAL_STATE(), {"runs": True, "reason": None})

    def test_stalled_only_while_nothing_runs(self):
        path = conf("#!/bin/bash\n")
        old = os.path.getmtime(path) + queue_health.STALL_SECONDS + 5
        self.assertTrue(queue_health.is_stalled(path, anything_running=False, now=old))
        self.assertFalse(queue_health.is_stalled(path, anything_running=True, now=old))
        self.assertFalse(queue_health.is_stalled(path, anything_running=False, now=os.path.getmtime(path) + 10))


@override_settings(**LOCAL_AUTH)
class RefusalTests(TestCase):
    def test_action_is_refused_when_the_queue_does_not_run(self):
        get_user_model().objects.create_superuser(username="Administrator", password=PASSWORD)
        self.client.login(username="Administrator", password=PASSWORD)
        with patch.object(queue_health, "state", REAL_STATE), patch.object(
            queue_health, "is_configured", lambda: False
        ), patch("websuite.api.views_apps._find", return_value={"id": "nextcloud", "name": "Nextcloud", "actions": ["install"]}):
            response = self.client.post(
                "/api/v2/apps/nextcloud/action/", data='{"action": "install"}', content_type="application/json"
            )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "queue_unavailable")
