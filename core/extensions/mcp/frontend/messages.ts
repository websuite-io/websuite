/** Die Texte der Erweiterung MCP des Core (`core.mcp`): Einstellungen → Schnittstellen. */
export const de = {
  'core.mcp.title': 'MCP für Claude',
  'core.mcp.description': 'Damit Claude deine Skripte und das CRM lesen und bearbeiten kann – z. B. „Leg aus diesem Text ein Skript an“ oder „Trag den Anruf bei Acme ein“.',
  'core.mcp.address': 'MCP-Adresse',
  'core.mcp.claudeAi.before': 'Einstellungen → Connectors →',
  'core.mcp.claudeAi.addConnector': 'Eigenen Connector hinzufügen',
  'core.mcp.claudeAi.after': '→ Adresse einfügen.',
  'core.mcp.unreachable.title': 'Von claude.ai aus nicht erreichbar',
  'core.mcp.unreachable.text': 'Braucht eine öffentliche HTTPS-Adresse, also eine eigene Domain für {brand} – eingetragen beim Einrichten des Servers.',
  'core.mcp.unreachable.container.before': 'Braucht eine öffentliche HTTPS-Adresse in',
  'core.mcp.unreachable.container.after': ' (Datei .env des Containers).',
  'core.mcp.claudeCode.text': 'Schlüssel anlegen (unten), dann im Terminal:',
  'core.mcp.connected.title': 'Verbundene Dienste',
  'core.mcp.connected.meta': 'verbunden {created} · zuletzt benutzt {used}',
  'core.mcp.disconnect.title': '{name} trennen',
  'core.mcp.disconnect.text': 'Der Dienst verliert sofort den Zugriff. Er kann sich danach neu verbinden, wenn du es wieder erlaubst.',
  'core.mcp.disconnect.action': 'Trennen'
};

export const en: Record<keyof typeof de, string> = {
  'core.mcp.title': 'MCP for Claude',
  'core.mcp.description': 'So Claude can read and edit your scripts and the CRM – e.g. “Create a script from this text” or “Log the call with Acme”.',
  'core.mcp.address': 'MCP address',
  'core.mcp.claudeAi.before': 'Settings → Connectors →',
  'core.mcp.claudeAi.addConnector': 'Add custom connector',
  'core.mcp.claudeAi.after': '→ paste the address.',
  'core.mcp.unreachable.title': 'Not reachable from claude.ai',
  'core.mcp.unreachable.text': 'Needs a public HTTPS address, i.e. a domain of its own for {brand} – entered when the server is set up.',
  'core.mcp.unreachable.container.before': 'Needs a public HTTPS address in',
  'core.mcp.unreachable.container.after': ' (the container’s .env file).',
  'core.mcp.claudeCode.text': 'Create a key (below), then in the terminal:',
  'core.mcp.connected.title': 'Connected services',
  'core.mcp.connected.meta': 'connected {created} · last used {used}',
  'core.mcp.disconnect.title': 'Disconnect {name}',
  'core.mcp.disconnect.text': 'The service loses access immediately. It can reconnect later if you allow it again.',
  'core.mcp.disconnect.action': 'Disconnect'
};
