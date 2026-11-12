/** Die Texte der Erweiterung Agenten über n8n (KI 1.1) - vor allem für den Dialog der Verbindung. */
export const de = {
  'ki.n8n.label': 'Agenten über n8n',
  'ki.n8n.description': 'Im Chat stehen neben den Modellen Agenten: Workflows in n8n mit AI Agent, LiteLLM und lesenden Werkzeugen.',
  'ki.n8n.connection.kind': 'n8n-Agent (KI)',
  'ki.n8n.connection.url': 'Adresse des Webhooks',
  'ki.n8n.connection.urlHint': 'Die Production URL des Webhook-Knotens in n8n. Nur vom Server der WebSuite aus erreichbar machen.',
  'ki.n8n.connection.token': 'Token',
  'ki.n8n.connection.tokenHint': 'In n8n am Webhook „Header Auth“ mit Name Authorization und Wert „Bearer <Token>“.',
  'ki.n8n.connection.description': 'Beschreibung',
  'ki.n8n.connection.groups': 'Gruppen, die den Agenten sehen',
  'ki.n8n.connection.groupsHint': 'Namen mit Komma, * für alle mit dem Recht KI, leer nur Administratoren. Wer den Agenten sieht, sieht alles, was die Zugänge des Workflows in n8n lesen dürfen. Eine umbenannte Gruppe sieht ihn nicht mehr.',
  'ki.n8n.connection.usedBy': 'Unterhaltungen im Chat'
};

export const en: Record<keyof typeof de, string> = {
  'ki.n8n.label': 'Agents via n8n',
  'ki.n8n.description': 'Next to the models, the chat offers agents: workflows in n8n with AI Agent, LiteLLM and read-only tools.',
  'ki.n8n.connection.kind': 'n8n agent (AI)',
  'ki.n8n.connection.url': 'Webhook address',
  'ki.n8n.connection.urlHint': 'The production URL of the webhook node in n8n. Make it reachable only from the WebSuite server.',
  'ki.n8n.connection.token': 'Token',
  'ki.n8n.connection.tokenHint': 'In n8n, use “Header Auth” on the webhook with name Authorization and value “Bearer <token>”.',
  'ki.n8n.connection.description': 'Description',
  'ki.n8n.connection.groups': 'Groups that see the agent',
  'ki.n8n.connection.groupsHint': 'Names separated by commas, * for everyone with the AI right, empty for administrators only. Whoever sees the agent sees everything the workflow’s accounts in n8n may read. A renamed group no longer sees it.',
  'ki.n8n.connection.usedBy': 'Chat conversations'
};
