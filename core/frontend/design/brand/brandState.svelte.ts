import { browser } from '$app/env';
import { loadBrandOverrides, type BrandOverrides, type PortalLook } from '#core/api/brand.ts';
import { portalColors } from '#core/api/companies.ts';
import { BRAND } from './brand';
import { THEME_STYLE_ID, themeToCss } from '#core/design/designTokens.ts';

/**
 * Logos und Hintergrundbilder, wie die Oberfläche sie zeigt: das des Produkts (`BRAND`), darüber, was ein
 * Admin unter Einstellungen → Darstellung hochgeladen hat. Ein eigenes Zeichen gilt hell
 * und dunkel und ersetzt auch das Favicon im Tab.
 */
export const brand = $state({
  /** Der Name neben bzw. statt des Logos - das Produkt, im Portal eines Unternehmens dessen Name. */
  name: BRAND.name,
  /** Das Portal eines Unternehmens (Stufe 4) - ohne eigenes Logo steht dort sein Name statt eines Bildes. */
  portal: null as PortalLook | null,
  logoLight: BRAND.logoLight,
  logoDark: BRAND.logoDark,
  icon: BRAND.icon,
  iconDark: BRAND.iconDark,
  /** Hintergrundbilder, hell und dunkel - fehlt eins, gilt das andere für beide; ohne beide keins. */
  loginBackground: null as string | null,
  loginBackgroundDark: null as string | null,
  dashboardBackground: null as string | null,
  dashboardBackgroundDark: null as string | null,
  /** Gibt es eigene? Für „Zurücksetzen“ in den Einstellungen. */
  overrides: {
    logo_light: null, logo_dark: null, icon: null,
    login_background: null, login_background_dark: null, dashboard_background: null, dashboard_background_dark: null,
    options: { background_everywhere: false, translucent: false },
    theme: null
  } as BrandOverrides
});

export function applyBrand(overrides: BrandOverrides): void {
  brand.overrides = overrides;
  brand.logoLight = overrides.logo_light ?? BRAND.logoLight;
  brand.logoDark = overrides.logo_dark ?? overrides.logo_light ?? BRAND.logoDark;
  brand.icon = overrides.icon ?? BRAND.icon;
  brand.iconDark = overrides.icon ?? BRAND.iconDark;
  brand.loginBackground = overrides.login_background ?? overrides.login_background_dark;
  brand.loginBackgroundDark = overrides.login_background_dark ?? overrides.login_background;
  brand.dashboardBackground = overrides.dashboard_background ?? overrides.dashboard_background_dark;
  brand.dashboardBackgroundDark = overrides.dashboard_background_dark ?? overrides.dashboard_background;
  applyPortalLook(overrides.portal ?? null);
  // „Leicht durchsichtig“ gilt über eine Klasse am Wurzelelement (`app.css`, `.translucent`).
  if (browser) {
    const root = document.documentElement.classList;
    root.toggle('translucent', Boolean(overrides.options?.translucent));
    applyTeamTheme(overrides.theme ? themeToCss(overrides.theme) : '');
    // Knöpfe und Seitenleiste bekommen auf dem Bild eine eigene Fläche (`app.css`).
    root.toggle('app-background', Boolean(overrides.options?.background_everywhere && brand.dashboardBackground));
  }
  if (browser) {
    const link = document.querySelector<HTMLLinkElement>('link[rel="icon"]');
    if (link && overrides.icon) link.href = overrides.icon;
  }
}

/**
 * Das Aussehen des Portals eines Unternehmens (Core 1.3.5, Stufe 4): Logo und Name statt der des
 * Produkts, die Farbe als `--brand` (daraus `--primary`). Nur Variablen am Wurzelelement - die Farbe
 * ist geprüft (`portalColors`), nie freier Text. `null` nimmt alles zurück.
 */
export function applyPortalLook(look: PortalLook | null): void {
  brand.portal = look;
  brand.name = look?.name || BRAND.name;
  if (look?.logo) {
    brand.logoLight = brand.logoDark = look.logo;
    brand.icon = brand.iconDark = look.logo;
  }
  if (!browser) return;
  const style = document.documentElement.style;
  // Die Farbe des Produkts steht schon am Wurzelelement (`src/app.html`) - gemerkt, damit „kein
  // Unternehmen“ sie zurückbringt statt sie zu löschen.
  productColors ??= Object.fromEntries(PORTAL_VARS.map((name) => [name, style.getPropertyValue(name)]));
  const colors = look ? portalColors(look.color) : null;
  for (const name of PORTAL_VARS) {
    const value = colors ? colors[name] : productColors[name];
    if (value) style.setProperty(name, value);
    else style.removeProperty(name);
  }
}

const PORTAL_VARS = ['--brand', '--brand-dark', '--primary-foreground'] as const;
let productColors: Record<string, string> | null = null;

const TEAM_STYLE_ID = 'modulstack-team-design';

/**
 * Das Design für alle als eigenes Stylesheet - **vor** dem des Kontos
 * (`#modulstack-design`), damit ein eigenes Design gewinnt.
 */
function applyTeamTheme(css: string): void {
  let element = document.getElementById(TEAM_STYLE_ID) as HTMLStyleElement | null;
  if (!css) {
    element?.remove();
    return;
  }
  if (!element) {
    element = document.createElement('style');
    element.id = TEAM_STYLE_ID;
    const own = document.getElementById(THEME_STYLE_ID);
    if (own) document.head.insertBefore(element, own);
    else document.head.append(element);
  }
  element.textContent = css;
}

let pending: Promise<void> | null = null;

/**
 * Einmal je Seitenaufruf nachsehen, ob es eigene Logos gibt - ohne Fehlermeldung, wenn nicht. Wer
 * später fragt, wartet auf dieselbe Antwort (etwa die Seite einer Einladung, die danach das Aussehen
 * des einladenden Unternehmens setzt).
 */
export function refreshBrand(force = false): Promise<void> {
  if (!browser) return Promise.resolve();
  if (pending && !force) return pending;
  pending = loadBrandOverrides()
    .then(applyBrand)
    .catch(() => {
      /* Server weg oder alt: dann eben das Logo des Produkts. */
    });
  return pending;
}
