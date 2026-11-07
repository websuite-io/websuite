"""Version and runtime of a container from `docker inspect` -- and nothing else of its environment."""

import json
import unittest

from websuite.api import container_versions as cv


def inspect(image, env=(), labels=None, name="/app-web-1"):
    return {"Name": name, "Config": {"Image": image, "Env": list(env), "Labels": labels or {}}}


class VersionTests(unittest.TestCase):
    def test_the_tag_is_the_version(self):
        self.assertEqual(cv.versions(inspect("activepieces/activepieces:0.82.0"))["version"], "0.82.0")
        self.assertEqual(cv.image_tag("registry.example:5000/team/app:1.2"), "1.2")  # port is not a tag
        self.assertEqual(cv.image_tag("nginx@sha256:abc"), "")

    def test_latest_falls_back_to_the_label(self):
        info = inspect("n8nio/n8n:latest", labels={"org.opencontainers.image.version": "2.44.5"})
        self.assertEqual(cv.versions(info), {"version": "2.44.5", "version_source": "label", "runtimes": []})
        self.assertEqual(cv.versions(inspect("nginx"))["version"], "")

    def test_runtimes_from_the_image_environment(self):
        env = ["PATH=/usr/bin", "NODE_VERSION=24.14.0", "PHP_VERSION=8.3.12", "YARN_VERSION=1.22"]
        runtimes = cv.versions(inspect("app:1", env))["runtimes"]
        self.assertEqual(runtimes, [{"name": "Node.js", "version": "24.14.0"}, {"name": "PHP", "version": "8.3.12"}])

    def test_secrets_never_leave(self):
        env = ["POSTGRES_PASSWORD=geheim", "AP_JWT_SECRET=noch-geheimer", "NODE_VERSION=22"]
        out = json.dumps(cv.versions(inspect("app:1", env)))
        self.assertNotIn("geheim", out)
        self.assertNotIn("POSTGRES", out)

    def test_by_container_name(self):
        output = json.dumps([inspect("redis:7.4", ["REDIS_VERSION=7.4.1"], name="/ap-redis-1"), "kaputt"])
        self.assertEqual(cv.by_container(output), {"ap-redis-1": {
            "version": "7.4", "version_source": "tag", "runtimes": [{"name": "Redis", "version": "7.4.1"}]}})
        self.assertEqual(cv.by_container("kein json"), {})


if __name__ == "__main__":
    unittest.main()
