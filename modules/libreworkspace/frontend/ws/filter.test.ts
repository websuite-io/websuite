import { describe, expect, it } from 'vitest';

import { filterItems, matchesQuery } from './filter';

describe('matchesQuery', () => {
	it('an empty query matches everything', () => {
		expect(matchesQuery('Nextcloud', '')).toBe(true);
		expect(matchesQuery('Nextcloud', '   ')).toBe(true);
	});

	it('ignores case', () => {
		expect(matchesQuery('Nextcloud', 'NEXT')).toBe(true);
	});

	it('matches partial words', () => {
		expect(matchesQuery('Vaultwarden Passwort Manager', 'ward')).toBe(true);
		expect(matchesQuery('Vaultwarden Passwort Manager', 'passw')).toBe(true);
		expect(matchesQuery('Vaultwarden Passwort Manager', 'wart')).toBe(false);
	});

	it('requires every term, in any order', () => {
		const row = 'Nextcloud Dateien installiert Modul';

		expect(matchesQuery(row, 'next inst')).toBe(true);
		expect(matchesQuery(row, 'inst next')).toBe(true);
		expect(matchesQuery(row, 'next fehlt')).toBe(false);
	});

	it('collapses repeated whitespace', () => {
		expect(matchesQuery('Nextcloud Modul', '  next   modul ')).toBe(true);
	});
});

describe('filterItems', () => {
	const apps = [
		{ id: 'nextcloud', name: 'Nextcloud', author: 'Jean28518' },
		{ id: 'vaultwarden', name: 'Vaultwarden', author: 'Jean28518' },
		{ id: 'bookstack', name: 'Bookstack', author: 'Zelkin' }
	];
	const text = (a: (typeof apps)[number]) => `${a.name} ${a.id} ${a.author}`;

	it('returns the original array when nothing is typed', () => {
		expect(filterItems(apps, '', text)).toBe(apps);
		expect(filterItems(apps, '  ', text)).toBe(apps);
	});

	it('filters on any of the searched fields', () => {
		expect(filterItems(apps, 'zelkin', text).map((a) => a.id)).toEqual(['bookstack']);
		expect(filterItems(apps, 'jean', text)).toHaveLength(2);
	});

	it('returns nothing when no row matches', () => {
		expect(filterItems(apps, 'gibtesnicht', text)).toEqual([]);
	});
});
