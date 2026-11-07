import { describe, expect, it } from 'vitest';
import {
  applyLook,
  activeExtension,
  activeModule,
  activeChild,
  collectContributions,
  collectListFields,
  listFieldValue,
  portalAccount,
  portalAllows,
  portalHome,
  previewHome,
  DEFAULT_ORDER,
  FALLBACK_ICON,
  fromManifest,
  ICON_NAMES,
  iconName,
  isApp,
  isIconName,
  isPublicPath,
  ModuleRegistryError,
  sortModules,
  withModule,
  type ModuleEntry
} from './registry';

function modul(id: string, href: string, order = 10): ModuleEntry {
  return { id, label: id, icon: 'Box', href, order };
}

describe('ICON_NAMES', () => {
  it('nennt jeden Namen genau einmal', () => {
    expect(new Set(ICON_NAMES).size).toBe(ICON_NAMES.length);
  });

  it('enthält den Ersatznamen selbst', () => {
    // Sonst wäre die Rückfallebene ein Name, den `ICONS` nicht kennen muss.
    expect(isIconName(FALLBACK_ICON)).toBe(true);
  });
});

describe('iconName', () => {
  it('nimmt an, was auf der Liste steht', () => {
    expect(iconName('Users')).toBe('Users');
  });

  it('ersetzt still, was nicht darauf steht', () => {
    // Weich mit Absicht: ein Tippfehler im Symbolnamen darf ein Plugin nicht an
    // der Installation hindern.
    expect(iconName('Einhorn')).toBe(FALLBACK_ICON);
    expect(iconName('users')).toBe(FALLBACK_ICON);
  });

  it('verträgt alles, was kein String ist', () => {
    expect(iconName(undefined)).toBe(FALLBACK_ICON);
    expect(iconName(null)).toBe(FALLBACK_ICON);
    expect(iconName(42)).toBe(FALLBACK_ICON);
    expect(iconName({ name: 'Users' })).toBe(FALLBACK_ICON);
  });
});

describe('withModule', () => {
  it('hängt einen Eintrag an', () => {
    const next = withModule([], modul('scripts', '/scripts'));
    expect(next.map((e) => e.id)).toEqual(['scripts']);
  });

  it('weist eine zweite Anmeldung derselben Kennung ab', () => {
    const erste = withModule([], modul('crm', '/m/crm'));
    expect(() => withModule(erste, modul('crm', '/m/crm-neu'))).toThrow(ModuleRegistryError);
  });

  it('nennt die Kennung in der Meldung', () => {
    const erste = withModule([], modul('crm', '/m/crm'));
    expect(() => withModule(erste, modul('crm', '/m/crm'))).toThrow(/"crm"/);
  });

  it('lässt die übergebene Liste unverändert', () => {
    // Darauf beruht, dass der Store selbst entscheidet, wann er zuweist.
    const vorher: ModuleEntry[] = [];
    withModule(vorher, modul('scripts', '/scripts'));
    expect(vorher).toEqual([]);
  });

  it('gibt nur Seiten unter dem eigenen href frei', () => {
    const server = { ...modul('server', '/server'), public: ['/server/einrichtung'] };
    expect(withModule([], server)).toHaveLength(1);
    expect(() => withModule([], { ...server, public: ['/settings'] })).toThrow(ModuleRegistryError);
    expect(() => withModule([], { ...server, public: ['/serverx'] })).toThrow(/"\/serverx"/);
  });

  it('nimmt Texte nur unter der eigenen Kennung an', () => {
    const crm = modul('crm', '/crm');
    expect(withModule([], { ...crm, messages: { de: { 'crm.titel': 'Leads' } } })).toHaveLength(1);
    expect(() =>
      withModule([], { ...crm, messages: { en: { 'common.save': 'Overwritten' } } })
    ).toThrow(/"common.save"/);
  });
});

describe('isPublicPath', () => {
  const eintraege = [
    { ...modul('server', '/server'), public: ['/server/einrichtung'] },
    modul('crm', '/crm')
  ];

  it('erkennt die Seite und alles darunter', () => {
    expect(isPublicPath(eintraege, '/server/einrichtung')).toBe(true);
    expect(isPublicPath(eintraege, '/server/einrichtung/code')).toBe(true);
  });

  it('lässt den Rest geschlossen', () => {
    expect(isPublicPath(eintraege, '/server')).toBe(false);
    expect(isPublicPath(eintraege, '/server/einrichtungx')).toBe(false);
    expect(isPublicPath(eintraege, '/crm')).toBe(false);
  });
});

describe('sortModules', () => {
  it('ordnet nach order', () => {
    const liste = [modul('c', '/c', 30), modul('a', '/a', 10), modul('b', '/b', 20)];
    expect(sortModules(liste).map((e) => e.id)).toEqual(['a', 'b', 'c']);
  });

  it('behält bei Gleichstand die Reihenfolge der Anmeldung', () => {
    const liste = [modul('zuerst', '/1', 10), modul('dann', '/2', 10), modul('zuletzt', '/3', 10)];
    expect(sortModules(liste).map((e) => e.id)).toEqual(['zuerst', 'dann', 'zuletzt']);
  });

  it('lässt die übergebene Liste unverändert', () => {
    const liste = [modul('b', '/b', 20), modul('a', '/a', 10)];
    sortModules(liste);
    expect(liste.map((e) => e.id)).toEqual(['b', 'a']);
  });
});

describe('activeExtension', () => {
  const crm = modul('crm', '/crm');
  const nocodb = { ...modul('crm.nocodb', ''), kind: 'system' as const, extends: 'crm', pages: ['/crm/nocodb'] };
  const tief = { ...modul('crm.tief', ''), kind: 'system' as const, extends: 'crm', pages: ['/crm/nocodb/spezial'] };

  it('trifft die Seiten einer Erweiterung, nicht die des Moduls', () => {
    expect(activeExtension([crm, nocodb], '/crm/nocodb/kunden')?.id).toBe('crm.nocodb');
    expect(activeExtension([crm, nocodb], '/crm/nocodb')?.id).toBe('crm.nocodb');
    expect(activeExtension([crm, nocodb], '/crm/nocodbx')).toBeNull();
    expect(activeExtension([crm, nocodb], '/crm/lead/7')).toBeNull();
  });

  it('gibt dem längeren Präfix den Vorzug', () => {
    expect(activeExtension([nocodb, tief], '/crm/nocodb/spezial/1')?.id).toBe('crm.tief');
  });

  it('nimmt `*` für einen Abschnitt der Adresse (die Seite eines Datensatzes)', () => {
    const video = { ...modul('scripts.video', ''), kind: 'system' as const, extends: 'scripts', pages: ['/scripts/*/video'] };
    expect(activeExtension([video], '/scripts/abc/video')?.id).toBe('scripts.video');
    expect(activeExtension([video], '/scripts/abc/video/take')?.id).toBe('scripts.video');
    expect(activeExtension([video], '/scripts/abc/practice')).toBeNull();
    expect(activeExtension([video], '/scripts/video')).toBeNull();
  });
});

describe('activeModule', () => {
  const liste = [modul('scripts', '/scripts'), modul('crm', '/m/crm'), modul('hello', '/m/hello')];

  it('trifft den eigenen Pfad', () => {
    expect(activeModule(liste, '/scripts')?.id).toBe('scripts');
  });

  it('trifft eine Unterseite', () => {
    expect(activeModule(liste, '/scripts/abc/practice')?.id).toBe('scripts');
    expect(activeModule(liste, '/m/crm/lead/7')?.id).toBe('crm');
  });

  it('greift nicht auf einen Pfad, der nur so anfängt', () => {
    // Der Grund für den Vergleich gegen `href + '/'`: `startsWith('/scripts')`
    // allein würde hier anspringen.
    expect(activeModule(liste, '/scripts-archiv')).toBeNull();
    expect(activeModule(liste, '/m/crm-alt')).toBeNull();
  });

  it('gibt dem längeren Präfix den Vorzug', () => {
    const mit = [...liste, modul('crm-leads', '/m/crm/lead')];
    expect(activeModule(mit, '/m/crm/lead/7')?.id).toBe('crm-leads');
    expect(activeModule(mit, '/m/crm/firma/3')?.id).toBe('crm');
  });

  it('kennt keinen Treffer für Seiten der Plattform', () => {
    expect(activeModule(liste, '/settings')).toBeNull();
    expect(activeModule(liste, '/dashboard')).toBeNull();
    expect(activeModule(liste, '/')).toBeNull();
  });
});

describe('fromManifest', () => {
  it('macht aus dem Beispiel des Dokuments einen Eintrag', () => {
    // docs/roadmap/v1-0/plugins.md, Abschnitt „Das Manifest" - wenn sich das dort ändert,
    // soll dieser Test es sagen.
    const entry = fromManifest('crm', {
      name: 'CRM',
      description: 'Organisationen, Kontakte, Leads.',
      nav: [{ label: 'CRM', icon: 'Users', path: '', order: 20 }]
    });

    expect(entry).toEqual({
      id: 'crm',
      label: 'CRM',
      description: 'Organisationen, Kontakte, Leads.',
      icon: 'Users',
      href: '/m/crm',
      order: 20
    });
  });

  it('nimmt den leeren Pfad als das Modul und den Rest als Untereinträge', () => {
    const entry = fromManifest('crm', {
      name: 'CRM',
      nav: [
        { label: 'Leads', path: 'lead', order: 30 },
        { label: 'CRM', icon: 'Users', path: '', order: 20 }
      ]
    });

    expect(entry.label).toBe('CRM');
    expect(entry.href).toBe('/m/crm');
    expect(entry.children).toEqual([{ label: 'Leads', href: '/m/crm/lead' }]);
  });

  it('ordnet die Untereinträge nach ihrer eigenen Reihenfolge', () => {
    const entry = fromManifest('crm', {
      nav: [
        { label: 'Zuletzt', path: 'z', order: 90 },
        { label: 'Zuerst', path: 'a', order: 10 }
      ]
    });

    expect(entry.children?.map((c) => c.label)).toEqual(['Zuerst', 'Zuletzt']);
  });

  it('nimmt die kleinste Reihenfolge des ganzen nav', () => {
    // Ein Modul steht so weit oben wie sein vorderster Eintrag.
    const entry = fromManifest('crm', {
      nav: [
        { path: 'lead', order: 5 },
        { path: '', order: 60 }
      ]
    });

    expect(entry.order).toBe(5);
  });

  it('nennt das Modul nach dem Manifest, wenn kein leerer Pfad dasteht', () => {
    // `/m/<id>` bedient der Lader ohnehin - der Eintrag muss also auch dann
    // erreichbar sein, wenn das Manifest ihn nicht aufführt.
    const entry = fromManifest('crm', { name: 'CRM', nav: [{ label: 'Leads', path: 'lead' }] });

    expect(entry.label).toBe('CRM');
    expect(entry.href).toBe('/m/crm');
    expect(entry.children).toEqual([{ label: 'Leads', href: '/m/crm/lead' }]);
  });

  it('nimmt das Symbol des ersten Eintrags, wenn die Wurzel keines nennt', () => {
    const entry = fromManifest('crm', {
      name: 'CRM',
      nav: [
        { label: 'Leads', icon: 'Users', path: 'lead' },
        { label: 'CRM', path: '' }
      ]
    });

    expect(entry.icon).toBe('Users');
  });

  it('glaubt der Kennung und nicht dem Manifest', () => {
    // Die Kennung ist der Ordner, unter dem das Plugin liegt, und der entsteht
    // aus dem Wert, den `core/backend/installer/manifest.py` geprüft hat. Das JSON hier noch einmal
    // zu befragen wäre eine zweite Quelle - und die ungeprüfte.
    const entry = fromManifest('crm', { name: 'CRM', nav: [] } as never);
    expect(entry.id).toBe('crm');
    expect(entry.href).toBe('/m/crm');
  });

  it('übersteht ein Manifest, das fehlt, und ein nav, das keines ist', () => {
    expect(fromManifest('hello', null)).toEqual({
      id: 'hello',
      label: 'hello',
      icon: FALLBACK_ICON,
      href: '/m/hello',
      order: DEFAULT_ORDER
    });
    expect(fromManifest('hello', undefined).order).toBe(DEFAULT_ORDER);
    // Ein Manifest ist fremdes JSON: was dort steht, muss nichts von dem sein,
    // was der Vertrag verlangt.
    expect(fromManifest('hello', { name: 'Hallo', nav: 'nav' }).label).toBe('Hallo');
    expect(fromManifest('hello', { name: 42 }).label).toBe('hello');
  });

  it('fällt bis auf die Kennung zurück, wenn gar kein Name dasteht', () => {
    expect(fromManifest('hello', { name: '', nav: [] }).label).toBe('hello');
    expect(fromManifest('hello', { name: '   ', nav: [] }).label).toBe('hello');
  });

  it('räumt Schrägstriche weg', () => {
    const entry = fromManifest('crm', {
      nav: [
        { label: 'Wurzel', path: '/' },
        { label: 'Leads', path: '/lead/' }
      ]
    });

    // `"/"` ist derselbe Pfad wie `""` gemeint - sonst wäre `/m/crm/` ein
    // anderer Eintrag als `/m/crm`.
    expect(entry.label).toBe('Wurzel');
    expect(entry.children).toEqual([{ label: 'Leads', href: '/m/crm/lead' }]);
  });

  it('ersetzt ein unbekanntes Symbol, statt es durchzulassen', () => {
    expect(fromManifest('crm', { nav: [{ path: '', icon: 'Einhorn' }] }).icon).toBe(FALLBACK_ICON);
  });

  it('nimmt den Pfad als Beschriftung, wenn keine dasteht', () => {
    const entry = fromManifest('crm', { nav: [{ path: 'lead' }] });
    expect(entry.children).toEqual([{ label: 'lead', href: '/m/crm/lead' }]);
  });

  it('liefert gar kein children-Feld, wenn es keine Untereinträge gibt', () => {
    // Damit ein Modul ohne Unterseiten in der Leiste nicht als aufklappbar
    // erscheint.
    expect('children' in fromManifest('hello', { nav: [{ path: '' }] })).toBe(false);
  });

  it('entdoppelt zwei Einträge, die auf denselben Pfad eintrimmen', () => {
    // Beide ergäben `/m/crm/lead`, und das ist in der Leiste der Schlüssel eines
    // keyed each: zwei gleiche Schlüssel sind im Entwicklungsbau ein harter
    // Fehler. Ein Manifest soll das nicht schreiben, darf daran aber nicht die
    // Oberfläche zerlegen.
    const entry = fromManifest('crm', {
      nav: [
        { label: 'Leads', path: 'lead', order: 10 },
        { label: 'Leads (alt)', path: '/lead/', order: 20 }
      ]
    });

    expect(entry.children).toEqual([{ label: 'Leads', href: '/m/crm/lead' }]);
  });

  it('gibt bei gleichem Pfad dem vorderen Eintrag den Vorzug', () => {
    const entry = fromManifest('crm', {
      nav: [
        { label: 'Hinten', path: 'lead', order: 90 },
        { label: 'Vorne', path: 'lead', order: 10 }
      ]
    });

    expect(entry.children).toEqual([{ label: 'Vorne', href: '/m/crm/lead' }]);
  });

  it('verwirft einen zweiten Eintrag mit leerem Pfad', () => {
    // Er zeigte auf das Modul selbst - als Untereintrag wäre er ein zweiter Link
    // auf dieselbe Adresse.
    const entry = fromManifest('crm', {
      nav: [
        { label: 'Eins', path: '' },
        { label: 'Zwei', path: '/' },
        { label: 'Drei', path: '///' }
      ]
    });

    expect(entry.label).toBe('Eins');
    expect('children' in entry).toBe(false);
  });

  it('liefert gar kein description-Feld, wenn keine Beschreibung dasteht', () => {
    // Die Übersicht prüft auf das Feld, nicht auf einen leeren String.
    expect('description' in fromManifest('hello', { name: 'Hallo' })).toBe(false);
    expect('description' in fromManifest('hello', { description: '  ' })).toBe(false);
  });
});

describe('activeChild', () => {
  const crm = {
    id: 'crm',
    label: 'CRM',
    icon: 'Building2' as const,
    href: '/crm',
    order: 20,
    children: [
      { label: 'Leads', href: '/crm' },
      { label: 'Organisationen', href: '/crm/organisationen' }
    ]
  };

  it('nimmt den längsten passenden Untereintrag', () => {
    expect(activeChild(crm, '/crm')?.label).toBe('Leads');
    expect(activeChild(crm, '/crm/lead/7')?.label).toBe('Leads');
    expect(activeChild(crm, '/crm/organisationen')?.label).toBe('Organisationen');
  });

  it('markiert keinen, wenn nichts passt', () => {
    const scripts = { ...crm, href: '/scripts', children: [{ label: 'Fällige Übung', href: '/scripts/practice' }] };
    expect(activeChild(scripts, '/scripts/abc')).toBeNull();
    expect(activeChild({ ...crm, children: undefined }, '/crm')).toBeNull();
  });
});

describe('Beiträge zu Seiten anderer Module', () => {
  it('liefert die Beiträge unter dem Namen, sonst nichts', () => {
    const load = async () => ({ default: (() => null) as never });
    const tickets = { ...modul('tickets', '/tickets'), contributions: { 'crm.organization': load } };
    const crm = modul('crm', '/crm');
    expect(collectContributions([crm, tickets], 'crm.organization').map((e) => e.id)).toEqual(['tickets']);
    expect(collectContributions([crm, tickets], 'crm.lead')).toEqual([]);
  });
});

describe('Portal-Konten', () => {
  const portal = { ...modul('kundenportal', '/portal'), kind: 'portal' as const };
  it('führt ein Portal-Konto auf die Seite seines Moduls', () => {
    expect(portalHome([modul('crm', '/crm'), portal], { portal: { module: 'kundenportal' } })).toBe('/portal');
    expect(portalHome([portal], { portal: null })).toBeNull();
    // Ein Portal ohne Seite (Modul fehlt im Produkt): zurück zur Anmeldung, nie ins Team.
    expect(portalHome([modul('crm', '/crm')], { portal: { module: 'kundenportal' } })).toBe('/login');
  });

  it('kennt die Kontoseite des Portals - das Team hat keine', () => {
    const mitKonto = { ...portal, accountHref: '/portal/konto' };
    expect(portalAccount([mitKonto], { portal: { module: 'kundenportal' } })).toBe('/portal/konto');
    expect(portalAccount([portal], { portal: { module: 'kundenportal' } })).toBeNull();
    expect(portalAccount([mitKonto], { portal: null })).toBeNull();
  });

  it('lässt nur Seiten des Portals zu', () => {
    expect(portalAllows('/portal', '/portal/ticket/1')).toBe(true);
    expect(portalAllows('/portal', '/portalx')).toBe(false);
    expect(portalAllows('/portal', '/crm')).toBe(false);
  });

  it('zeigt einem Team-Konto in der Kundenansicht nur die Seiten dieses Portals im Rahmen des Portals', () => {
    const entries = [modul('crm', '/crm'), portal];
    const team = { portal: null, preview: ['kundenportal'] };
    expect(previewHome(entries, team, '/portal')).toBe('/portal');
    expect(previewHome(entries, team, '/portal/ticket/1')).toBe('/portal');
    // Andere Seiten bleiben die des Teams - auch in anderen Tabs derselben Sitzung.
    expect(previewHome(entries, team, '/crm/organisation/1')).toBeNull();
    expect(previewHome(entries, team, '/portalx')).toBeNull();
    // Ohne laufende Vorschau oder für ein Portal-Konto gibt es keine.
    expect(previewHome(entries, { portal: null, preview: [] }, '/portal')).toBeNull();
    expect(previewHome(entries, { portal: null }, '/portal')).toBeNull();
    expect(previewHome(entries, { portal: { module: 'kundenportal' }, preview: ['kundenportal'] }, '/portal')).toBeNull();
    // Ein Modul ohne Portal-Seite (kein `kind: 'portal'`) bekommt keinen Rahmen.
    expect(previewHome(entries, { portal: null, preview: ['crm'] }, '/crm')).toBeNull();
  });

  it('ein Portal ist keine App, aber eine Adresse', () => {
    expect(isApp(portal)).toBe(false);
    expect(activeModule([portal], '/portal/ticket/1')?.id).toBe('kundenportal');
  });
});


describe('Listenfelder anderer Module', () => {
  it('sammelt die Felder einer Liste mit ihrem Modul und liest Werte aus JSON-Spalten', () => {
    const crm: ModuleEntry = { id: 'crm', label: 'CRM', icon: 'Users', href: '/crm', order: 0 };
    const kampagnen: ModuleEntry = {
      id: 'kampagnen', label: 'Kampagnen', icon: 'Tag', href: '/kampagnen', order: 1,
      listFields: { 'crm.leads': [{ key: 'kampagne', label: 'k', column: 'attributes.kampagnen.utm_campaign' }] }
    };
    expect(collectListFields([crm, kampagnen], 'crm.leads')).toEqual([
      { key: 'kampagne', label: 'k', column: 'attributes.kampagnen.utm_campaign', module: 'kampagnen' }
    ]);
    expect(collectListFields([crm, kampagnen], 'crm.orgs')).toEqual([]);
    expect(listFieldValue({ attributes: { 'kampagnen.utm_campaign': 'herbst' } }, 'attributes.kampagnen.utm_campaign')).toBe('herbst');
    expect(listFieldValue({ attributes: null }, 'attributes.x')).toBe('');
    expect(listFieldValue({ source: 'Messe' }, 'source')).toBe('Messe');
  });
});

describe('applyLook', () => {
  const entry = { id: 'crm', label: 'CRM', icon: 'Users', href: '/crm', order: 1 } as const;

  it('legt Name, Symbol und Logo über den Eintrag', () => {
    expect(applyLook({ ...entry }, { label: 'Kunden', icon: 'Building2', image: '/api/looks/crm/image?v=1' })).toMatchObject({
      label: 'Kunden',
      icon: 'Building2',
      image: '/api/looks/crm/image?v=1'
    });
  });

  it('lässt Leeres und Unbekanntes beim Mitgelieferten', () => {
    const out = applyLook({ ...entry }, { label: '  ', icon: 'Gibtsnicht', image: '' });
    expect(out).toMatchObject({ label: 'CRM', icon: 'Users' });
    expect(out.image).toBeUndefined();
    expect(applyLook({ ...entry }, undefined)).toEqual(entry);
  });
});

describe('sideGroups', () => {
  it('sammelt die Gruppen anderer Einträge für ein Modul, leere fallen weg', async () => {
    const { collectSideGroups } = await import('./registry');
    const { activeItemId } = await import('./sideList');
    const icon = (() => null) as never;
    const nocodb = {
      ...modul('crm.nocodb', ''),
      kind: 'system' as const,
      extends: 'crm',
      sideGroups: { crm: () => [{ label: 'NocoDB', items: [{ id: 'n:a', label: 'A', href: '/crm/nocodb/a', icon }] }] }
    };
    const leer = { ...modul('crm.leer', ''), kind: 'system' as const, extends: 'crm', sideGroups: { crm: () => [{ items: [] }] } };
    const fremd = { ...modul('x', '/x'), sideGroups: { tickets: () => [{ items: [{ id: 't', label: 'T', href: '/t', icon }] }] } };
    const groups = collectSideGroups([nocodb, leer, fremd], 'crm');
    expect(groups.map((g) => g.label)).toEqual(['NocoDB']);
    expect(activeItemId(groups, '/crm/nocodb/a')).toBe('n:a');
    expect(activeItemId(groups, '/crm/nocodb/ab')).toBeNull();
  });
});

describe('overrides - Texte ersetzen', () => {
  const mit = (id: string): ModuleEntry => ({ ...modul(id, ''), overrides: { de: { 'auth.oidc': 'Mit Libre Workspace anmelden' } } });

  it('darf nur eine Erweiterung des laufenden Produkts', () => {
    expect(withModule([], mit('websuite.anmeldung'), 'websuite')).toHaveLength(1);
    expect(() => withModule([], mit('crm'), 'websuite')).toThrow(/nur Erweiterungen des Produkts/);
    expect(() => withModule([], mit('crm.anrufe'), 'websuite')).toThrow(ModuleRegistryError);
    expect(() => withModule([], mit('starter.anmeldung'), 'websuite')).toThrow(ModuleRegistryError);
    expect(() => withModule([], mit('websuite.anmeldung'))).toThrow(ModuleRegistryError); // Produkt unbekannt
  });
});
