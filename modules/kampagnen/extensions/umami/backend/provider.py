"""Besucher je Kampagne oder Quelle fuer die Uebersicht der Kampagnen - aus Umami ueber die Webseiten."""

from modules.webseiten.public import umami_sites, visitors_by_campaign, visitors_by_source


class UmamiVisitors:
    def available(self) -> bool:
        return bool(umami_sites())

    def by_campaign(self, start, end) -> dict:
        return visitors_by_campaign(start, end)

    def by_source(self, start, end) -> dict:
        return visitors_by_source(start, end)
