/**
 * Die Karte „Ihr Ansprechpartner“ (Kunden-Portal 0.5): Initialen und Links. Die Links baut der Server
 * (`backend/contact.py`); hier gehen sie noch einmal durch `safeHref` - und ein WhatsApp-Link muss
 * auf `https://wa.me/` zeigen, sonst gibt es keinen Knopf.
 */
import { safeHref } from '#core/design/safeHref.ts';
import type { ContactValues, PortalContactCard } from '../types';

/** `Dustin Ludwig` -> `DL`; ein Wort -> sein erster Buchstabe. */
export function initials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  if (!words.length) return '';
  const first = words[0][0] ?? '';
  const last = words.length > 1 ? (words[words.length - 1][0] ?? '') : '';
  return (first + last).toUpperCase();
}

const WHATSAPP = /^https:\/\/wa\.me\/\d{7,15}(\?text=[^\s]*)?$/;

/** Die Links der Karte - nur, was `safeHref` durchlässt und zur Art passt. */
export function contactLinks(links: Partial<PortalContactCard['links']> | null | undefined): { tel?: string; whatsapp?: string; mailto?: string } {
  const tel = safeHref(links?.tel);
  const mailto = safeHref(links?.mailto);
  const whatsapp = safeHref(links?.whatsapp);
  return {
    tel: tel?.startsWith('tel:') ? tel : undefined,
    mailto: mailto?.startsWith('mailto:') ? mailto : undefined,
    whatsapp: whatsapp && WHATSAPP.test(whatsapp) ? whatsapp : undefined
  };
}

export function emptyContact(): ContactValues {
  return { name: '', role: '', phone: '', whatsapp: '', whatsapp_text: '', email: '', photo_user_id: null };
}

/**
 * Nur für die Vorschau im Formular: grob dieselbe Nummer wie am Server (`+`/`00`/`0` vorn, dann
 * Ziffern). Gespeichert und gewählt wird, was der Server daraus macht - stimmt sie nicht, sagt er es.
 */
function roughE164(raw: string): string {
  const compact = raw.replace(/[\s/().-]/g, '');
  const international = compact.startsWith('+') ? compact.slice(1) : compact.startsWith('00') ? compact.slice(2) : compact.startsWith('0') ? `49${compact.slice(1)}` : '';
  return /^[1-9]\d{6,14}$/.test(international) ? international : '';
}

/** Die Karte aus den Feldern des Formulars - für die Vorschau neben dem Formular. */
export function draftCard(values: ContactValues, photo: string | null): PortalContactCard {
  const phone = roughE164(values.phone);
  const whatsapp = values.whatsapp.trim() ? roughE164(values.whatsapp) : phone;
  const text = values.whatsapp_text.trim();
  return {
    name: values.name.trim(),
    role: values.role.trim(),
    phone: values.phone.trim(),
    email: values.email.trim(),
    photo,
    links: {
      tel: phone ? `tel:+${phone}` : '',
      whatsapp: whatsapp ? `https://wa.me/${whatsapp}${text ? `?text=${encodeURIComponent(text)}` : ''}` : '',
      // Wie der Server (`MAILTO_SPECIAL`): `?`, `&`, `%`, `#`, `"`, `\` hätten im Link Bedeutung.
      mailto: /^[^\s@?&%#"\\]+@[^\s@?&%#"\\]+\.[^\s@?&%#"\\]+$/.test(values.email.trim()) ? `mailto:${values.email.trim()}` : ''
    }
  };
}

/** Nur die Felder des Formulars aus einer Antwort des Servers. */
export function contactValues(source: ContactValues): ContactValues {
  const { name, role, phone, whatsapp, whatsapp_text, email, photo_user_id } = source;
  return { name, role, phone, whatsapp, whatsapp_text, email, photo_user_id };
}
