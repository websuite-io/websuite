"""
Was das Onboarding zur Sicherung eines Kontos beitraegt: der eigene Fortschritt (Schritt, Stand). Ob ein Modul
fuer alle aus ist, gehoert dem Administrator und nicht in die Sicherung eines Kontos.

Eingelesen wird nur, was eine gueltige Kennung und einen bekannten Stand hat; Erledigtes wird nie zu Geuebtem.
"""

from __future__ import annotations

from core.backend.database.tables import Table

from .models import OnboardingProgress


class OnboardingBackup:
    module = "core.onboarding"
    order = 990

    def tables(self):
        return ()

    def export(self, user):
        table = Table(OnboardingProgress, ("step", "state", "at"))
        yield "onboarding_progress", table, OnboardingProgress.objects.filter(user=user).order_by("step")

    def files(self, user):
        return iter(())

    def file_stats(self, user):
        return 0, 0

    def clear(self, user) -> None:
        OnboardingProgress.objects.filter(user=user).delete()

    def restore(self, user, data, open_file, written_paths) -> dict[str, int]:
        from .onboarding_api import STEP, record

        count = 0
        for row in data.get("onboarding_progress") or []:
            if not isinstance(row, dict):
                continue
            step, state = str(row.get("step") or ""), row.get("state")
            if len(step) > 120 or not STEP.match(step) or state not in OnboardingProgress.STATES:
                continue
            if state == OnboardingProgress.PRACTICED:
                record(user, step, state)
            else:
                OnboardingProgress.objects.update_or_create(user=user, step=step, defaults={"state": state})
            count += 1
        return {"Onboarding": count} if count else {}
