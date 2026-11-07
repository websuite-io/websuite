import { describe, expect, it } from 'vitest';

import { ApiError } from '#modules/libreworkspace/frontend/ws/api/client.ts';
import { describeShortfall, formatMb, hardwareWarning } from './hardware';

describe('hardwareWarning', () => {
	it('reads the shortfalls out of a hardware error', () => {
		const shortfalls = [{ kind: 'ram', required_mb: 4000, free_mb: 1000 }];
		const error = new ApiError('hardware_insufficient', 409, 'zu wenig', undefined, {
			shortfalls,
			can_force: true
		});
		expect(hardwareWarning(error)).toEqual({ shortfalls, canForce: true });
	});

	it('knows when the override is not allowed', () => {
		const error = new ApiError('hardware_insufficient', 409, undefined, undefined, {
			shortfalls: [],
			can_force: false
		});
		expect(hardwareWarning(error)?.canForce).toBe(false);
	});

	it('ignores every other error', () => {
		expect(hardwareWarning(new ApiError('action_running', 409))).toBeNull();
		expect(hardwareWarning(new Error('kaputt'))).toBeNull();
	});
});

/** Die deutschen Texte aus `messages.ts` - ohne die Svelte-Laufzeit von `t()`. */
const DE: Record<string, string> = {
	'libreworkspace.hardware.ram': 'Arbeitsspeicher',
	'libreworkspace.hardware.disk': 'Speicherplatz',
	'libreworkspace.hardware.shortfall': '{what}: benötigt {required}, frei {free}'
};
const tr = (key: string, vars: Record<string, string | number> = {}) =>
	(DE[key] ?? key).replace(/\{(\w+)\}/g, (_, name) => String(vars[name] ?? ''));

describe('describeShortfall', () => {
	it('names the resource and both figures', () => {
		expect(describeShortfall({ kind: 'ram', required_mb: 4000, free_mb: 800 }, tr)).toBe(
			'Arbeitsspeicher: benötigt 4 GB, frei 800 MB'
		);
		expect(describeShortfall({ kind: 'disk', required_mb: 1500, free_mb: 1000 }, tr)).toBe(
			'Speicherplatz: benötigt 1,5 GB, frei 1 GB'
		);
	});

	it('keeps small sizes in MB', () => {
		expect(formatMb(512)).toBe('512 MB');
	});
});
