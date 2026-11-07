import { ApiError, type HardwareShortfall } from '#modules/libreworkspace/frontend/ws/api/client.ts';

export interface HardwareWarning {
	shortfalls: HardwareShortfall[];
	/** False when the administrator has disabled dangerous functions. */
	canForce: boolean;
}

/** The hardware warning inside an install error, or null for any other error. */
export function hardwareWarning(error: unknown): HardwareWarning | null {
	if (!(error instanceof ApiError) || error.code !== 'hardware_insufficient') return null;
	const shortfalls = Array.isArray(error.body.shortfalls)
		? (error.body.shortfalls as HardwareShortfall[])
		: [];
	return { shortfalls, canForce: error.body.can_force !== false };
}

/** "1,5 GB" or "800 MB", with 1 GB = 1000 MB like the sizes in the app overview. */
export function formatMb(mb: number): string {
	if (mb >= 1000) {
		const gb = Math.round(mb / 100) / 10;
		return `${gb.toLocaleString('de-DE')} GB`;
	}
	return `${mb} MB`;
}

/** Übersetzt einen Schlüssel - `t` aus `#core/i18n/i18n.svelte.ts`; hier als Parameter, damit die Datei ohne Svelte testbar bleibt. */
export type Translate = (key: string, vars?: Record<string, string | number>) => string;

export function describeShortfall(shortfall: HardwareShortfall, t: Translate): string {
	const what = t(shortfall.kind === 'ram' ? 'libreworkspace.hardware.ram' : 'libreworkspace.hardware.disk');
	return t('libreworkspace.hardware.shortfall', { what, required: formatMb(shortfall.required_mb), free: formatMb(shortfall.free_mb) });
}
