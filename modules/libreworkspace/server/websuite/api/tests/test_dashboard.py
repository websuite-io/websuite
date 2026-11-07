import os
import shutil
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.test import TestCase, override_settings

from app_dashboard.models import DashboardEntry

LOCAL_AUTH = dict(
    AUTH_LDAP_ENABLED=False,
    AUTHENTICATION_BACKENDS=["django.contrib.auth.backends.ModelBackend"],
)

# The real one opens /etc/caddy/Caddyfile and DELETES system cards missing from
# it. Tests must never touch that.
NO_REFRESH = "websuite.api.views_dashboard._maybe_refresh_system_cards"


@override_settings(**LOCAL_AUTH)
class CardListTests(TestCase):
    def setUp(self):
        self.patcher = patch(NO_REFRESH)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

        DashboardEntry.objects.create(title="Nextcloud", link="https://cloud.int.de", order=2)
        DashboardEntry.objects.create(title="Versteckt", link="https://x.int.de", order=3, is_active=False)
        DashboardEntry.objects.create(title="Nur HR", link="https://hr.int.de", order=4, groups="HR")

    def test_anonymous_sees_public_active_cards_only(self):
        payload = self.client.get("/api/v2/dashboard/cards/").json()
        titles = [c["title"] for c in payload["cards"]]

        self.assertIn("Nextcloud", titles)
        self.assertNotIn("Versteckt", titles)   # is_active=False
        self.assertNotIn("Nur HR", titles)      # group-restricted
        self.assertFalse(payload["can_add"])

    def test_superuser_bypasses_the_group_restriction(self):
        get_user_model().objects.create_superuser(username="Administrator", password="pw-for-tests")
        self.client.login(username="Administrator", password="pw-for-tests")

        payload = self.client.get("/api/v2/dashboard/cards/").json()

        self.assertIn("Nur HR", [c["title"] for c in payload["cards"]])
        self.assertTrue(payload["can_add"])

    def test_group_card_stays_hidden_without_ldap_instead_of_crashing(self):
        """idm.ldap.is_user_in_group indexes user_information["groups"], which is
        only populated on the LDAP path. Without LDAP it raises KeyError."""
        get_user_model().objects.create_user(username="max", password="pw-for-tests")
        self.client.login(username="max", password="pw-for-tests")

        response = self.client.get("/api/v2/dashboard/cards/")

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("Nur HR", [c["title"] for c in response.json()["cards"]])

    def test_negative_order_comes_first(self):
        DashboardEntry.objects.create(title="Ganz vorn", link="https://a.int.de", order=-1)
        titles = [c["title"] for c in self.client.get("/api/v2/dashboard/cards/").json()["cards"]]
        self.assertEqual(titles[0], "Ganz vorn")


@override_settings(**LOCAL_AUTH)
class CardCreateTests(TestCase):
    def setUp(self):
        self.patcher = patch(NO_REFRESH)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def _login_admin(self):
        get_user_model().objects.create_superuser(username="Administrator", password="pw-for-tests")
        self.client.login(username="Administrator", password="pw-for-tests")

    def test_anonymous_may_not_create(self):
        response = self.client.post(
            "/api/v2/dashboard/cards/",
            {"title": "Böswillig", "link": "evil.example"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(DashboardEntry.objects.exists())

    def test_plain_user_may_not_create(self):
        get_user_model().objects.create_user(username="max", password="pw-for-tests")
        self.client.login(username="max", password="pw-for-tests")

        response = self.client.post(
            "/api/v2/dashboard/cards/",
            {"title": "Meine Kachel", "link": "example.de"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

    def test_admin_creates_a_link_tile(self):
        self._login_admin()

        response = self.client.post(
            "/api/v2/dashboard/cards/",
            {"title": "OpenMoto", "link": "openmoto.de", "description": "Webseite"},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        entry = DashboardEntry.objects.get(title="OpenMoto")
        self.assertEqual(entry.link, "https://openmoto.de")  # scheme added
        self.assertFalse(entry.is_system)
        # Keeps ensure_all_cards_exist_in_database() from sweeping it away.
        self.assertTrue(entry.overwrite_automatic_generation)

    def test_duplicate_title_is_rejected(self):
        self._login_admin()
        DashboardEntry.objects.create(title="OpenMoto", link="https://openmoto.de")

        response = self.client.post(
            "/api/v2/dashboard/cards/",
            {"title": "OpenMoto", "link": "https://andere.de"},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "duplicate_title")
        self.assertEqual(DashboardEntry.objects.filter(title="OpenMoto").count(), 1)


@override_settings(**LOCAL_AUTH)
class CardUpdateTests(TestCase):
    def setUp(self):
        self.patcher = patch(NO_REFRESH)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

        self.entry = DashboardEntry.objects.create(title="Alt", link="https://alt.de", order=5)
        self.system = DashboardEntry.objects.create(
            title="Management", link="/idm/dashboard", order=8, is_system=True
        )

    def _login_admin(self):
        get_user_model().objects.create_superuser(username="Administrator", password="pw-for-tests")
        self.client.login(username="Administrator", password="pw-for-tests")

    def _patch(self, entry, payload):
        return self.client.patch(
            f"/api/v2/dashboard/cards/{entry.id}/", payload, content_type="application/json"
        )

    def test_anonymous_may_not_edit(self):
        self.assertEqual(self._patch(self.entry, {"title": "Neu"}).status_code, 403)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.title, "Alt")

    def test_plain_user_may_not_edit(self):
        get_user_model().objects.create_user(username="max", password="pw-for-tests")
        self.client.login(username="max", password="pw-for-tests")
        self.assertEqual(self._patch(self.entry, {"title": "Neu"}).status_code, 403)

    def test_admin_edits_fields(self):
        self._login_admin()

        response = self._patch(self.entry, {"title": "Neu", "link": "neu.de", "description": "x"})

        self.assertEqual(response.status_code, 200)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.title, "Neu")
        self.assertEqual(self.entry.link, "https://neu.de")  # scheme added
        self.assertEqual(self.entry.description, "x")

    def test_partial_patch_leaves_other_fields_alone(self):
        self._login_admin()
        self._patch(self.entry, {"description": "nur das"})

        self.entry.refresh_from_db()
        self.assertEqual(self.entry.title, "Alt")
        self.assertEqual(self.entry.link, "https://alt.de")

    def test_editing_a_system_card_protects_it_from_the_caddyfile_sweep(self):
        """ensure_all_cards_exist_in_database() resets is_active/disable_iframe and
        can delete the row; overwrite_automatic_generation is the opt-out."""
        self._login_admin()
        self.assertFalse(self.system.overwrite_automatic_generation)

        self._patch(self.system, {"title": "Verwaltung"})

        self.system.refresh_from_db()
        self.assertEqual(self.system.title, "Verwaltung")
        self.assertTrue(self.system.overwrite_automatic_generation)

    def test_hiding_a_system_card_also_protects_it(self):
        self._login_admin()

        self._patch(self.system, {"is_active": False})

        self.system.refresh_from_db()
        self.assertFalse(self.system.is_active)
        self.assertTrue(self.system.overwrite_automatic_generation)
        # app_dashboard/views.py:85 only hides system cards WITHOUT the flag, so
        # it stays listed in the old portal and can be switched back on there.

    def test_duplicate_title_is_rejected_but_keeping_your_own_is_fine(self):
        self._login_admin()

        clash = self._patch(self.entry, {"title": "Management"})
        self.assertEqual(clash.status_code, 400)
        self.assertEqual(clash.json()["error"]["code"], "duplicate_title")

        same = self._patch(self.entry, {"title": "Alt", "description": "geht"})
        self.assertEqual(same.status_code, 200)

    def test_unknown_card_is_404(self):
        self._login_admin()
        response = self.client.patch(
            "/api/v2/dashboard/cards/9999/", {"title": "x"}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 404)


@override_settings(**LOCAL_AUTH)
class CardDeleteTests(TestCase):
    def setUp(self):
        self.patcher = patch(NO_REFRESH)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, True)

        get_user_model().objects.create_superuser(username="Administrator", password="pw-for-tests")
        self.client.login(username="Administrator", password="pw-for-tests")

    def test_deleting_removes_the_row_and_the_icon_file(self):
        with override_settings(MEDIA_ROOT=self.media):
            entry = DashboardEntry.objects.create(title="Mit Bild", link="https://x.de")
            entry.icon.save("icon.png", ContentFile(b"not-really-a-png"), save=True)
            path = entry.icon.path
            self.assertTrue(os.path.exists(path))

            response = self.client.delete(f"/api/v2/dashboard/cards/{entry.id}/")

            self.assertEqual(response.status_code, 204)
            self.assertFalse(DashboardEntry.objects.filter(id=entry.id).exists())
            self.assertFalse(os.path.exists(path), "icon file left behind in MEDIA_ROOT")

    def test_system_cards_cannot_be_deleted(self):
        """A DELETE would be undone: cards.py recreates system cards from the
        Caddyfile on the next sweep."""
        entry = DashboardEntry.objects.create(title="Nextcloud", link="https://c.de", is_system=True)

        response = self.client.delete(f"/api/v2/dashboard/cards/{entry.id}/")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "system_card_undeletable")
        self.assertTrue(DashboardEntry.objects.filter(id=entry.id).exists())

    def test_plain_user_may_not_delete(self):
        entry = DashboardEntry.objects.create(title="X", link="https://x.de")
        self.client.logout()
        get_user_model().objects.create_user(username="max", password="pw-for-tests")
        self.client.login(username="max", password="pw-for-tests")

        self.assertEqual(self.client.delete(f"/api/v2/dashboard/cards/{entry.id}/").status_code, 403)
        self.assertTrue(DashboardEntry.objects.filter(id=entry.id).exists())


@override_settings(**LOCAL_AUTH)
class CardOrderTests(TestCase):
    def setUp(self):
        self.patcher = patch(NO_REFRESH)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

        self.a = DashboardEntry.objects.create(title="A", link="https://a.de", order=5)
        self.b = DashboardEntry.objects.create(title="B", link="https://b.de", order=2)
        self.c = DashboardEntry.objects.create(title="C", link="https://c.de", order=9)

        get_user_model().objects.create_superuser(username="Administrator", password="pw-for-tests")
        self.client.login(username="Administrator", password="pw-for-tests")

    def _order(self, ids):
        return self.client.post(
            "/api/v2/dashboard/cards/order/", {"ids": ids}, content_type="application/json"
        )

    def _orders(self):
        return {e.title: e.order for e in DashboardEntry.objects.all()}

    def test_assigns_a_dense_sequence(self):
        response = self._order([self.c.id, self.a.id, self.b.id])

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self._orders(), {"C": 1, "A": 2, "B": 3})

    def test_the_new_order_is_what_the_grid_returns(self):
        self._order([self.c.id, self.a.id, self.b.id])
        titles = [c["title"] for c in self.client.get("/api/v2/dashboard/cards/").json()["cards"]]
        self.assertEqual(titles, ["C", "A", "B"])

    def test_unknown_ids_are_ignored(self):
        response = self._order([9999, self.b.id, self.a.id, self.c.id])

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self._orders(), {"B": 1, "A": 2, "C": 3})

    def test_omitted_cards_keep_their_relative_order_at_the_end(self):
        self._order([self.c.id])
        self.assertEqual(self._orders(), {"C": 1, "B": 2, "A": 3})  # B(2) before A(5)

    def test_plain_user_may_not_reorder(self):
        self.client.logout()
        get_user_model().objects.create_user(username="max", password="pw-for-tests")
        self.client.login(username="max", password="pw-for-tests")

        self.assertEqual(self._order([self.a.id]).status_code, 403)
        self.assertEqual(self._orders()["A"], 5)


@override_settings(**LOCAL_AUTH)
class IncludeHiddenTests(TestCase):
    def setUp(self):
        self.patcher = patch(NO_REFRESH)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

        DashboardEntry.objects.create(title="Sichtbar", link="https://a.de", order=1)
        DashboardEntry.objects.create(title="Aus", link="https://b.de", order=2, is_active=False)

    def _titles(self, query=""):
        return [c["title"] for c in self.client.get(f"/api/v2/dashboard/cards/{query}").json()["cards"]]

    def test_admins_can_ask_for_deactivated_tiles(self):
        get_user_model().objects.create_superuser(username="Administrator", password="pw-for-tests")
        self.client.login(username="Administrator", password="pw-for-tests")

        self.assertEqual(self._titles(), ["Sichtbar"])
        self.assertEqual(self._titles("?include_hidden=1"), ["Sichtbar", "Aus"])

    def test_non_admins_cannot(self):
        get_user_model().objects.create_user(username="max", password="pw-for-tests")
        self.client.login(username="max", password="pw-for-tests")

        self.assertEqual(self._titles("?include_hidden=1"), ["Sichtbar"])
