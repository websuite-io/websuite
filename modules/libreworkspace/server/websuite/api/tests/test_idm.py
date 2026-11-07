"""Users and groups: the views around ``idm.ldap`` - LDAP itself is mocked."""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from websuite.api import views_idm

LOCAL_AUTH = dict(
    AUTH_LDAP_ENABLED=False,
    AUTHENTICATION_BACKENDS=["django.contrib.auth.backends.ModelBackend"],
)
# Angemeldet wird lokal (ModelBackend); das Verzeichnis selbst ist gefälscht.
with_directory = patch.object(views_idm, "_no_directory", lambda: None)
PASSWORD = "pw-for-tests"
DC = "dc=int,dc=example,dc=org"


def dn(cn, ou="Users"):
    return f"cn={cn},cn={ou},{DC}"


ANNA = {
    "cn": "anna", "username": "anna", "first_name": "Anna", "last_name": "Muster",
    "displayName": "Anna Muster", "mail": "anna@example.org", "enabled": True, "admin": False,
    "user_admin": False, "dn": dn("anna"), "groups": [dn("vertrieb"), dn("Domain Users")],
}
ADMIN = {**ANNA, "cn": "Administrator", "username": "Administrator", "dn": dn("Administrator"), "admin": True, "groups": []}
VERTRIEB = {"cn": "vertrieb", "dn": dn("vertrieb"), "description": "Team", "defaultGroup": False}
DEV = {"cn": "dev", "dn": dn("dev"), "description": "", "defaultGroup": False}
DEVELOPERS = {"cn": "developers", "dn": dn("developers"), "description": "", "defaultGroup": False}
SYSTEM_GROUPS = {"domain users", "domain admins", "administrators"}


class FakeLdap:
    """Just enough of ``idm.ldap`` for the views, with a call log."""

    def __init__(self):
        self.users = {"anna": dict(ANNA), "administrator": dict(ADMIN)}
        self.groups = {"vertrieb": dict(VERTRIEB), "dev": dict(DEV), "developers": dict(DEVELOPERS)}
        self.calls = []

    def ldap_get_all_users(self):
        return [u for u in self.users.values()]

    def get_user_information_of_cn(self, cn):
        return self.users.get(cn.lower())

    def ldap_is_system_user(self, cn):
        return cn.lower() in {"guest", "krbtgt", "admin"}

    def ldap_is_system_group(self, cn):
        return cn.lower() in SYSTEM_GROUPS

    def ldap_get_all_groups(self):
        return list(self.groups.values())

    def ldap_get_group_information_of_cn(self, cn):
        return self.groups.get(cn.lower())

    def ldap_is_email_already_used(self, mail, exclude_cn=None):
        return any(u["mail"] == mail and u["cn"] != exclude_cn for u in self.users.values())

    def ldap_create_user(self, info):
        self.calls.append(("create_user", info))
        self.users[info["username"]] = {**ANNA, **info, "cn": info["username"], "dn": dn(info["username"]), "groups": [], "displayName": ""}

    def ldap_update_user(self, cn, info):
        self.calls.append(("update_user", cn, info))
        self.users[cn.lower()].update(info)

    def ldap_delete_user(self, cn):
        self.calls.append(("delete_user", cn))
        self.users.pop(cn.lower())

    def set_ldap_user_new_password(self, user_dn, password):
        self.calls.append(("password", user_dn))

    def ldap_add_user_to_group(self, user_dn, group_dn):
        self.calls.append(("add", user_dn, group_dn))
        for u in self.users.values():
            if u["dn"] == user_dn:
                u["groups"] = [*u["groups"], group_dn]

    def ldap_remove_user_from_group(self, user_dn, group_dn):
        self.calls.append(("remove", user_dn, group_dn))
        for u in self.users.values():
            if u["dn"] == user_dn:
                u["groups"] = [g for g in u["groups"] if g != group_dn]

    def ldap_create_group(self, info):
        self.calls.append(("create_group", info))
        self.groups[info["cn"]] = {"cn": info["cn"], "dn": dn(info["cn"]), "description": info["description"], "defaultGroup": info["defaultGroup"]}

    def ldap_update_group(self, cn, info):
        self.calls.append(("update_group", cn, info))

    def ldap_delete_group(self, cn):
        self.calls.append(("delete_group", cn))
        self.groups.pop(cn)


@override_settings(**LOCAL_AUTH)
class IdmViewTests(TestCase):
    def setUp(self):
        with_directory.start()
        self.addCleanup(with_directory.stop)
        self.ldap = FakeLdap()
        for name in [n for n in dir(FakeLdap) if not n.startswith("_")]:
            patcher = patch.object(views_idm.idm.ldap, name, getattr(self.ldap, name), create=True)
            patcher.start()
            self.addCleanup(patcher.stop)
        for target in ("reset_2fa_for_username",):
            patcher = patch.object(views_idm.idm.idm, target, lambda *a, **k: None)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = patch.object(views_idm, "_set_linux_password", lambda *a: None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def login(self, admin=True):
        User = get_user_model()
        if admin:
            User.objects.create_superuser(username="Administrator", password=PASSWORD)
            self.client.login(username="Administrator", password=PASSWORD)
        else:
            User.objects.create_user(username="max", password=PASSWORD)
            self.client.login(username="max", password=PASSWORD)

    def send(self, method, path, payload=None):
        return getattr(self.client, method)(f"/api/v2/{path}", payload or {}, content_type="application/json")

    # --- Zugang
    def test_only_administrators(self):
        self.login(admin=False)
        self.assertEqual(self.client.get("/api/v2/users/").status_code, 403)
        self.assertEqual(self.client.get("/api/v2/groups/").status_code, 403)

    # --- Benutzer
    def test_lists_users_with_their_visible_groups(self):
        self.login()
        users = {u["cn"]: u for u in self.client.get("/api/v2/users/").json()["users"]}
        self.assertEqual(users["anna"]["groups"], ["vertrieb"])  # Domain Users ist ein Systemgruppe
        self.assertTrue(users["Administrator"]["protected"])
        self.assertFalse(users["anna"]["protected"])

    def test_create_validates_and_sets_groups(self):
        self.login()
        bad = self.send("post", "users/", {"username": "Max Muster", "password": "kurz"})
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(set(bad.json()["error"]["fields"]), {"username", "password"})

        taken = self.send("post", "users/", {"username": "max", "password": "lang-genug", "mail": "anna@example.org"})
        self.assertIn("mail", taken.json()["error"]["fields"])

        ok = self.send("post", "users/", {"username": "max", "password": "lang-genug", "groups": ["vertrieb", "domain admins"]})
        self.assertEqual(ok.status_code, 201, ok.content)
        self.assertEqual(ok.json()["groups"], ["vertrieb"])  # privilegierte Gruppe nicht über Mitgliedschaft
        self.assertEqual(self.ldap.calls[0][0], "create_user")

    def test_library_message_becomes_400(self):
        self.login()
        with patch.object(views_idm.idm.ldap, "ldap_create_user", lambda info: "Error: constraint violation"):
            response = self.send("post", "users/", {"username": "max", "password": "lang-genug"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["detail"], "Error: constraint violation")

    def test_patch_sends_the_whole_state(self):
        self.login()
        response = self.send("patch", "users/anna/", {"last_name": "Neu"})
        self.assertEqual(response.status_code, 200, response.content)
        _, cn, info = self.ldap.calls[-1]
        self.assertEqual(cn, "anna")
        self.assertEqual(info["last_name"], "Neu")
        self.assertEqual(info["first_name"], "Anna")
        self.assertTrue(info["enabled"])  # fehlt es, schaltete die Bibliothek ab

    def test_administrator_is_protected(self):
        self.login()
        self.assertEqual(self.send("delete", "users/Administrator/").status_code, 409)
        self.assertEqual(self.send("patch", "users/Administrator/", {"enabled": False}).status_code, 409)
        self.assertEqual(self.send("post", "users/Administrator/password/", {"password": "lang-genug"}).status_code, 409)

    def test_password_and_delete(self):
        self.login()
        self.assertEqual(self.send("post", "users/anna/password/", {"password": "a:b-lang-genug"}).status_code, 400)
        self.assertEqual(self.send("post", "users/anna/password/", {"password": "lang-genug"}).status_code, 204)
        self.assertEqual(self.send("delete", "users/anna/").status_code, 204)
        self.assertEqual(self.send("get", "users/anna/").status_code, 404)

    def test_user_groups_diff(self):
        self.login()
        response = self.send("put", "users/anna/groups/", {"groups": ["dev"]})
        self.assertEqual(response.json()["groups"], ["dev"])
        kinds = [c[0] for c in self.ldap.calls]
        self.assertEqual(kinds, ["add", "remove"])

    # --- Gruppen
    def test_members_compare_whole_dns(self):
        """„dev" darf nicht die Mitglieder von „developers" bekommen (Teilstring)."""
        self.login()
        self.ldap.users["anna"]["groups"] = [dn("developers")]
        groups = {g["cn"]: g for g in self.client.get("/api/v2/groups/").json()["groups"]}
        self.assertEqual(groups["dev"]["members"], [])
        self.assertEqual(groups["developers"]["members"], ["anna"])
        self.assertNotIn("domain users", groups)

    def test_create_update_delete_group(self):
        self.login()
        self.assertEqual(self.send("post", "groups/", {"cn": "Mit Leerzeichen"}).status_code, 400)
        self.assertEqual(self.send("post", "groups/", {"cn": "vertrieb"}).status_code, 400)
        self.assertEqual(self.send("post", "groups/", {"cn": "support", "description": "Hilfe"}).status_code, 201)
        self.assertEqual(self.send("patch", "groups/support/", {"description": "Neu"}).status_code, 200)
        self.assertEqual(self.send("delete", "groups/support/").status_code, 204)
        self.assertEqual(self.send("get", "groups/domain users/").status_code, 404)

    def test_group_members_set(self):
        self.login()
        response = self.send("put", "groups/dev/members/", {"members": ["anna"]})
        self.assertEqual(response.json()["members"], ["anna"])
        self.assertEqual(self.send("put", "groups/dev/members/", {"members": ["niemand"]}).status_code, 400)


@override_settings(**LOCAL_AUTH)
class NoDirectoryTests(TestCase):
    def test_says_so_instead_of_an_empty_list(self):
        get_user_model().objects.create_superuser(username="Administrator", password=PASSWORD)
        self.client.login(username="Administrator", password=PASSWORD)
        response = self.client.get("/api/v2/users/")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "no_directory")
