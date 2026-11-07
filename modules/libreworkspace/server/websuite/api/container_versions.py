"""Which version a container runs, and on which runtime -- read from `docker inspect`.

Nothing is executed inside the container. Two sources, both part of the image:

  * the version of the software: the image tag (`activepieces/activepieces:0.82.0`), or -- when
    the tag says nothing (`latest`, a digest) -- the label `org.opencontainers.image.version`
    most official images carry;
  * the runtime: official base images announce it in their environment (`NODE_VERSION`,
    `PHP_VERSION`, `PYTHON_VERSION` ...).

Only those named variables leave this module. The rest of a container's environment holds
passwords and keys (`POSTGRES_PASSWORD`, `AP_JWT_SECRET`) and is never returned.

No Django and no subprocess in here, so it can be tested anywhere.
"""

import json

#: Environment variable -> what the panel calls it. Order is the order shown.
RUNTIMES = (
    ("NODE_VERSION", "Node.js"),
    ("PHP_VERSION", "PHP"),
    ("PYTHON_VERSION", "Python"),
    ("JAVA_VERSION", "Java"),
    ("GOLANG_VERSION", "Go"),
    ("RUBY_VERSION", "Ruby"),
    ("BUN_VERSION", "Bun"),
    ("PG_VERSION", "PostgreSQL"),
    ("MARIADB_VERSION", "MariaDB"),
    ("MYSQL_VERSION", "MySQL"),
    ("REDIS_VERSION", "Redis"),
    ("NGINX_VERSION", "nginx"),
)

VERSION_LABELS = ("org.opencontainers.image.version", "org.label-schema.version", "version")
#: Tags that name a channel, not a version.
VAGUE_TAGS = {"latest", "stable", "main", "master", "edge", "nightly", "release", "lts"}
MAX_VALUE = 60


def image_tag(image: str) -> str:
    """`n8nio/n8n:2.44.5` -> `2.44.5`; empty without a tag or with a digest only."""
    name = (image or "").split("@", 1)[0]
    last = name.rsplit("/", 1)[-1]
    return last.split(":", 1)[1] if ":" in last else ""


def _clean(value) -> str:
    text = str(value or "").strip()
    return text[:MAX_VALUE] if text and all(ch.isprintable() for ch in text) else ""


def versions(info: dict) -> dict:
    """One entry of `docker inspect` -> `{version, version_source, runtimes: [{name, version}]}`."""
    config = info.get("Config") or {}
    tag = image_tag(config.get("Image") or "")
    labels = config.get("Labels") or {}
    version, source = "", ""
    if tag and tag.lower() not in VAGUE_TAGS:
        version, source = _clean(tag), "tag"
    else:
        for key in VERSION_LABELS:
            if _clean(labels.get(key)):
                version, source = _clean(labels[key]), "label"
                break
    env = {}
    for entry in config.get("Env") or []:
        key, _, value = str(entry).partition("=")
        env[key] = value
    runtimes = [{"name": label, "version": _clean(env[key])} for key, label in RUNTIMES if _clean(env.get(key))]
    return {"version": version, "version_source": source, "runtimes": runtimes}


def by_container(output: str) -> dict:
    """`docker inspect a b c` (a JSON array) -> container name -> `versions()`."""
    try:
        entries = json.loads(output or "[]")
    except ValueError:
        return {}
    out = {}
    for info in entries if isinstance(entries, list) else []:
        if isinstance(info, dict):
            name = str(info.get("Name") or "").lstrip("/")
            if name:
                out[name] = versions(info)
    return out
