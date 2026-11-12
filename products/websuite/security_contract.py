"""
Der Sicherheitsvertrag fuer die Module von WebSuite - die Eintraege, die der Core nicht kennt.

Gelesen von `core/backend/platform/test_security_contract.py` (`_product_contract`), zusammen mit
denen des Core. Ein offener Endpunkt eines Moduls steht hier, mit Grund; die Regeln dazu:
`docs/konzept/sicherheit.md`.
"""

#: (Methode, Route) -> warum ohne Anmeldung.
ANONYMOUS = {
    ("GET", "/api/demo/login"): "Demo-Zugaenge fuer die Anmeldeseite - leer ausser auf einer Demo-Instanz (MODULSTACK_DEMO=1) mit eingeschaltetem Schalter; sonst keine Daten",
    ("POST", "/api/kampagnen/hook/{token}"): "Webhook von OpnForm - Token in der Adresse, HMAC",
    ("POST", "/api/tickets/hook/{token}"): "Anfrage aus dem Formular der Webseite - Token in der Adresse, HMAC",
    ("POST", "/api/kpi/insights/alert"): "Warnung aus Frappe Insights (Kanal Webhook) - Geheimnis im Kopf Authorization: Bearer (compare_digest), Bremse je Adresse, Rumpf begrenzt, Werte nur als Text",
    ("POST", "/api/automationen/frappe/hook/{token}/{event}"): "Webhook aus Frappe (automationen.frappe) - Token in der Adresse, Signatur X-Frappe-Webhook-Signature (HMAC-SHA256 des Rumpfs), Bremse je Token, hoechstens 256 KB, nur gewaehlte Ereignisse, Werte nur als Text",
    # Einladungslinks des Kunden-Portals (0.5, Stufe 2) - der Eingeladene hat noch kein Konto.
    ("POST", "/api/kundenportal/register/check"): "Einladungslink pruefen - Geheimnis 256 Bit im Rumpf (nur Hash in der DB), CSRF (Login-CSRF), Bremse, neutrale Antwort",
    ("POST", "/api/kundenportal/register"): "Einladungslink einloesen (Konto anlegen) - Geheimnis im Rumpf, einmal, 14 Tage, widerrufbar, CSRF, Bremse, nie is_staff",
    # Zufriedenheit (Ticket 0.7, tickets.zufriedenheit): der Link aus der Mail - der Empfaenger hat oft kein Konto.
    ("POST", "/api/tickets-zufriedenheit/link/check"): "Bewertungslink pruefen - Geheimnis 256 Bit im Rumpf (nur Hash in der DB), CSRF, Bremse je Adresse, gleiche Antwort fuer unbekannt/abgelaufen/verbraucht; heraus nur Nummer und Betreff",
    ("POST", "/api/tickets-zufriedenheit/link"): "Bewerten ueber den Link - Geheimnis im Rumpf, einmal (Hash danach geleert), 30 Tage, CSRF, Bremse, nur 1-5 und ein Satz; schreibt nur die Bewertung",
}

#: (Methode, Route) -> warum ein Konto ohne Adminrecht und ohne Rechte eine Antwort ausser 401/403 bekommt.
TEAM = {
    ("GET", "/api/demo/info"): "Hinweis in der Kopfzeile (everyone=True) - nur ob Demo-Instanz und wann zurueckgesetzt wird, keine Daten",
    ("POST", "/api/crm/anrufe/calls"): "Fachdaten CRM (gemeinsam) - Leere Kennung",
    ("GET", "/api/crm/frappe/link"): "Link nach Frappe CRM, ohne Schluessel",
    ("POST", "/api/crm/people"): "Fachdaten CRM (gemeinsam) - Eingabe zuerst; Stand ueber states.write (zustaendig nur aus dem Team)",
    ("GET", "/api/crm/nextcloud/organizations/{organization_id}/folder"): "Fachdaten CRM (gemeinsam), Stand nur des gespeicherten Pfads; setzen und anlegen nur Admins - Leere Kennung (404)",
    ("GET", "/api/crm/lead-aliases/{lead_id}"): "Alte Lead-Kennung (LeadAlias, CRM 0.9) - Leere Kennung (404); nur zu einer sichtbaren Organisation (base_queryset)",
    # Dubletten (CRM 0.8): Fachdaten des CRM - nur sichtbare Organisationen (base_queryset), schreiben nur mit Schreibrecht
    ("GET", "/api/crm/duplicates"): "Fachdaten CRM - Paare nur aus sichtbaren Organisationen (base_queryset wie /api/db)",
    ("POST", "/api/crm/duplicates/check"): "Hinweis beim Anlegen - Treffer nur aus sichtbaren Organisationen",
    ("POST", "/api/crm/duplicates/dismiss"): "Eingabe zuerst; beide Organisationen sichtbar und aenderbar (404)",
    ("POST", "/api/crm/merge/preview"): "Eingabe zuerst; alle Organisationen sichtbar und aenderbar (404), schreibt nichts",
    ("POST", "/api/crm/merge"): "Eingabe zuerst; confirm, immer frisch angemeldet, nur Sitzung; alle sichtbar und aenderbar (404), jede mitziehende Zeile geprueft (merge.plan), Bremse",
    ("GET", "/api/crm/organizations/{organization_id}/resolve"): "Leere Kennung (404); alte Kennung nur zu einer sichtbaren Organisation",
    ("GET", "/api/crm/settings"): "Kundenkartei gemeinsam oder getrennt - nur der Schalter; aendern (PUT) nur Admins",
    ("GET", "/api/crm/organizations/{organization_id}/states"): "Stand je Unternehmen - nur sichtbare Organisation (404) und Unternehmen des Kontos, wie crm_organizations ueber /api/db",
    ("PUT", "/api/crm/organizations/{organization_id}/states/{company_id}"): "Stand je Unternehmen setzen - sichtbare Organisation, Unternehmen des Kontos (check_company, 404), Werte geprueft wie /api/db",
    # Gespraeche (crm.gespraeche): Fachdaten des CRM - nur an sichtbaren Organisationen und je Unternehmen
    # (conversations.visible), sonst 404; Dateien mit nosniff, sandbox, Content-Disposition.
    # Tickets per Mail (tickets.mail): der Mail-Stand eines Tickets - nur ein sichtbares (404 wie /api/db).
    ("GET", "/api/tickets/mail/tickets/{ticket_id}"): "Leere Kennung (404); nur ein Ticket, das das Konto sieht (visible_tickets); nur Adresse und Stand der letzten Antwort",
    ("GET", "/api/crm/gespraeche/options"): "Arten und Grenze der Gespraeche; mit Organisation nur einer sichtbaren (404)",
    ("GET", "/api/crm/gespraeche/conversations"): "Fachdaten CRM - nur Gespraeche sichtbarer Organisationen und Unternehmen",
    ("POST", "/api/crm/gespraeche/conversations"): "Fachdaten CRM - sichtbare Organisation (404), Werte geprueft",
    ("GET", "/api/crm/gespraeche/conversations/{conversation_id}"): "Fachdaten CRM - Leere Kennung (404)",
    ("PUT", "/api/crm/gespraeche/conversations/{conversation_id}"): "Fachdaten CRM - Leere Kennung (404)",
    ("DELETE", "/api/crm/gespraeche/conversations/{conversation_id}"): "Fachdaten CRM - Leere Kennung (404); loeschen nur Ersteller oder Admin",
    ("POST", "/api/crm/gespraeche/conversations/{conversation_id}/files"): "Fachdaten CRM - Leere Kennung (404); Typ am Inhalt, Grenze vor dem Lesen",
    ("GET", "/api/crm/gespraeche/files/{file_id}"): "Datei am Gespraech - Leere Kennung (404); nosniff, sandbox",
    ("GET", "/api/crm/gespraeche/files/{file_id}/text"): "Text eines Transkripts - Leere Kennung (404)",
    ("DELETE", "/api/crm/gespraeche/files/{file_id}"): "Datei am Gespraech - Leere Kennung (404); loeschen nur Ersteller oder Admin",
    ("GET", "/api/crm/gespraeche/templates"): "Vorlagen fuer Notizen - fuer alle und der sichtbaren Unternehmen; verwalten nur Admins",
    ("POST", "/api/crm/gespraeche/templates/{template_id}/render"): "Vorlage mit Werten einer sichtbaren Organisation - Leere Kennung (404)",
    ("GET", "/api/dashboard/zitat/heute"): "Zitat des Tages",
    ("GET", "/api/dashboard/calendar/calendars"): "Namen der Kalender fuer die Auswahl - ohne Adminrecht nur die freigegebenen, nur lesen",
    ("GET", "/api/dashboard/calendar/events"): "Eingabe zuerst; ohne Adminrecht nur freigegebene Kalender, nur die der Server selbst gelistet hat - nur lesen",
    ("GET", "/api/dashboard/nextcloud/boards"): "Namen der Deck-Boards fuer die Auswahl - ohne Adminrecht nur die freigegebenen, nur lesen",
    ("GET", "/api/dashboard/nextcloud/cards"): "Eingabe zuerst; ohne Adminrecht nur freigegebene Boards, nur lesen, Adresse nie vom Aufrufer",
    ("GET", "/api/dashboard/web/monitor"): "Erreichbarkeit eigener Dienste - nur ins Internet (public_only), internes Netz nur fuer Admins",
    ("GET", "/api/dashboard/web/rss"): "Eigene Feeds - nur ins Internet (public_only), Groesse begrenzt, ohne Entities",
    ("GET", "/api/dashboard/web/weather"): "Eingabe zuerst; Wetter nur von Open-Meteo",
    ("GET", "/api/dashboard/zahlen/kinds"): "Arten nur der Module, die das Konto erreicht (module_usable); Core-Ereignisse nur Admins",
    ("GET", "/api/dashboard/zahlen/series"): "Nur zaehlen, nie nach Personen; Art nur aus erreichbaren Modulen (sonst 404), nur gesehene Unternehmen",
    ("GET", "/api/dashboard/zahlen/activity"): "Nur die eigenen Ereignisse (actor = Konto), nur Titel/Name, nur erreichbare Module",
    ("GET", "/api/desktop/footer"): "Fusszeile lesen; aendern nur Admin",
    ("GET", "/api/desktop/windows"): "Eigene Fenster des Kontos (ModuleSettings der eigenen Zeile)",
    ("PUT", "/api/desktop/windows"): "Eigene Fenster des Kontos - href nur Pfad der App, url nur http(s), Groesse begrenzt",
    ("POST", "/api/desktop/frame"): "Laesst sich eine Seite einbetten? Nur Kopfzeilen, nur ins Internet (public_only), nur Sitzung, Bremse; Antwort nur ein Urteil",
    ("GET", "/api/ki/status"): "Ob der Chat fuer das Konto geht (Recht, Verbindung) - ohne Daten, fuer den Knopf",
    ("GET", "/api/kundenportal/accounts"): "Eingabe zuerst, dann require_admin",
    ("DELETE", "/api/kundenportal/accounts/{user_id}"): "Eingabe zuerst, dann require_admin",
    ("PUT", "/api/kundenportal/accounts/{user_id}"): "Eingabe zuerst, dann require_admin",
    ("POST", "/api/kundenportal/accounts/{user_id}/invite"): "Eingabe zuerst, dann require_admin",
    ("POST", "/api/kundenportal/accounts/{user_id}/password"): "Eingabe zuerst, dann require_admin",
    ("POST", "/api/kundenportal/accounts/{user_id}/link"): "Eingabe zuerst, dann require_admin",
    ("DELETE", "/api/kundenportal/accounts/{user_id}/link"): "Eingabe zuerst, dann require_admin",
    ("DELETE", "/api/kundenportal/accounts/{user_id}/two-factor"): "Eingabe zuerst, dann require_admin und frische Anmeldung",
    ("POST", "/api/kundenportal/preview"): "Kundenansicht fuers Team (wer das CRM sieht) - nur lesen, nur Sitzung, protokolliert",
    ("DELETE", "/api/kundenportal/preview"): "Kundenansicht der eigenen Sitzung beenden",
    # Ansprechpartner im Portal je Organisation (0.5): pflegt, wer im CRM schreiben darf (`contact.may_edit`).
    ("GET", "/api/kundenportal/contact/organizations/{organization_id}"): "Fachdaten CRM (gemeinsam), wer das CRM sieht - Leere Kennung (404)",
    ("PUT", "/api/kundenportal/contact/organizations/{organization_id}"): "Schreibrecht im CRM, Eingaben geprueft (contact.clean) - Leere Kennung (404)",
    ("DELETE", "/api/kundenportal/contact/organizations/{organization_id}"): "Schreibrecht im CRM - Leere Kennung (404)",
    ("GET", "/api/kundenportal/contact/photo/{user_id}"): "Profilbild eines Kontos des Teams fuer die Vorschau der Karte, wer das CRM sieht - Bild mit sandbox, Leere Kennung (404)",
    ("GET", "/api/libreworkspace-icons/{app_id}"): "Symbole der App-Kacheln (everyone=True)",
    ("GET", "/api/media/file"): "eigene Aufnahmen - Eingabe zuerst",
    ("GET", "/api/scripts/overview"): "Lernstand je Skript fuer die Liste - nur sichtbare Skripte (`sharing.condition`), nur eigener Lernstand",
    ("GET", "/api/scripts/storage"): "Platz der eigenen Aufnahmen (nur user=Konto), ohne Inhalte",
    ("POST", "/api/scripts/storage/cleanup"): "Eingabe zuerst; loescht nur eigene Aufnahmen (user=Konto)",
    ("POST", "/api/media/remove"): "eigene Aufnahmen",
    ("POST", "/api/media/upload"): "eigene Aufnahmen - Eingabe zuerst",
    ("POST", "/api/portal/tickets/{ticket_id}/attachments"): "Eingabe zuerst, dann nur Portal-Konten",
    ("POST", "/api/portal/documents"): "Eingabe zuerst (Datei), dann nur Portal-Konten mit Upload-Erlaubnis des Unternehmens",
    ("GET", "/api/kundenportal-dokumente/organizations/{organization_id}"): "Fachdaten CRM (gemeinsam), wer das CRM sieht - Leere Kennung (404), nur Organisationen des eigenen Unternehmens",
    ("POST", "/api/kundenportal-dokumente/organizations/{organization_id}"): "Eingabe zuerst (Datei), dann Schreibrecht im CRM, nur Organisationen des eigenen Unternehmens",
    ("DELETE", "/api/kundenportal-dokumente/documents/{document_id}"): "Schreibrecht im CRM - Leere Kennung (404), nur Dokumente sichtbarer Unternehmen",
    ("GET", "/api/kundenportal-dokumente/documents/{document_id}/file"): "wer das CRM sieht - Leere Kennung (404), Datei mit nosniff und sandbox",
    ("GET", "/api/kundenportal-dokumente/settings"): "ob Kunden hochladen duerfen, wer das CRM sieht - aendern nur Admins",
    # Bausteine im Portal (kundenportal.bausteine): freigeben wie aendern - der Baustein ueber base_queryset wie /api/db.
    ("GET", "/api/kundenportal-bausteine/assets/{asset_id}"): "Fachdaten Projekte - Leere Kennung (404); nur Bausteine, die das Konto sieht (base_queryset wie /api/db)",
    ("PUT", "/api/kundenportal-bausteine/assets/{asset_id}"): "Fachdaten Projekte - Leere Kennung (404); freigeben nur mit Schreibrecht am Baustein (base_queryset write)",
    ("DELETE", "/api/kundenportal-bausteine/assets/{asset_id}"): "Fachdaten Projekte - Leere Kennung (404); Freigabe beenden nur mit Schreibrecht am Baustein (base_queryset write)",
    ("GET", "/api/kundenportal-bausteine/states"): "Fachdaten Projekte - Stand der Freigaben nur fuer Bausteine, die das Konto sieht (team_visible, base_queryset wie /api/db); sonst leer",
    ("POST", "/api/portal/bausteine/{asset_id}/files"): "Eingabe zuerst (Datei, upload_limit), dann nur Portal-Konten mit Schreibrecht und Freigabe",
    ("POST", "/api/portal/accounts/{user_id}/invite"): "Eingabe zuerst (Zahl), dann nur Portal-Admins und Verwalter der eigenen Organisation",
    ("PUT", "/api/portal/accounts/{user_id}"): "Eingabe zuerst (Zahl), dann nur Portal-Admins und Verwalter der eigenen Organisation",
    ("DELETE", "/api/portal/accounts/{user_id}"): "Eingabe zuerst (Zahl), dann nur Portal-Admins und Verwalter der eigenen Organisation",
    ("DELETE", "/api/portal/profile/activity/{login_id}"): "Eingabe zuerst (Zahl), dann nur der eigene Portal-Zugang und nur eigene Sitzungen, frisch angemeldet",
    ("GET", "/api/store/catalog"): "Katalog lesen; neu holen und installieren nur Admin",
    ("DELETE", "/api/tickets/attachments/{attachment_id}"): "Fachdaten Tickets - Leere Kennung",
    ("GET", "/api/tickets/attachments/{attachment_id}"): "Fachdaten Tickets - Leere Kennung",
    ("GET", "/api/tickets/deck/board"): "Eingabe zuerst, dann require_admin",
    ("GET", "/api/tickets/helpdesk/customers"): "Eingabe zuerst, dann require_admin",
    ("GET", "/api/tickets/helpdesk/link"): "Link in den Helpdesk, ohne Schluessel - nur zu Tickets, die das Konto sieht (team_ticket)",
    ("GET", "/api/tickets/sla"): "Fristen je Prioritaet fuer die Ampel - keine Fachdaten, eigene Fristen nur der sichtbaren Unternehmen, aendern nur Admins",
    ("GET", "/api/tickets-ki/drafts/{ticket_id}"): "Fachdaten Tickets (Entwurf der KI, wer die Tickets sieht) - Leere Kennung (404)",
    ("POST", "/api/tickets-ki/drafts/{ticket_id}/accept"): "Fachdaten Tickets - Leere Kennung (404)",
    ("POST", "/api/tickets-ki/drafts/{ticket_id}/discard"): "Fachdaten Tickets - Leere Kennung (404)",
    ("GET", "/api/tickets/{ticket_id}/attachments"): "Fachdaten Tickets - Leere Kennung",
    ("POST", "/api/tickets/{ticket_id}/attachments"): "Fachdaten Tickets - Eingabe zuerst",
    ("POST", "/api/tickets/{ticket_id}/comments"): "Fachdaten Tickets - Leere Kennung",
    # Ticket 0.6: Textbausteine, Kategorien, Benachrichtigungen, Zusammenfuehren.
    ("GET", "/api/tickets/{ticket_id}/templates"): "Fachdaten Tickets - Leere Kennung (404); nur Bausteine des Unternehmens des Tickets",
    ("POST", "/api/tickets/{ticket_id}/templates/{template_id}/render"): "Fachdaten Tickets - Leere Kennung (404); schreibt nichts",
    ("GET", "/api/tickets/routing"): "Kategorien und Warteschlangen fuer Liste und Ticket - keine Fachdaten, nur sichtbare Unternehmen, nie Portal; aendern nur Admins",
    ("GET", "/api/tickets/notifications"): "Eigene Einstellung der Glocke - nur das eigene Konto",
    ("PUT", "/api/tickets/notifications"): "Eigene Einstellung der Glocke - nur das eigene Konto, nie Portal",
    ("GET", "/api/tickets/resolve/{value}"): "Alte Nummer nach dem Zusammenfuehren - Leere Kennung (404); nur zu einem sichtbaren Ticket",
    ("POST", "/api/tickets/merge/preview"): "Eingabe zuerst (404 ohne Tickets); beide Tickets sichtbar und schreibbar, Sitzung",
    ("POST", "/api/tickets/merge"): "Eingabe zuerst (ohne confirm 400); dann frisch angemeldet, beide Tickets schreibbar, Sitzung, Bremse",
    # Ticket 0.7: Aufteilen (wie Zusammenfuehren, ohne frische Anmeldung) und eigene Textbausteine.
    ("POST", "/api/tickets/split/preview"): "Eingabe zuerst (404 ohne Ticket); Ticket sichtbar und schreibbar, Organisation im CRM sichtbar, Sitzung, schreibt nichts",
    ("POST", "/api/tickets/split"): "Eingabe zuerst (404 ohne Ticket); Ticket sichtbar und schreibbar, nur Kommentare dieses Tickets, Sitzung, Bremse",
    ("GET", "/api/tickets/templates/mine"): "Eigene Textbausteine - nur das eigene Konto, nie Portal",
    ("PUT", "/api/tickets/templates/mine"): "Eigene Textbausteine - nur das eigene Konto, nie Portal, geprueft wie die des Unternehmens",
    ("POST", "/api/tickets-zufriedenheit/link/check"): "wie in ANONYMOUS - der Link braucht keine Anmeldung",
    ("POST", "/api/tickets-zufriedenheit/link"): "wie in ANONYMOUS - der Link braucht keine Anmeldung",
    ("GET", "/api/webseiten/plugin.zip"): "festes Plugin aus dem Repository",
    ("GET", "/api/webseiten/probe"): "WordPress erkennen - public_only, keine internen Ziele",
    ("POST", "/api/webseiten/{website_id}/check"): "Fachdaten Webseiten - Leere Kennung",
    # Projekte 0.8: Kommentare an Aufgaben und Vorlagen - Zeilen über base_queryset wie /api/db (Unternehmen, Papierkorb).
    ("POST", "/api/projekte/tasks/{task_id}/comments"): "Fachdaten Projekte - Leere Kennung (404); nur Aufgaben sichtbarer Unternehmen, nur das Team",
    ("DELETE", "/api/projekte/comments/{comment_id}"): "Fachdaten Projekte - Leere Kennung (404); nur eigene Kommentare, Administratoren alle",
    ("POST", "/api/projekte/projects/{project_id}/template"): "Fachdaten Projekte - Leere Kennung (404); Vorlage nur aus dem Unternehmen des Projekts",
    ("POST", "/api/projekte/projects/{project_id}/save-template"): "Fachdaten Projekte - Leere Kennung (404); Vorlage im Unternehmen des Projekts",
    # Projekt 0.9: Anhänge an Aufgaben und Meldungen je Konto.
    ("GET", "/api/projekte/tasks/{task_id}/attachments"): "Fachdaten Projekte - Leere Kennung (404); nur Aufgaben sichtbarer Unternehmen (base_queryset)",
    ("POST", "/api/projekte/tasks/{task_id}/attachments"): "Eingabe zuerst (Datei, upload_limit), dann Schreibrecht an der Aufgabe (base_queryset write) - Typ am Inhalt",
    ("GET", "/api/projekte/attachments/{attachment_id}"): "Fachdaten Projekte - Leere Kennung (404); Anhang nur über base_queryset, Datei mit nosniff und sandbox",
    ("PATCH", "/api/projekte/attachments/{attachment_id}"): "Fachdaten Projekte - Leere Kennung (404); Schreibrecht an der Aufgabe, nur der Schalter fürs Portal",
    ("DELETE", "/api/projekte/attachments/{attachment_id}"): "Fachdaten Projekte - Leere Kennung (404); Schreibrecht an der Aufgabe, nur wer hochlud oder ein Administrator",
    ("GET", "/api/projekte/notifications"): "eigene Einstellung der Glocke (Zeile je Konto), nie Portal-Konten",
    ("PUT", "/api/projekte/notifications"): "eigene Einstellung der Glocke (Zeile je Konto), nie Portal-Konten",
    # Bausteine (projekte.bausteine): Fachdaten der Projekte - je Unternehmen ueber base_queryset wie /api/db.
    ("GET", "/api/projekte/bausteine/organizations/{organization_id}"): "Fachdaten Projekte - Leere Kennung (404); nur sichtbare Organisation, Arten und Bausteine der sichtbaren Unternehmen",
    ("GET", "/api/projekte/projects/{project_id}/folder"): "Fachdaten Projekte - Leere Kennung (404); nur sichtbare Projekte (base_queryset), Ordner nur bei sichtbarer Organisation, ohne Netz",
    ("GET", "/api/projekte/deck/projects/{project_id}"): "Fachdaten Projekte - Leere Kennung (404); nur sichtbare Projekte (base_queryset), nur das gespeicherte Board; wählen nur Admins",
    ("GET", "/api/projekte/bausteine/projects/{project_id}"): "Fachdaten Projekte - Leere Kennung (404); nur sichtbare Projekte (base_queryset)",
    ("GET", "/api/projekte/bausteine/assets/{asset_id}/files"): "Fachdaten Projekte - Leere Kennung (404); nur Bausteine sichtbarer Unternehmen",
    ("POST", "/api/projekte/bausteine/assets/{asset_id}/files"): "Eingabe zuerst (Datei, upload_limit), dann Schreibrecht am Baustein (base_queryset write) - Typ am Inhalt",
    ("GET", "/api/projekte/bausteine/files/{file_id}"): "Datei an einem Baustein - Leere Kennung (404); nosniff, sandbox",
    ("DELETE", "/api/projekte/bausteine/files/{file_id}"): "Datei an einem Baustein - Leere Kennung (404); Schreibrecht am Baustein, nur wer hochlud oder ein Administrator",
    # Learn 0.1 (modules/learn/backend/api.py, access.py): jede Antwort ueber access.py - sichtbar = eigener Kurs oder
    # Freigabe (core.Share), Entwuerfe nur fuer Bearbeitende; unsichtbar und nur lesbar beim Schreiben = 404.
    ("GET", "/api/learn/academies"): "nur sichtbare Akademien und Kurse (access.courses_visible) - ohne Freigabe leer",
    ("GET", "/api/learn/courses/{course_id}/tree"): "Leere Kennung (404); nur sichtbare Kurse, Entwuerfe nur fuer Bearbeitende",
    ("POST", "/api/learn/academies"): "Eingabe zuerst; Recht learn.author (require_right)",
    ("PATCH", "/api/learn/academies/{academy_id}"): "Eingabe zuerst; Recht learn.author (require_right)",
    ("POST", "/api/learn/courses"): "Eingabe zuerst; Recht learn.author (require_right)",
    ("PATCH", "/api/learn/courses/{course_id}"): "Eingabe zuerst; nur bearbeitbare Kurse (access.courses_editable), sonst 404",
    ("DELETE", "/api/learn/courses/{course_id}"): "Leere Kennung (404); nur sichtbare Kurse, loeschen nur der Besitzer (403)",
    ("POST", "/api/learn/courses/{course_id}/move"): "Eingabe zuerst; learn.author und bearbeitbarer Kurs",
    ("POST", "/api/learn/modules"): "Eingabe zuerst; nur in bearbeitbaren Kursen, sonst 404",
    ("PATCH", "/api/learn/modules/{module_id}"): "Eingabe zuerst; nur in bearbeitbaren Kursen, sonst 404",
    ("DELETE", "/api/learn/modules/{module_id}"): "Leere Kennung (404); nur in bearbeitbaren Kursen",
    ("POST", "/api/learn/modules/{module_id}/move"): "Eingabe zuerst; nur in bearbeitbaren Kursen, sonst 404",
    ("POST", "/api/learn/lessons"): "Eingabe zuerst; nur in bearbeitbaren Kursen, sonst 404",
    ("PATCH", "/api/learn/lessons/{lesson_id}"): "Eingabe zuerst; nur in bearbeitbaren Kursen (access.lessons_editable), sonst 404",
    ("DELETE", "/api/learn/lessons/{lesson_id}"): "Leere Kennung (404); nur in bearbeitbaren Kursen",
    ("POST", "/api/learn/lessons/{lesson_id}/move"): "Eingabe zuerst; nur in bearbeitbaren Kursen, Ziel im selben Kurs",
    ("GET", "/api/learn/lessons/{lesson_id}"): "Leere Kennung (404); nur sichtbare Lektionen (access.lessons_visible) - Entwuerfe nur fuer Bearbeitende",
    ("PUT", "/api/learn/lessons/{lesson_id}/content"): "Eingabe zuerst; nur bearbeitbare Lektionen, sonst 404; blockdoc.validate und media.sync",
    ("PUT", "/api/learn/lessons/{lesson_id}/progress"): "Leere Kennung (404); nur sichtbare Lektionen, eigener Fortschritt",
    ("DELETE", "/api/learn/lessons/{lesson_id}/progress"): "Leere Kennung (404); nur sichtbare Lektionen, eigener Fortschritt",
}

#: Muss in SESSION_ONLY stehen - die Verwaltung des Servers (Libre Workspace, als root), das Kunden-Portal.
MUST_NEED_SESSION = ("/api/libreworkspace",
                     # Zusammenfuehren im CRM (0.8) - endgueltig: Sitzung, nie Schluessel, immer frisch.
                     "/api/crm/merge",
                     # Zusammenfuehren der Tickets (0.6) - endgueltig: Sitzung, nie Schluessel, immer frisch.
                     "/api/tickets/merge",
                     # Aufteilen der Tickets (0.7) - nur aus der Oberflaeche: Sitzung, nie Schluessel.
                     "/api/tickets/split",
                     # Formulare der Webseite (Ticket 1.0): ihre Adresse ist ein Eingang ohne Anmeldung.
                     "/api/tickets/webforms",
                     # Gesundheit (Server 0.1.3): Logs und Bericht einer App - Sitzung, nie Schlüssel.
                     "/api/libreworkspace/health",
                     # Der Chat der KI: jede Frage geht an einen fremden Dienst (Sitzung, nie Schlüssel).
                     "/api/ki",
                     # Die KI im Kunden-Portal (KI 0.3): Fragen der Kunden, Einstellungen, Entwürfe am Ticket.
                     "/api/portal/ki", "/api/kundenportal-ki", "/api/tickets-ki",
                     # Der KI-Coach der Skripte (scripts.coach, Skript 1.0): der Wortvergleich geht an die KI.
                     "/api/scripts-coach",
                     # Zugänge, Anmeldelinks und die Kundenansicht des Kunden-Portals (Sitzung, nie Schlüssel).
                     "/api/kundenportal",
                     # Zugänge verwalten im Portal (Kunden-Portal 0.5) - nur mit Sitzung.
                     "/api/portal/accounts",
                     # Das eigene Konto im Portal (Kunden-Portal 0.6): E-Mail ändern, Sitzungen beenden - nur mit Sitzung.
                     "/api/portal/profile",
                     # Dokumente fuers Team an der Organisation (Kunden-Portal 1.0) - nur mit Sitzung.
                     "/api/kundenportal-dokumente",
                     # Company in ERPNext je Unternehmen (Buchhaltung 0.1.1) - zuordnen, anlegen: Sitzung, frisch.
                     "/api/erpnext/companies",
                     # Abrufe nach aussen (Dienste, Feeds) - ein Schlüssel lässt den Server nichts abrufen.
                     "/api/dashboard/web",
                     # Einstellungen der Gespraeche (Ablage, Groessengrenze) - nur Admins, Sitzung.
                     "/api/crm/gespraeche/einstellungen",
                     # Nextcloud-Ordner der Organisationen - Ordner in der Nextcloud des Teams.
                     "/api/crm/nextcloud",
                     # Deck-Boards der Projekte - Boards in der Nextcloud des Teams.
                     "/api/projekte/deck",
                     # Modul Frappe: Stand der Instanz mit dem Schluessel der Verbindung - Sitzung, nie Schluessel.
                     "/api/frappe",
                     # Automationen aus Frappe: legt drueben Webhooks mit unserem Geheimnis an - Sitzung, nie Schluessel.
                     "/api/automationen/frappe",
                     # Frappe Insights: Freigabe der Diagramme und Geheimnis des Webhooks - Sitzung, nie Schluessel.
                     "/api/kpi/insights/settings",
                     # Tickets mit Deck und Helpdesk: Einstellungen mit dem Zugang der Verbindung - Sitzung, nie Schluessel.
                     "/api/tickets/deck", "/api/tickets/helpdesk",
                     # Mail (0.1): Postfaecher, Mails, Antworten nach aussen - Sitzung, nie Schluessel.
                     "/api/mail",
                     # Mails im CRM und Tickets per Mail (Mail 0.1) - Mails lesen, Postfaecher waehlen: Sitzung.
                     "/api/crm/mail", "/api/tickets/mail")

#: Quelldatei eines Moduls -> warum sie Dateien ohne das Recht „Daten exportieren“ (`core.export`)
#: ausliefert: Einzeldateien bei der Arbeit, keine Massen-Exporte. Alle anderen nutzen `require_export`.
DOWNLOADS = {
    "modules/kundenportal/extensions/rechnungen/backend/api.py": "eine Rechnung als PDF im Portal - Einzeldatei",
    "modules/kundenportal/extensions/dokumente/backend/api.py": "ein freigegebenes Dokument im Portal oder fuers Team an der Organisation - Einzeldatei, nosniff, sandbox",
    "modules/kundenportal/extensions/dokumente/backend/nextcloud.py": "eine Datei aus dem freigegebenen Nextcloud-Ordner der Organisation im Portal - nur, was in der Liste des Ordners steht, Einzeldatei, nosniff, sandbox",
    "modules/kundenportal/backend/export.py": "eigene Daten des Portal-Zugangs als ZIP (DSGVO Art. 15/20) - nur was der Zugang sieht oder selbst hochlud, frisch angemeldet, 3 je Stunde, protokolliert",
    "modules/kundenportal/backend/contact.py": "Foto des Ansprechpartners im Portal (Profilbild, PNG/JPEG/WebP mit sandbox) - Einzeldatei",
    "modules/erpnext/backend/api.py": "eine Rechnung als PDF - Recht erpnext.invoices",
    "modules/crm/extensions/gespraeche/backend/files.py": "Transkript oder Aufnahme eines Gespraechs (sichtbare Organisation, nosniff, sandbox) - Einzeldatei",
    "modules/scripts/backend/media.py": "eigene Aufnahme oder Word-Datei einer Skriptversion - Einzeldatei",
    "modules/webseiten/backend/api.py": "das WordPress-Plugin - Software, keine Daten",
    "modules/libreworkspace/backend/backups.py": "eine Datei aus der Server-Sicherung - nur Admin, frisch angemeldet, protokolliert",
    "modules/libreworkspace/backend/health_api.py": "Bericht zur Prüfung einer App (Markdown, geschwärzt) - nur Admin, frisch angemeldet",
    "modules/libreworkspace/server/websuite/api/views_backup.py": "laeuft auf dem Libre-Workspace-Server selbst, nur dessen Admin",
    "modules/libreworkspace/server/websuite/api/views_app_icon.py": "Symbole der App-Kacheln, auf dem Libre-Workspace-Server",
}
