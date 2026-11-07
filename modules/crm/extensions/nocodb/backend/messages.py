"""Die Meldungen von crm.nocodb auf Englisch - der deutsche Satz aus `tr("…")` ist der Schlüssel (`core/backend/i18n/`)."""

en = {
    "unbekanntes Feld {field}": "unknown field {field}",
    "Spalte {column} gibt es nicht": "column {column} does not exist",
    "Status {status} gibt es im CRM nicht": "status {status} does not exist in the CRM",
    "NocoDB einrichten darf nur ein Administrator.": "Only an administrator can set up NocoDB.",
    "'mapping' muss ein Objekt sein.": "'mapping' must be an object.",
    "Zuordnung: {problems}": "Mapping: {problems}",
    "Ein Abgleich läuft schon.": "A sync is already running.",
    "Diese NocoDB-Verbindung gibt es nicht.": "This NocoDB connection does not exist.",
    "Diese Tabelle gibt es in der Base nicht - erst „Tabellen aktualisieren“.": "This table does not exist in the base - first “Refresh tables”.",
    "Höchstens alle 5 Minuten.": "At most every 5 minutes.",
    # Pruefungen und Anbindungen
    "MODULSTACK_NOCODB_URL muss mit https:// beginnen.": "MODULSTACK_NOCODB_URL must start with https://.",
    "Erst eine NocoDB-Verbindung wählen.": "Choose a NocoDB connection first.",
    "Erst eine Base wählen.": "Choose a base first.",
    "In den CRM-Einstellungen ist keine Personentabelle gewählt.": "No people table is chosen in the CRM settings.",
    "Die NocoDB-Verbindung hat keinen Token.": "The NocoDB connection has no token.",
    "NocoDB antwortet nicht wie erwartet: {error}": "NocoDB does not answer as expected: {error}",
    # Nummern nach dem ID-Schema (O{KontaktID})
    "{name}: {wanted} ist schon vergeben - bekommt {got}.": "{name}: {wanted} is already taken - gets {got}.",
    "Keine Organisation hat eine KontaktID - erst aus NocoDB übernehmen.": "No organization has a KontaktID - import from NocoDB first.",
    "Die Nummern wurden am {at} schon umgestellt.": "The numbers were already converted on {at}.",
    "Noch einmal nur mit --erneut.": "Run again only with --erneut.",
    "{total} Organisationen: {with_number} mit KontaktID, {without} ohne (zählen dahinter weiter).": "{total} organizations: {with_number} with KontaktID, {without} without (numbered after them).",
    "Neue Nummer: {changed} · unverändert: {unchanged}": "New number: {changed} · unchanged: {unchanged}",
    "{name}: O{wanted} hat schon {holder} - bekommt O{got}.": "{name}: O{wanted} already belongs to {holder} - gets O{got}.",
    "Mitgezogen: {contacts} Kontakte, {activities} Chronik-Einträge": "Carried along: {contacts} contacts, {activities} history entries",
    "Probe - nichts gespeichert.": "Trial run - nothing saved.",
    "Umgestellt.": "Converted.",
    "… und {count} weitere": "… and {count} more",
}
