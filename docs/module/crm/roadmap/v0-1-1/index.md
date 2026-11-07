# CRM 0.1.1 — als Paket installierbar

**Status:** ✅ fertig (17. Oktober 2026). Braucht Core 1.0.

Fachlich ändert sich nichts. Die sieben Routendateien zogen von `src/routes/crm/` nach
`modules/crm/routes/`, `module.json` nennt die npm-Pakete (`lucide-svelte`, `svelte-sonner`).
Damit lässt sich das CRM packen (`npm run pack -- crm`), deinstallieren und wieder
installieren — siehe [Module verwalten](../../../../backend/module-verwalten.md).

Geprüft mit derselben Probe wie [Skript 0.8.1](../../../skript/roadmap/v0-8-1/index.md): vor
dem Skript-Paket abgelehnt („braucht 'scripts'“), danach installiert, die Daten wieder da.
