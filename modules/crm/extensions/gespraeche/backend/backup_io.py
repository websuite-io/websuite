"""
Was die Gespraeche zur Sicherung beitragen: Gespraeche, Dateien, Vorlagen.

- **Export:** alle Zeilen der Unternehmen des Kontos (der Core grenzt ein, `company_filter`). Lokale
  Dateien kommen mit (`files`), Dateien in Nextcloud nur als Verweis (Pfad, Verbindung) - sie liegen
  im Kundenordner und werden dort gesichert.
- **Einlesen** nur, was fehlt; eine vorhandene Zeile bleibt. Ein Gespraech nur mit einer Organisation,
  die es gibt und die zu seinem Unternehmen passen darf (`organization_fits_company`); Kontakte und
  Teilnehmer, die es nicht gibt, fallen weg; ein Link, der kein http(s) ist, auch. Lokale Dateien nur mit
  ihrem Inhalt, der Typ kommt wieder aus dem Inhalt (`files.detect`). Vorlagen „fuer alle“ bleiben es,
  wenn das Konto zu allen Unternehmen gehoert. Die Tabellen sind nur lesbar - ohne Adminrecht spielt der
  Core sie gar nicht erst ein (`platform/backup.restorable`). „Alles ersetzen“ loescht nichts.
"""

from __future__ import annotations

import io

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.db.models import Count, Sum

from core.backend.database import companies
from core.backend.database.errors import DataRuleError
from core.backend.platform.backup import as_int, as_time, as_uuid
from modules.crm.public import Activity, Contact, Organization, organization_fits_company

from . import conversations, files, options
from .models import Conversation, ConversationFile, ConversationTemplate


class ConversationBackup:
    module = "crm.gespraeche"
    #: Nach dem CRM (Organisationen, Chronik) und dem Nextcloud-Ordner.
    order = 36

    def tables(self):
        return ("crm_gespraeche", "crm_gespraeche_files", "crm_gespraeche_templates")

    def files(self, user):
        for record in ConversationFile.objects.filter(storage=ConversationFile.LOCAL).exclude(file="").iterator():
            yield record.file.name, record.file

    def file_stats(self, user):
        stats = ConversationFile.objects.filter(storage=ConversationFile.LOCAL).aggregate(count=Count("id"),
                                                                                          bytes=Sum("size"))
        return stats["count"] or 0, stats["bytes"] or 0

    def clear(self, user):
        """Absichtlich leer - siehe oben."""

    def restore(self, user, data, open_file, written_paths):
        users = set(get_user_model().objects.values_list("pk", flat=True))
        organizations = set(Organization.objects.values_list("pk", flat=True))
        contacts = {str(pk) for pk in Contact.objects.values_list("pk", flat=True)}
        activities = set(Activity.objects.values_list("pk", flat=True))
        known = set(Conversation.objects.values_list("pk", flat=True))
        kinds = {k["key"] for k in options.kinds()}
        written = {"crm_gespraeche": 0, "crm_gespraeche_files": 0, "crm_gespraeche_templates": 0}

        def person(value):
            pk = as_int(value, None)
            return pk if pk in users else None

        def company_of(value):
            return companies.restore_company(user, value) or str(companies.first_company().pk)

        for row in data.get("crm_gespraeche") or []:
            if not isinstance(row, dict):
                continue
            pk, org = as_uuid(row.get("id")), as_uuid(row.get("organization_id"))
            company = company_of(row.get("company_id"))
            if pk is None or pk in known or org not in organizations or not organization_fits_company(org, company):
                continue
            moment = as_time(row.get("occurred_at"))
            kind = str(row.get("kind") or "")[:40]
            if moment is None or not kind:
                continue
            try:
                link = conversations.clean_link(str(row.get("link") or "")[:500])
            except DataRuleError:
                link = ""
            activity = as_uuid(row.get("activity_id"))
            Conversation.objects.create(
                id=pk, organization_id=org, company_id=company, user_id=person(row.get("user_id")),
                kind=kind, kind_label=str(row.get("kind_label") or (kind if kind not in kinds else ""))[:80],
                occurred_at=moment, duration_minutes=as_int(row.get("duration_minutes"), None),
                location=str(row.get("location") or "")[:200], link=link, notes=str(row.get("notes") or ""),
                outcome=str(row.get("outcome") or "")[:500], next_step=str(row.get("next_step") or "")[:500],
                contact_ids=[str(c) for c in (row.get("contact_ids") or []) if str(c) in contacts][:50]
                if isinstance(row.get("contact_ids"), list) else [],
                participant_ids=[p for p in (as_int(v, None) for v in (row.get("participant_ids") or [])) if p in users][:50]
                if isinstance(row.get("participant_ids"), list) else [],
                activity_id=activity if activity in activities else None,
            )
            known.add(pk)
            written["crm_gespraeche"] += 1

        present = set(ConversationFile.objects.values_list("pk", flat=True))
        for row in data.get("crm_gespraeche_files") or []:
            if not isinstance(row, dict):
                continue
            pk, parent = as_uuid(row.get("id")), as_uuid(row.get("conversation_id"))
            if pk is None or pk in present or parent not in known:
                continue
            name = files.clean_name(str(row.get("name") or ""))
            conversation = Conversation.objects.get(pk=parent)
            if row.get("storage") == ConversationFile.NEXTCLOUD:
                path = str(row.get("nextcloud_path") or "")[:800]
                if not path.startswith("/") or "/../" in path or "\\" in path:
                    continue
                kind = row.get("kind") if row.get("kind") in dict(ConversationFile.KINDS) else ConversationFile.TRANSCRIPT
                ConversationFile.objects.create(
                    id=pk, conversation=conversation, user_id=person(row.get("user_id")), name=name,
                    size=as_int(row.get("size"), 0), kind=kind,
                    content_type=str(row.get("content_type") or "application/octet-stream")[:100]
                    if str(row.get("content_type") or "") in files.INLINE | {files.DOCX} else "application/octet-stream",
                    storage=ConversationFile.NEXTCLOUD, nextcloud_path=path,
                    nextcloud_connection_id=str(row.get("nextcloud_connection_id") or "")[:36],
                    nextcloud_url=str(row.get("nextcloud_url") or "")[:800]
                    if str(row.get("nextcloud_url") or "").startswith(("https://", "http://")) else "",
                    text=str(row.get("text") or "")[:files.MAX_TEXT],
                )
            else:
                content = open_file(str(row.get("file") or ""))
                if not content:
                    continue
                try:
                    kind, content_type = files.detect(name, content[:64], io.BytesIO(content))
                except files.FileError:
                    continue
                record = ConversationFile(
                    id=pk, conversation=conversation, user_id=person(row.get("user_id")), name=name,
                    size=len(content), kind=kind, content_type=content_type, storage=ConversationFile.LOCAL,
                    text=str(row.get("text") or "")[:files.MAX_TEXT],
                )
                record.file.save(name, ContentFile(content), save=True)
                written_paths.append(record.file.name)
            present.add(pk)
            written["crm_gespraeche_files"] += 1

        templates = set(ConversationTemplate.objects.values_list("pk", flat=True))
        everyone = companies.belongs_to_all(user)
        for row in data.get("crm_gespraeche_templates") or []:
            if not isinstance(row, dict):
                continue
            pk = as_uuid(row.get("id"))
            name = str(row.get("name") or "").strip()[:120]
            if pk is None or pk in templates or not name:
                continue
            for_all = row.get("for_all") is True and everyone
            kind = str(row.get("kind") or "")[:40]
            ConversationTemplate.objects.create(
                id=pk, user_id=person(row.get("user_id")), name=name, kind=kind if kind in kinds or not kind else "",
                company_id=None if for_all else company_of(row.get("company_id")),
                body=str(row.get("body") or "")[:20_000], position=max(0, as_int(row.get("position"), 0)),
                is_default=row.get("is_default") is True,
            )
            templates.add(pk)
            written["crm_gespraeche_templates"] += 1
        return written
