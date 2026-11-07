import { describe, expect, it } from 'vitest';

import type { AppHealthState } from '#modules/libreworkspace/frontend/ws/api/client.ts';
import { healthLook } from './appHealth';

describe('healthLook', () => {
	it('names every state in German', () => {
		expect(healthLook('running').label).toBe('libreworkspace.health.running');
		expect(healthLook('degraded').label).toBe('libreworkspace.health.degraded');
		expect(healthLook('stopped').label).toBe('libreworkspace.health.stopped');
		expect(healthLook('failed').label).toBe('libreworkspace.health.failed');
	});

	it('only raises the alarm when something is wrong', () => {
		expect(healthLook('running').alarming).toBe(false);
		expect(healthLook('unknown').alarming).toBe(false);
		expect(healthLook('stopped').alarming).toBe(true);
		expect(healthLook('failed').alarming).toBe(true);
	});

	it('treats a state it does not know as unknown', () => {
		expect(healthLook('exploded' as AppHealthState).label).toBe('libreworkspace.health.unknown');
	});
});
