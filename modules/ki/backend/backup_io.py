"""
Was die KI zur Sicherung des Kontos beitraegt: die eigenen Unterhaltungen samt Nachrichten.

Alles gehoert dem Konto, das einspielt - auch bei einem Administrator, denn eine Unterhaltung ist
privat und hat in einem fremden Konto nichts zu suchen. Vorhandene Kennungen bleiben unberuehrt;
eine Nachricht kommt nur an eine Unterhaltung dieses Kontos. „Alles ersetzen“ loescht vorher die
eigenen Unterhaltungen.
"""

from core.backend.platform.backup import as_time, as_uuid

from .models import Conversation, Message


class KiBackup:
    module = "ki"
    order = 90

    def tables(self):
        return ("ki_conversations", "ki_messages")

    def files(self, user):
        return iter(())

    def file_stats(self, user):
        return 0, 0

    def clear(self, user):
        Conversation.objects.filter(user=user).delete()

    def restore(self, user, data, open_file, written_paths):
        known = set(Conversation.objects.values_list("pk", flat=True))
        own = set(Conversation.objects.filter(user=user).values_list("pk", flat=True))
        skipped = 0

        conversations, times = [], {}
        for row in data.get("ki_conversations") or []:
            if not isinstance(row, dict):
                continue
            pk = as_uuid(row.get("id"))
            if pk is None or pk in known:
                skipped += pk is not None
                continue
            conversations.append(Conversation(
                id=pk, user=user, title=str(row.get("title") or "")[:200], model=str(row.get("model") or "")[:200],
            ))
            known.add(pk)
            own.add(pk)
            times[pk] = {k: as_time(row.get(k)) for k in ("created_at", "updated_at") if as_time(row.get(k))}
        Conversation.objects.bulk_create(conversations)
        # `auto_now`/`auto_now_add` setzen beim Anlegen „jetzt“ - die Zeiten aus der Datei danach.
        for pk, stamp in times.items():
            if stamp:
                Conversation.objects.filter(pk=pk).update(**stamp)

        existing = set(Message.objects.values_list("pk", flat=True))
        messages, stamps = [], {}
        for row in data.get("ki_messages") or []:
            if not isinstance(row, dict):
                continue
            pk, conversation = as_uuid(row.get("id")), as_uuid(row.get("conversation_id"))
            role = row.get("role")
            if pk is None or pk in existing or conversation not in own or role not in (Message.USER, Message.ASSISTANT):
                skipped += pk is not None
                continue
            messages.append(Message(id=pk, conversation_id=conversation, user=user, role=role,
                                    content=str(row.get("content") or "")))
            existing.add(pk)
            if as_time(row.get("created_at")):
                stamps[pk] = as_time(row["created_at"])
        Message.objects.bulk_create(messages)
        for pk, moment in stamps.items():
            Message.objects.filter(pk=pk).update(created_at=moment)

        written = {"KI: Unterhaltungen": len(conversations), "KI: Nachrichten": len(messages)}
        if skipped:
            written["KI: schon vorhanden oder ohne Bezug"] = skipped
        return written
