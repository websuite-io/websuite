#!/usr/bin/env python3
"""
Die Weboberflaeche von Libre Workspace bedienen wie ein Mensch - fuer den Ende-zu-Ende-Test des
Add-ons (`e2e-orbstack.sh`). Nur Standardbibliothek.

Zertifikate werden **geprueft** - gegen die eigene Zertifizierungsstelle von Caddy auf der
Testmaschine (`--ca`), nicht abgeschaltet.

    lw_web.py --ca root.crt welcome  --base https://IP        --password P
    lw_web.py --ca root.crt upload   --base https://IP:23816  --password P --file paket.deb
    lw_web.py --ca root.crt get      --base https://IP:23816  --password P --path /unix/addons [--contains WebSuite]
    lw_web.py --ca root.crt check    --url https://IP:23817/api/health [--contains ok]
"""

from __future__ import annotations

import argparse
import http.cookiejar
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path


class Browser:
    def __init__(self, base: str, ca: Path):
        self.base = base.rstrip("/")
        self.jar = http.cookiejar.CookieJar()
        context = ssl.create_default_context(cafile=str(ca))
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar), urllib.request.HTTPSHandler(context=context)
        )

    def csrf(self) -> str:
        for cookie in self.jar:
            if cookie.name == "csrftoken":
                return cookie.value
        return ""

    def request(self, path: str, data: bytes | None = None, headers: dict | None = None) -> tuple[int, str, str]:
        url = path if path.startswith("http") else self.base + path
        req = urllib.request.Request(url, data=data, headers={"Referer": self.base + "/", **(headers or {})})
        try:
            with self.opener.open(req, timeout=300) as response:
                return response.status, response.geturl(), response.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as error:
            return error.code, url, error.read().decode("utf-8", "replace")

    def get(self, path: str) -> tuple[int, str, str]:
        return self.request(path)

    def post(self, path: str, fields: dict[str, str]) -> tuple[int, str, str]:
        self.get(path)  # CSRF-Cookie der Seite holen
        body = urllib.parse.urlencode({**fields, "csrfmiddlewaretoken": self.csrf()}).encode()
        return self.request(path, body, {"Content-Type": "application/x-www-form-urlencoded"})

    def upload(self, path: str, field: str, file: Path) -> tuple[int, str, str]:
        self.get(path)
        boundary = uuid.uuid4().hex
        parts = [
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"csrfmiddlewaretoken\"\r\n\r\n{self.csrf()}\r\n".encode(),
            (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field}\"; filename=\"{file.name}\"\r\n"
             f"Content-Type: {'application/zip' if file.suffix == '.zip' else 'application/vnd.debian.binary-package'}"
             "\r\n\r\n").encode(),
            file.read_bytes(),
            f"\r\n--{boundary}--\r\n".encode(),
        ]
        return self.request(path, b"".join(parts), {"Content-Type": f"multipart/form-data; boundary={boundary}"})

    def login(self, password: str, user: str = "Administrator") -> None:
        # Ohne LDAP (Lite) legt Libre Workspace den Administrator erst beim ersten Aufruf der Startseite an
        # (`ensure_superuser_exists` im Dashboard) - wie ein Mensch zuerst die Startseite oeffnen.
        self.get("/")
        status, url, body = self.post("/idm/login", {"username": user, "password": password})
        if status >= 400 or url.rstrip("/").endswith("/idm/login"):
            raise SystemExit(f"Anmeldung gescheitert ({status}, {url})")


def welcome(args) -> None:
    """Der Einrichtungsassistent: Sprache, Passwort, keine Apps (Lite), Zugang ueber Port 23816."""
    browser = Browser(args.base, args.ca)
    steps = [
        ("/welcome/start", {"language_code": "de"}, "/welcome/password"),
        ("/welcome/password", {"password": args.password, "password_repeat": args.password}, "/welcome/select_apps"),
        ("/welcome/select_apps", {}, "/welcome/libreworkspace_lite"),
        ("/welcome/libreworkspace_lite", {"visibility": "port", "further_root_domain": "int.de"},
         "/welcome/installation_running"),
    ]
    for path, fields, expected in steps:
        status, url, body = browser.post(path, fields)
        if status >= 400 or not url.rstrip("/").endswith(expected):
            raise SystemExit(f"Assistent haengt bei {path}: {status}, weiter auf {url} statt {expected}")
        print(f"  {path} → {expected}")


def upload(args) -> None:
    browser = Browser(args.base, args.ca)
    browser.login(args.password)
    status, url, body = browser.upload("/unix/add_addon", "file", args.file)
    # Libre Workspace antwortet unter derselben Adresse mit einer Meldung (`message(...)`) - der Erfolg steht
    # nur im Text, in der Sprache des Portals.
    if status >= 400 or not any(t in body for t in ("The Addon has been uploaded", "Das Addon wurde hochgeladen")):
        raise SystemExit(f"Hochladen gescheitert: {status}, {url}")
    print("  hochgeladen, die Einrichtung laeuft im Hintergrund")


def get(args) -> None:
    browser = Browser(args.base, args.ca)
    browser.login(args.password)
    status, url, body = browser.get(args.path)
    if status >= 400 or (args.contains and args.contains not in body):
        raise SystemExit(f"{args.path}: {status}" + (f", ohne „{args.contains}“" if args.contains else ""))
    print(f"  {args.path}: {status}")


def check(args) -> None:
    browser = Browser(args.url, args.ca)
    status, url, body = browser.get(args.url)
    if status != 200 or (args.contains and args.contains not in body):
        raise SystemExit(f"{args.url}: {status}" + (f", ohne „{args.contains}“" if args.contains else ""))
    print(f"  {args.url}: 200")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ca", type=Path, required=True, help="Stammzertifikat von Caddy auf der Testmaschine")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("welcome", "upload", "get"):
        one = sub.add_parser(name)
        one.add_argument("--base", required=True)
        one.add_argument("--password", required=True)
        if name == "upload":
            one.add_argument("--file", type=Path, required=True)
        if name == "get":
            one.add_argument("--path", required=True)
            one.add_argument("--contains")
    one = sub.add_parser("check")
    one.add_argument("--url", required=True)
    one.add_argument("--contains")
    args = parser.parse_args(argv)
    {"welcome": welcome, "upload": upload, "get": get, "check": check}[args.command](args)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
