"""Die Meldungen der Leistungen auf Englisch - der deutsche Satz aus `tr("…")` ist der Schlüssel (`core/backend/i18n/`)."""

en = {
    "{name} ist kein Betrag.": "{name} is not an amount.",
    "{name} {value} gibt es nicht.": "{name} {value} does not exist.",
    "Der Preis": "The price",
    "Zahlungsart": "Billing",
    "Status": "Status",
    "Zahlstatus": "Payment status",
    "Keine freie Produktnummer gefunden.": "No free product number found.",
    "Der Kontakt gehört zu einer anderen Organisation als die Leistung.": "The contact belongs to a different organization than the service.",
    "Das Ende liegt vor dem Start.": "The end is before the start.",
    "Vorlagen brauchen eine Adresse mit https://.": "Templates need an address starting with https://.",
    "Die Rechnungen sind keine Liste von Rechnungsnummern.": "The invoices are not a list of invoice numbers.",
    "{value} ist keine Rechnungsnummer.": "{value} is not an invoice number.",
    "Höchstens {count} Rechnungen je Leistung.": "At most {count} invoices per service.",
    "{value} ist keine Projekt-Kennung.": "{value} is not a project id.",
    'Diese Organisation gehört zu einem anderen Unternehmen.': 'This organization belongs to a different company.',
    'Das Unternehmen lässt sich nicht ändern.': 'The company cannot be changed.',
}

en.update({
    "{products} Produkte, {count} Leistungen": "{products} products, {count} services",
})
