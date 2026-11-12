# Doku als Webseite

Die öffentliche Doku – **docs.websuite.io** (WebSuite) und **docs.modulstack.app** (der Core, modulstack.app) –
als ein Docker-Image: statische Seiten, gebaut aus genau dem Stand einer Community-Version, ausgeliefert von
Caddy ohne Rechte und nur lesend.

## Betrieb

```bash
docker compose up -d                       # aus diesem Ordner, lauscht auf 127.0.0.1:8096
docker compose pull && docker compose up -d # neue Doku nach einer Community-Version
```

Davor ein Proxy mit HTTPS für beide Namen, etwa Caddy:

```caddy
docs.websuite.io, docs.modulstack.app {
	reverse_proxy 127.0.0.1:8096
}
```

Automatisch aktualisieren: ein Timer oder Cron, der täglich `docker compose pull && docker compose up -d` aufruft.

Einstellungen (Umgebung oder `.env` neben `compose.yaml`): `DOCS_IMAGE` (Vorgabe `…/websuite-io/docs:latest`),
`DOCS_WEBSUITE_HOST`, `DOCS_CORE_HOST`, `DOCS_BIND`, `DOCS_PORT`.

## Woher die Seiten kommen

`npm run release -- community --push` baut das Image aus dem Tag (`Containerfile` hier, Positivliste
`Containerfile.dockerignore`), prüft es mit Trivy und lädt `websuite-io/docs:<version>` und `latest` hoch. Lokal:

```bash
docker build -f products/websuite/docs-site/Containerfile -t websuite-docs .
```

Die Seiten laden nichts von außen (keine Schriften von Google, keine CDNs); die Content-Security-Policy lässt nur
eigene Quellen zu, und keine fremde Seite darf sie einrahmen.
