#!/usr/bin/env python3
"""
Schluessel der Business-Edition ausstellen (Plan `docs/roadmap/v1-3/editionen.md`).

Nur fuer den Hersteller. Der **private Schluessel** bleibt bei ihm - nie ins Repository, nie auf einen
Kundenserver. Der oeffentliche kommt in `MODULSTACK_EDITION_PUBLIC_KEY` (oder als `DEFAULT_PUBLIC_KEY` in
`core/backend/platform/edition.py`), damit jeder Server die Schluessel ohne Netz pruefen kann.

    python3 core/tools/edition_token.py gen-key
        erzeugt ein Schluesselpaar: privat (geheim halten) und oeffentlich (fuer die Server)

    python3 core/tools/edition_token.py sign --private <privat> --plan updates|support \\
        --customer "Muster GmbH" [--expires 2027-12-31] [--support-email hilfe@example.org] \\
        [--support-phone ...] [--support-reply "1 Werktag"]
        gibt den Schluessel (`wsb1.…`) fuer den Kunden aus
"""

from __future__ import annotations

import argparse
import base64
import json
import sys

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

PREFIX = "wsb1"
PLANS = ("updates", "support")


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def generate() -> tuple[str, str]:
    """Ein Schluesselpaar: (privat, oeffentlich), jeweils 32 Byte in base64url."""
    private = Ed25519PrivateKey.generate()
    raw_private = private.private_bytes(
        serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption()
    )
    raw_public = private.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return b64(raw_private), b64(raw_public)


def sign(private: str, *, plan: str, customer: str, expires: str | None = None, support: dict | None = None) -> str:
    """Der Schluessel `wsb1.<Nutzdaten>.<Signatur>`. Die Signatur gilt fuer `wsb1.<Nutzdaten>`."""
    if plan not in PLANS:
        raise ValueError(f"Plan muss einer von {PLANS} sein")
    payload: dict = {"edition": "business", "plan": plan, "customer": customer}
    if expires:
        payload["expires"] = expires
    if support:
        payload["support"] = support
    body = b64(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    key = Ed25519PrivateKey.from_private_bytes(unb64(private))
    return f"{PREFIX}.{body}.{b64(key.sign(f'{PREFIX}.{body}'.encode('ascii')))}"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("gen-key")
    one = sub.add_parser("sign")
    one.add_argument("--private", required=True, help="privater Schluessel aus gen-key")
    one.add_argument("--plan", required=True, choices=PLANS)
    one.add_argument("--customer", required=True)
    one.add_argument("--expires", help="Ablauf, JJJJ-MM-TT (ohne: laeuft nicht ab)")
    one.add_argument("--support-email")
    one.add_argument("--support-phone")
    one.add_argument("--support-reply", help="Antwortzeit, etwa '1 Werktag'")
    args = parser.parse_args(argv)

    if args.command == "gen-key":
        private, public = generate()
        print(f"privat (GEHEIM, nur beim Hersteller): {private}")
        print(f"oeffentlich (fuer die Server, MODULSTACK_EDITION_PUBLIC_KEY): {public}")
        return 0

    support = {
        key: value
        for key, value in (("email", args.support_email), ("phone", args.support_phone), ("reply", args.support_reply))
        if value
    }
    print(sign(args.private, plan=args.plan, customer=args.customer, expires=args.expires, support=support or None))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
