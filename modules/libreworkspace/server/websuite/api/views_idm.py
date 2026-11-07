"""Users and groups of Libre Workspace (Samba AD) for modulstack.app.

Built on the library of the old portal (``idm.ldap``, ``idm.idm``,
``idm.permissions``); Libre Workspace itself is not changed. What the portal
views do around a library call (2FA reset, stale Django user, Linux password)
happens here as well, so a user created here behaves like one created there.

The library reports failures by *returning* a message (``None`` means
success). Every such message becomes ``400`` with that text as ``detail``.

Guarded here, because the library does not guard everything itself:

- system users (``ldap_is_system_user``) and ``Administrator``: no delete, no
  disable, no password change (the master password is changed elsewhere)
- system groups (``ldap_is_system_group``) are invisible and unchangeable
- privileged groups (Administrators, Domain Admins, ...) are not changed via
  membership - the ``admin`` flag of a user does that, consistently
"""

import re
import subprocess

from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils.translation import gettext as _
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

import idm.idm
import idm.ldap
import idm.permissions

from .errors import VALIDATION_FAILED, error_response

NAME = re.compile(r"^[a-z0-9.\-äöü]+$")
MIN_PASSWORD = 8
NOT_FOUND = "not_found"
PROTECTED = "protected"
LIBRARY_ERROR = "library_error"


# --------------------------------------------------------------------- helpers


def _refuse_unless_admin(request):
    if not idm.permissions.is_system_admin(request.user):
        return error_response("permission_denied", _("Only administrators may manage users."), status=403)
    return None


def _no_directory():
    """Ohne Samba liefert idm.ldap still leere Listen - das soll man sehen."""
    if getattr(settings, "AUTH_LDAP_ENABLED", False):
        return None
    return error_response(
        "no_directory",
        _("This server has no user directory (Samba) yet - set up Libre Workspace first."),
        status=409,
    )


def _cn_of_dn(dn: str) -> str:
    first = (dn or "").split(",", 1)[0]
    return first[3:] if first.lower().startswith("cn=") else first


def _same_dn(a: str, b: str) -> bool:
    return (a or "").strip().lower() == (b or "").strip().lower()


def _is_protected_user(cn: str) -> bool:
    return cn.lower() == "administrator" or idm.ldap.ldap_is_system_user(cn)


def _is_privileged_group(cn: str) -> bool:
    return cn.lower() in idm.permissions.PRIVILEGED_GROUP_CNS


def _library_failed(message):
    return error_response(LIBRARY_ERROR, str(message), status=400)


def _visible_groups() -> list[dict]:
    return [g for g in idm.ldap.ldap_get_all_groups() or [] if not idm.ldap.ldap_is_system_group(g["cn"])]


def _group_dn(cn: str):
    info = idm.ldap.ldap_get_group_information_of_cn(cn)
    return info["dn"] if info else None


def _user_payload(info: dict) -> dict:
    groups = sorted(
        {
            _cn_of_dn(dn)
            for dn in info.get("groups") or []
            if not idm.ldap.ldap_is_system_group(_cn_of_dn(dn))
        },
        key=str.lower,
    )
    cn = info.get("cn") or info.get("username")
    return {
        "cn": cn,
        "username": info.get("username") or cn,
        "first_name": info.get("first_name") or "",
        "last_name": info.get("last_name") or "",
        "display_name": (info.get("displayName") or "").strip(),
        "mail": (info.get("mail") or "").strip(),
        "enabled": bool(info.get("enabled")),
        "admin": bool(info.get("admin")),
        "user_admin": bool(info.get("user_admin")),
        "groups": groups,
        "protected": _is_protected_user(cn or ""),
    }


def _members_of(group_dn: str, users=None) -> list[str]:
    users = users if users is not None else idm.ldap.ldap_get_all_users() or []
    return sorted(
        (u.get("cn") for u in users if any(_same_dn(dn, group_dn) for dn in u.get("groups") or [])),
        key=str.lower,
    )


def _group_payload(group: dict, users=None) -> dict:
    members = _members_of(group["dn"], users)
    return {
        "cn": group["cn"],
        "description": group.get("description") or "",
        "default_group": bool(group.get("defaultGroup")),
        "members": members,
        "privileged": _is_privileged_group(group["cn"]),
    }


def _set_linux_password(username: str, password: str):
    """Like ``unix.change_password_for_linux_user``, but without a shell.

    That function builds ``echo "user:password" | chpasswd`` as a string - a
    password with ``"``, ``$`` or a backtick would run as root. Here
    ``chpasswd`` reads the line from stdin.
    """
    if subprocess.run(["getent", "passwd", username], capture_output=True).returncode != 0:
        return None
    groups = subprocess.run(["id", "-nG", username], capture_output=True, text=True)
    if "libre-workspace-users" not in groups.stdout.split():
        return None
    done = subprocess.run(["chpasswd"], input=f"{username}:{password}\n", text=True, capture_output=True)
    if done.returncode != 0:
        return _("Error: Password for user in linux: could not be changed.")
    return None


def _validate_password(password) -> str | None:
    if not isinstance(password, str) or len(password) < MIN_PASSWORD:
        return _("At least %(n)d characters.") % {"n": MIN_PASSWORD}
    if ":" in password or "\n" in password:
        return _("The password must not contain a colon or a line break.")
    return None


def _apply_memberships(user_dn: str, wanted: set[str], current: set[str]):
    """Adds and removes group memberships; privileged and system groups stay."""
    for cn in sorted(wanted - current):
        if _is_privileged_group(cn) or idm.ldap.ldap_is_system_group(cn):
            continue
        dn = _group_dn(cn)
        if not dn:
            return _("Group %(cn)s does not exist.") % {"cn": cn}
        failed = idm.ldap.ldap_add_user_to_group(user_dn, dn)
        if failed:
            return failed
    for cn in sorted(current - wanted):
        if _is_privileged_group(cn) or idm.ldap.ldap_is_system_group(cn):
            continue
        dn = _group_dn(cn)
        if dn:
            failed = idm.ldap.ldap_remove_user_from_group(user_dn, dn)
            if failed:
                return failed
    return None


# ----------------------------------------------------------------------- users


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def users(request):
    refused = _refuse_unless_admin(request) or _no_directory()
    if refused:
        return refused

    if request.method == "GET":
        listed = []
        for user in idm.ldap.ldap_get_all_users() or []:
            listed.append(_user_payload({**user, "user_admin": None}))
        return Response({"users": listed})

    data = request.data
    username = (data.get("username") or "").strip().lower()
    fields = {}
    if not NAME.match(username):
        fields["username"] = [_("Only lowercase letters, digits, dots and hyphens.")]
    password_error = _validate_password(data.get("password"))
    if password_error:
        fields["password"] = [password_error]
    mail = (data.get("mail") or "").strip()
    if mail and idm.ldap.ldap_is_email_already_used(mail):
        fields["mail"] = [_("This e-mail address is already in use.")]
    if fields:
        return error_response(VALIDATION_FAILED, fields=fields)

    failed = idm.ldap.ldap_create_user(
        {
            "username": username,
            "password": data["password"],
            "first_name": (data.get("first_name") or "").strip(),
            "last_name": (data.get("last_name") or "").strip(),
            "mail": mail,
            "admin": bool(data.get("admin")),
            "user_admin": bool(data.get("user_admin")),
        }
    )
    if failed:
        return _library_failed(failed)

    # Wie das Portal: keine alten zweiten Faktoren, kein veralteter Django-Benutzer.
    idm.idm.reset_2fa_for_username(username)
    get_user_model().objects.filter(username__iexact=username).exclude(username__iexact="administrator").delete()

    info = idm.ldap.get_user_information_of_cn(username)
    groups = data.get("groups")
    if info and isinstance(groups, list):
        current = {_cn_of_dn(dn) for dn in info.get("groups") or []}
        failed = _apply_memberships(info["dn"], {str(g) for g in groups}, current)
        if failed:
            return _library_failed(failed)
        info = idm.ldap.get_user_information_of_cn(username)
    return Response(_user_payload(info or {"cn": username, "username": username}), status=201)


@api_view(["GET", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def user_detail(request, cn):
    refused = _refuse_unless_admin(request) or _no_directory()
    if refused:
        return refused
    info = idm.ldap.get_user_information_of_cn(cn)
    if not info or idm.ldap.ldap_is_system_user(cn):
        return error_response(NOT_FOUND, _("User not found."), status=404)

    if request.method == "GET":
        return Response(_user_payload(info))

    if request.method == "DELETE":
        if _is_protected_user(cn):
            return error_response(PROTECTED, _("The Administrator user cannot be deleted."), status=409)
        refused_reason = idm.permissions.validate_user_deletion(request.user, cn)
        if refused_reason:
            return error_response(PROTECTED, refused_reason, status=409)
        username = info.get("username") or cn
        idm.idm.reset_2fa_for_username(username)
        try:
            import services.ai_service as ai_service

            ai_service.delete_user_ai_tier(username)
        except Exception:
            pass  # Ohne KI-Dienst gibt es nichts aufzuräumen.
        get_user_model().objects.filter(username__iexact=username).exclude(username__iexact="administrator").delete()
        failed = idm.ldap.ldap_delete_user(cn)
        if failed:
            return _library_failed(failed)
        return Response(status=204)

    # PATCH: ldap_update_user schreibt jedes Feld, also den ganzen Stand schicken.
    data = request.data
    current = _user_payload(info)
    merged = {**current, **{k: data[k] for k in ("first_name", "last_name", "display_name", "mail", "enabled", "admin", "user_admin") if k in data}}
    if _is_protected_user(cn) and (not merged["enabled"] or not merged["admin"]):
        return error_response(PROTECTED, _("The Administrator user stays enabled and administrator."), status=409)
    mail = (merged["mail"] or "").strip()
    if mail and mail.lower() != current["mail"].lower() and idm.ldap.ldap_is_email_already_used(mail, exclude_cn=cn):
        return error_response(VALIDATION_FAILED, fields={"mail": [_("This e-mail address is already in use.")]})
    failed = idm.ldap.ldap_update_user(
        cn,
        {
            "first_name": (merged["first_name"] or "").strip(),
            "last_name": (merged["last_name"] or "").strip(),
            "displayName": (merged["display_name"] or "").strip(),
            "mail": mail,
            "enabled": bool(merged["enabled"]),
            "admin": bool(merged["admin"]),
            "user_admin": bool(merged["user_admin"]),
        },
    )
    if failed:
        return _library_failed(failed)
    return Response(_user_payload(idm.ldap.get_user_information_of_cn(cn) or info))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def user_password(request, cn):
    refused = _refuse_unless_admin(request) or _no_directory()
    if refused:
        return refused
    info = idm.ldap.get_user_information_of_cn(cn)
    if not info or idm.ldap.ldap_is_system_user(cn):
        return error_response(NOT_FOUND, _("User not found."), status=404)
    if _is_protected_user(cn):
        return error_response(PROTECTED, _("The master password is changed elsewhere."), status=409)
    password = request.data.get("password")
    problem = _validate_password(password)
    if problem:
        return error_response(VALIDATION_FAILED, fields={"password": [problem]})
    failed = idm.ldap.set_ldap_user_new_password(info["dn"], password)
    if failed:
        return _library_failed(failed)
    failed = _set_linux_password(info.get("username") or cn, password)
    if failed:
        return _library_failed(failed)
    return Response(status=204)


@api_view(["PUT"])
@permission_classes([IsAuthenticated])
def user_groups(request, cn):
    refused = _refuse_unless_admin(request) or _no_directory()
    if refused:
        return refused
    info = idm.ldap.get_user_information_of_cn(cn)
    if not info or idm.ldap.ldap_is_system_user(cn):
        return error_response(NOT_FOUND, _("User not found."), status=404)
    wanted = request.data.get("groups")
    if not isinstance(wanted, list):
        return error_response(VALIDATION_FAILED, fields={"groups": [_("A list of group names.")]})
    current = {_cn_of_dn(dn) for dn in info.get("groups") or []}
    failed = _apply_memberships(info["dn"], {str(g) for g in wanted}, current)
    if failed:
        return _library_failed(failed)
    return Response(_user_payload(idm.ldap.get_user_information_of_cn(cn) or info))


# ---------------------------------------------------------------------- groups


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def groups(request):
    refused = _refuse_unless_admin(request) or _no_directory()
    if refused:
        return refused

    if request.method == "GET":
        users_list = idm.ldap.ldap_get_all_users() or []
        return Response({"groups": [_group_payload(g, users_list) for g in _visible_groups()]})

    data = request.data
    cn = (data.get("cn") or "").strip().lower()
    if not NAME.match(cn):
        return error_response(VALIDATION_FAILED, fields={"cn": [_("Only lowercase letters, digits, dots and hyphens.")]})
    if idm.ldap.ldap_is_system_group(cn) or idm.ldap.ldap_get_group_information_of_cn(cn):
        return error_response(VALIDATION_FAILED, fields={"cn": [_("This group already exists.")]})
    failed = idm.ldap.ldap_create_group(
        {
            "cn": cn,
            "description": (data.get("description") or "").strip(),
            "defaultGroup": bool(data.get("default_group")),
            "disabled_signals": [],
        }
    )
    if failed:
        return _library_failed(failed)
    group = idm.ldap.ldap_get_group_information_of_cn(cn)
    return Response(_group_payload(group) if group else {"cn": cn, "members": []}, status=201)


@api_view(["GET", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def group_detail(request, cn):
    refused = _refuse_unless_admin(request) or _no_directory()
    if refused:
        return refused
    group = idm.ldap.ldap_get_group_information_of_cn(cn)
    if not group or idm.ldap.ldap_is_system_group(cn):
        return error_response(NOT_FOUND, _("Group not found."), status=404)

    if request.method == "GET":
        return Response(_group_payload(group))

    if _is_privileged_group(cn):
        return error_response(PROTECTED, _("This group belongs to the system."), status=409)

    if request.method == "DELETE":
        failed = idm.ldap.ldap_delete_group(cn)
        if failed:
            return _library_failed(failed)
        return Response(status=204)

    data = request.data
    failed = idm.ldap.ldap_update_group(
        cn,
        {
            "description": (data.get("description", group.get("description")) or "").strip(),
            "defaultGroup": bool(data.get("default_group", group.get("defaultGroup"))),
            "disabled_signals": None,  # unverändert lassen
        },
    )
    if failed:
        return _library_failed(failed)
    return Response(_group_payload(idm.ldap.ldap_get_group_information_of_cn(cn) or group))


@api_view(["PUT"])
@permission_classes([IsAuthenticated])
def group_members(request, cn):
    refused = _refuse_unless_admin(request) or _no_directory()
    if refused:
        return refused
    group = idm.ldap.ldap_get_group_information_of_cn(cn)
    if not group or idm.ldap.ldap_is_system_group(cn):
        return error_response(NOT_FOUND, _("Group not found."), status=404)
    if _is_privileged_group(cn):
        return error_response(PROTECTED, _("Administrators are set on the user (admin)."), status=409)
    wanted = request.data.get("members")
    if not isinstance(wanted, list):
        return error_response(VALIDATION_FAILED, fields={"members": [_("A list of user names.")]})

    users_list = idm.ldap.ldap_get_all_users() or []
    by_cn = {u["cn"].lower(): u for u in users_list}
    wanted_set = {str(m).lower() for m in wanted}
    unknown = sorted(m for m in wanted_set if m not in by_cn)
    if unknown:
        return error_response(VALIDATION_FAILED, fields={"members": [_("Unknown users: %(u)s") % {"u": ", ".join(unknown)}]})
    current = {m.lower() for m in _members_of(group["dn"], users_list)}
    for name in sorted(wanted_set - current):
        failed = idm.ldap.ldap_add_user_to_group(by_cn[name]["dn"], group["dn"])
        if failed:
            return _library_failed(failed)
    for name in sorted(current - wanted_set):
        failed = idm.ldap.ldap_remove_user_from_group(by_cn[name]["dn"], group["dn"])
        if failed:
            return _library_failed(failed)
    return Response(_group_payload(idm.ldap.ldap_get_group_information_of_cn(cn) or group))
