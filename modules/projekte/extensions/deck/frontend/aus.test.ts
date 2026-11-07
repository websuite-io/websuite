import { afterEach, beforeAll, describe, expect, it } from 'vitest';
import { modules } from '#core/shell/registry.svelte.ts';
import { register } from './extension';

beforeAll(() => register());
afterEach(() => modules.setAvailable(null));

const PLACES = ['projekte.project.links', 'projekte.milestone.open', 'projekte.task.open', 'projekte.settings'];
const mine = () => PLACES.flatMap((place) => modules.contributions(place).map((c) => `${place}:${c.id}`));

/** Aus heißt aus (`projekte.deck`): ohne die Erweiterung kein Board in der Seitenleiste, kein „In Deck öffnen“, kein Schalter. */
describe('projekte.deck - aus heißt aus', () => {
  it('an: Board unter „Verbindungen“, Knopf an Meilenstein und Aufgabe, Schalter des Abgleichs', () => {
    modules.setAvailable(['projekte', 'projekte.deck']);
    expect(mine()).toEqual(PLACES.map((place) => `${place}:projekte.deck`));
  });

  it('aus: nichts davon, auch wenn die Projekte an sind', () => {
    modules.setAvailable(['projekte']);
    expect(mine()).toEqual([]);
  });
});
