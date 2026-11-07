import type { AppHealthState } from '#modules/libreworkspace/frontend/ws/api/client.ts';

export interface HealthLook {
	label: string;
	/** Tailwind classes for the dot. */
	dot: string;
	/** Worth a mark on a desktop tile, which stays quiet while all is well. */
	alarming: boolean;
}

const LOOKS: Record<AppHealthState, HealthLook> = {
	running: { label: 'libreworkspace.health.running', dot: 'bg-emerald-500', alarming: false },
	degraded: { label: 'libreworkspace.health.degraded', dot: 'bg-amber-500', alarming: true },
	stopped: { label: 'libreworkspace.health.stopped', dot: 'bg-zinc-400', alarming: true },
	failed: { label: 'libreworkspace.health.failed', dot: 'bg-red-500', alarming: true },
	unknown: { label: 'libreworkspace.health.unknown', dot: 'bg-zinc-300 dark:bg-zinc-600', alarming: false }
};

export function healthLook(state: AppHealthState): HealthLook {
	return LOOKS[state] ?? LOOKS.unknown;
}
