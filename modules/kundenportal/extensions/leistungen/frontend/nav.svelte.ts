/**
 * Ob die Organisation Leistungen oder freigegebene Projekte hat - der Eintrag „Leistungen“ in der
 * Seitenleiste des Portals steht nur dann da (seit 25.10.2026 auch für Projekte ohne Leistung, den
 * Eintrag „Projekte“ gibt es nicht mehr). Einmal gefragt, beim ersten Zeichnen der Leiste.
 */
import { loadPortalServices } from './services';

export const nav = $state({ has: false });
let asked = false;

export function hasServices(): boolean {
  if (!asked) {
    asked = true;
    loadPortalServices()
      .then(({ services, projects }) => (nav.has = services.length > 0 || projects.length > 0))
      .catch(() => {});
  }
  return nav.has;
}
