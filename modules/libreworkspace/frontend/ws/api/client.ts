/**
 * Thin fetch wrapper for the websuite API.
 *
 * Übernommen aus dem WebSuite-Frontend. In modulstack.app spricht der Browser nie
 * mit der Erweiterung selbst: `/api/libreworkspace/v2/…` ist der Durchgang im
 * Backend dieses Moduls, der prüft, wer was darf, und mit dem Schlüssel
 * weiterreicht (`modules/libreworkspace/backend/api.py`).
 */

import { csrfToken } from '#core/api/csrf.ts';

const BASE = '/api/libreworkspace/v2';
const UNSAFE = new Set(['POST', 'PUT', 'PATCH', 'DELETE']);

export class ApiError extends Error {
	constructor(
		readonly code: string,
		readonly status: number,
		readonly detail?: string,
		readonly fields?: Record<string, string[]>,
		/** The whole error object, for codes that carry more than a detail. */
		readonly body: Record<string, unknown> = {}
	) {
		super(detail ?? code);
		this.name = 'ApiError';
	}
}

/** Das CSRF-Zeichen von modulstack.app - die Erweiterung selbst hat keine Sitzung. */
export async function ensureCsrfToken(): Promise<string> {
	return csrfToken();
}

/** Fehler der Erweiterung (`{error: {code, detail}}`) oder von modulstack.app (`{detail}`). */
function errorOf(payload: unknown): { code?: string; detail?: string; fields?: Record<string, string[]> } {
	const body = payload as { error?: Record<string, unknown>; detail?: unknown } | null;
	if (body?.error) return body.error as { code?: string; detail?: string };
	return { detail: body?.detail === undefined ? undefined : String(body.detail) };
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
	const headers: Record<string, string> = { Accept: 'application/json' };

	if (UNSAFE.has(method)) {
		headers['X-CSRFToken'] = await ensureCsrfToken();
		if (body !== undefined) headers['Content-Type'] = 'application/json';
	}

	const response = await fetch(`${BASE}${path}`, {
		method,
		headers,
		credentials: 'same-origin',
		body: body === undefined ? undefined : JSON.stringify(body)
	});

	const payload = response.status === 204 ? null : await response.json().catch(() => null);

	if (!response.ok) {
		const err = errorOf(payload);
		if (!err.code && !err.detail && response.status === 404) throw outdated();
		throw new ApiError(err.code ?? 'unknown_error', response.status, err.detail, err.fields, err);
	}

	return payload as T;
}

/**
 * Ein 404 ohne Fehlerobjekt kommt nicht aus einem Endpunkt, sondern daher, dass
 * es ihn nicht gibt: die Erweiterung auf dem Server ist älter als das Modul.
 * Ein „not_found“ eines Endpunkts (Benutzer gibt es nicht) trägt einen Code.
 * Der Text ist ein Schlüssel - übersetzt wird beim Anzeigen (`t(e.detail)`),
 * denn diese Datei läuft auch in Tests ohne Svelte.
 */
function outdated(): ApiError {
	return new ApiError('extension_outdated', 404, 'libreworkspace.ws.api.outdated');

}

/** Multipart variant, for the optional icon upload on a tile. */
async function sendForm<T>(method: string, path: string, form: FormData): Promise<T> {
	const response = await fetch(`${BASE}${path}`, {
		method,
		headers: { Accept: 'application/json', 'X-CSRFToken': await ensureCsrfToken() },
		credentials: 'same-origin',
		body: form
	});

	const payload = response.status === 204 ? null : await response.json().catch(() => null);
	if (!response.ok) {
		const err = errorOf(payload);
		if (!err.code && !err.detail && response.status === 404) throw outdated();
		throw new ApiError(err.code ?? 'unknown_error', response.status, err.detail, err.fields);
	}
	return payload as T;
}

export const api = {
	get: <T>(path: string) => request<T>('GET', path),
	post: <T>(path: string, body?: unknown) => request<T>('POST', path, body),
	patch: <T>(path: string, body?: unknown) => request<T>('PATCH', path, body),
	put: <T>(path: string, body?: unknown) => request<T>('PUT', path, body),
	del: <T>(path: string) => request<T>('DELETE', path),
	postForm: <T>(path: string, form: FormData) => sendForm<T>('POST', path, form),
	patchForm: <T>(path: string, form: FormData) => sendForm<T>('PATCH', path, form)
};

export interface SessionUser {
	username: string;
	display_name: string;
	first_name: string;
	last_name: string;
	mail: string;
	is_superuser: boolean;
	is_staff: boolean;
}

export interface Session {
	authenticated: boolean;
	user: SessionUser | null;
	permissions: { system_admin: boolean; user_admin: boolean; only_user_admin: boolean };
	configured: boolean;
	language: string;
	login_options: {
		ldap_enabled: boolean;
		disable_password_forgot: boolean;
		blocking_message: string | null;
	};
	/** Where the old portal answers (from Caddy); null when unknown. */
	classic_portal_url: string | null;
}

export const getSession = () => api.get<Session>('/auth/session/');

// --------------------------------------------------------------------------- //
// Branding
// --------------------------------------------------------------------------- //

export interface Branding {
	portal_title: string;
	logo_url: string | null;
	primary_color: string;
	secondary_color: string;
	forced_theme: 'dark' | 'light' | null;
	hide_about: boolean;
	version: string | null;
}

export const getBranding = () => api.get<Branding>('/branding/');

// --------------------------------------------------------------------------- //
// Portal tiles
// --------------------------------------------------------------------------- //

export interface Card {
	id: number;
	title: string;
	description: string;
	link: string;
	icon_url: string;
	order: number;
	is_active: boolean;
	is_system: boolean;
	groups: string;
	disable_iframe: boolean;
	/** The installed app this tile opens, matched by host; null for a plain link. */
	app_id?: string | null;
}

export interface CardsResponse {
	cards: Card[];
	can_add: boolean;
}

export const getCards = (includeHidden = false) =>
	api.get<CardsResponse>(`/dashboard/cards/${includeHidden ? '?include_hidden=1' : ''}`);

export interface NewCard {
	title: string;
	link: string;
	description?: string;
	icon_url?: string;
}

export const createCard = (card: NewCard) => api.post<Card>('/dashboard/cards/', card);

// --------------------------------------------------------------------------- //
// Footer metrics
// --------------------------------------------------------------------------- //

export interface Disk {
	name: string;
	mountpoint: string;
	used_bytes: number;
	total_bytes: number;
	used_gib: number;
	total_gib: number;
	used_percent: number;
}

export interface SystemStatus {
	/** Share of busy CPU time since the previous poll, not the load average. */
	cpu_percent: number | null;
	ram: { percent: number; used_gib: number; total_gib: number } | null;
	disks: Disk[];
	primary_disk: Disk | null;
}

export const getStatus = () => api.get<SystemStatus>('/status/');

// --------------------------------------------------------------------------- //
// Login
// --------------------------------------------------------------------------- //

export interface TotpDevice {
	id: number;
	name: string;
}

export type LoginResult =
	| { status: 'ok' }
	| { status: '2fa_required'; methods: string[]; totp_devices: TotpDevice[]; expires_in: number }
	| { status: '2fa_setup_required'; setup_url: string };

export const login = (username: string, password: string) =>
	api.post<LoginResult>('/auth/login/', { username, password });

export const loginTotp = (device_id: number, code: string) =>
	api.post<{ status: 'ok' }>('/auth/login/totp/', { device_id, code });

export const logout = () => api.post<null>('/auth/logout/');

export const createCardWithIcon = (form: FormData) => api.postForm<Card>('/dashboard/cards/', form);

export const updateCardWithIcon = (id: number, form: FormData) =>
	api.patchForm<Card>(`/dashboard/cards/${id}/`, form);

export const deleteCard = (id: number) => api.del<null>(`/dashboard/cards/${id}/`);

/** Sends the full sequence; the server assigns a dense 1..n order. */
export const reorderCards = (ids: number[]) =>
	api.post<{ ids: number[] }>('/dashboard/cards/order/', { ids });

// --------------------------------------------------------------------------- //
// Footer settings
// --------------------------------------------------------------------------- //

export interface FooterLink {
	label: string;
	url: string;
}

export interface SupportEntry {
	label: string;
	url: string;
	contact: string;
	email: string;
	phone: string;
	hours: string;
}

export interface FooterSettings {
	support: SupportEntry;
	links: FooterLink[];
	can_edit: boolean;
}

export const getFooter = () => api.get<FooterSettings>('/footer/');

export const saveFooter = (settings: { support: SupportEntry; links: FooterLink[] }) =>
	api.put<FooterSettings>('/footer/', settings);

// --------------------------------------------------------------------------- //
// Modules and addons
// --------------------------------------------------------------------------- //

export type AppAction = 'install' | 'uninstall' | 'update' | 'rebuild';

export interface InstallableApp {
	id: string;
	name: string;
	description: string;
	source: 'module' | 'addon';
	installed: boolean;
	system_module: boolean;
	automatic_updates: boolean;
	author: string;
	/** Only addons have one; a module's conf "url" is a subdomain, not a page. */
	homepage: string;
	version: string;
	icon_url: string;
	ram_mb: number | null;
	disk_mb: number | null;
	actions: AppAction[];
	/** The module directory exists locally, so its scripts can be shown -- installed or not. */
	has_files: boolean;
	/** /root/<id> exists: docker-compose.yml, .env and the service's data live there. */
	has_instance: boolean;
	/** The module ships settings pages of its own under portal/. */
	has_portal: boolean;
	/** Generated by the portal itself, so its definition may be deleted again. */
	custom_app: boolean;
	/** A queued or running task belongs to this app; further actions are blocked. */
	busy: boolean;
	/** Outcome of the app's most recent finished task, if there was one. */
	last_task: { filename: string; exit_code: number; success: boolean } | null;
}

export interface AppsResponse {
	apps: InstallableApp[];
	installed_count: number;
	can_manage: boolean;
	catalog_loaded: boolean;
	catalog_error: string | null;
}

/**
 * Without `loadCatalog` only the locally present modules come back, which is
 * instant. Pulling the repository catalogue runs apt once per package and
 * fetches every homepage for a favicon -- around 18 seconds cold.
 */
export const getApps = (loadCatalog = false) =>
	api.get<AppsResponse>(`/apps/${loadCatalog ? '?load_catalog=1' : ''}`);

// --------------------------------------------------------------------------- //
// An app's files
// --------------------------------------------------------------------------- //

export interface AppFile {
	path: string;
	size: number;
	executable: boolean;
}

export interface AppFileContent {
	path: string;
	root: AppRootId;
	size: number;
	binary: boolean;
	truncated?: boolean;
	content: string;
	/** Null for binary and oversized files, which are never sent. */
	sha256: string | null;
	writable: boolean;
	/** The administrator has edited this file; the shipped version is kept. */
	overlay: boolean;
}

export interface AppDirEntry {
	name: string;
	path: string;
	kind: 'file' | 'dir';
	size?: number;
	executable?: boolean;
}

export interface AppDirListing {
	id: string;
	root: AppRootId;
	dir: string;
	entries: AppDirEntry[];
	/** The folder holds more entries than the listing returns. */
	truncated: boolean;
}

/** The whole module tree at once. Only the module root may be walked. */
export const getAppFiles = (appId: string, root: AppRootId = 'module') =>
	api.get<{ id: string; files: AppFile[] }>(`/apps/${appId}/files/?root=${root}`);

export const getAppFile = (appId: string, path: string, root: AppRootId = 'module') =>
	api.get<AppFileContent>(`/apps/${appId}/files/?root=${root}&path=${encodeURIComponent(path)}`);

/**
 * One level of a root. Used for the instance directory, which is a symlink to
 * the whole service on several modules -- walking it is not an option.
 */
export const getAppDir = (appId: string, root: AppRootId, dir = '') =>
	api.get<AppDirListing>(`/apps/${appId}/files/?root=${root}&dir=${encodeURIComponent(dir)}`);

/**
 * `expected_sha256` is what the editor loaded. The server refuses with
 * `stale_content` when the file changed in the meantime, rather than dropping
 * the other change silently.
 */
export const saveAppFile = (
	appId: string,
	body: { root: AppRootId; path: string; content: string; expected_sha256?: string | null }
) =>
	api.put<{ path: string; root: AppRootId; size: number; sha256: string; overlay: boolean }>(
		`/apps/${appId}/files/`,
		body
	);

/** Put every recorded edit back into the module directory, after a package update. */
export const applyOverlay = (appId: string) =>
	api.post<{ applied: string[] }>(`/apps/${appId}/overlay/`);

/** Restore the version that shipped with the module. */
export const resetAppFile = (appId: string, path: string) =>
	api.del<{ path: string; restored: boolean }>(
		`/apps/${appId}/overlay/?path=${encodeURIComponent(path)}`
	);

// --------------------------------------------------------------------------- //
// One app in full -- what the app window is built from
// --------------------------------------------------------------------------- //

export type AppRootId = 'module' | 'instance';

export interface AppRoot {
	id: AppRootId;
	label: string;
	path: string;
	exists: boolean;
	writable: boolean;
	/** Whether the whole tree may be listed at once. */
	recursive: boolean;
}

export interface AppPortalPage {
	id: string;
	title: string;
	height: number | null;
}

export interface AppDetail extends InstallableApp {
	domain: { labels: string[]; full: string[]; editable: boolean };
	roots: AppRoot[];
	env: { available: boolean; root: AppRootId; path: string; source: string } | null;
	compose: { root: AppRootId; path: string } | null;
	db_admin: { label: string; url: string } | null;
	portal: {
		manifest_version: number;
		pages: AppPortalPage[];
		actions: { id: string; title: string; description: string }[];
		has_config: boolean;
	} | null;
	/** The module ships a manifest the portal could not read; shown to the admin. */
	manifest_error: string | null;
	overlay: { files: string[]; drift: string[] };
	/** A queued or running task of this app, so the window can follow it. */
	task: TaskSummary | null;
}

export const getApp = (appId: string) => api.get<AppDetail>(`/apps/${appId}/`);

// --------------------------------------------------------------------------- //
// Apps of one's own
// --------------------------------------------------------------------------- //

export interface CustomAppSpec {
	id: string;
	name: string;
	description: string;
	author?: string;
	source: 'compose' | 'git';
	/** source = 'compose': the file's content, taken over unchanged. */
	compose?: string;
	git_url?: string;
	git_ref?: string;
	git_path?: string;
	git_token?: string;
	/**
	 * Without an address the containers run but get neither a reverse proxy nor
	 * a desktop tile -- the tile sweep reads the Caddyfile.
	 */
	expose?: boolean;
	subdomain?: string;
	port?: number | null;
	ram_mb?: number;
	disk_mb?: number;
	disable_iframe?: boolean;
}

/**
 * Writes the module directory and answers with the new app. Nothing is
 * installed yet -- that happens in the app's own window.
 */
export const createCustomApp = (spec: CustomAppSpec) => api.post<AppDetail>('/apps/', spec);

/** Removes a generated app's definition. Only works while it is not installed. */
export const deleteApp = (appId: string) =>
	api.del<{ app_id: string; deleted: boolean; task: TaskSummary | null }>(`/apps/${appId}/`);

// --------------------------------------------------------------------------- //
// The app's settings file
// --------------------------------------------------------------------------- //

export interface EnvEntry {
	key: string;
	label: string;
	type: 'string' | 'int' | 'bool' | 'enum';
	comment: string | null;
	/** Secrets are never sent; the field offers to replace them instead. */
	secret: boolean;
	value: string | null;
	has_value: boolean;
	missing?: boolean;
	values?: string[];
	min?: number;
	max?: number;
	max_length?: number;
}

export interface AppEnv {
	root: AppRootId;
	path: string;
	/** 'instance', 'manifest', or 'template' for an app that is not installed yet. */
	source: string;
	exists: boolean;
	writable: boolean;
	allow_new: boolean;
	entries: EnvEntry[];
}

export const getAppEnv = (appId: string) => api.get<AppEnv>(`/apps/${appId}/env/`);

/** Only send what changed. An empty value for a secret keeps the stored one. */
export const saveAppEnv = (appId: string, entries: { key: string; value: string }[]) =>
	api.put<AppEnv>(`/apps/${appId}/env/`, { entries });

// --------------------------------------------------------------------------- //
// Containers
// --------------------------------------------------------------------------- //

export interface DockerService {
	name: string;
	container: string;
	image: string;
	state: string;
	status: string;
	ports: string;
	/** Version der Software: Tag des Images, sonst sein Label (`version_source`). Leer: unbekannt. */
	version: string;
	version_source: '' | 'tag' | 'label';
	/** Laufzeiten aus der Umgebung des Images, etwa Node.js 24.14.0. */
	runtimes: { name: string; version: string }[];
}

export interface DockerStatus {
	root: AppRootId;
	path: string;
	compose_path: string;
	services: DockerService[];
	error: string | null;
}

export const getAppDocker = (appId: string) => api.get<DockerStatus>(`/apps/${appId}/docker/`);

export const getAppDockerLog = (appId: string, service: string, tail = 200) =>
	api.get<{ service: string; log: string; error: string | null }>(
		`/apps/${appId}/docker/?service=${encodeURIComponent(service)}&tail=${tail}`
	);

// --------------------------------------------------------------------------- //
// A module's own settings pages
// --------------------------------------------------------------------------- //

export interface PortalSession {
	token: string;
	expires_in: number;
	/** Already complete; hand it straight to the iframe. */
	url: string;
	page: { id: string; title: string; height: number | null };
}

export const openPortalSession = (appId: string, page: string) =>
	api.post<PortalSession>(`/apps/${appId}/portal/session/`, { page });

export const runPortalAction = (
	appId: string,
	action: string,
	params: Record<string, unknown> = {}
) =>
	api.post<{ app_id: string; action: string; task: TaskSummary | null }>(
		`/apps/${appId}/portal/action/`,
		{ action, params }
	);

export const getPortalConfig = (appId: string) =>
	api.get<{ path: string; root: AppRootId; entries: EnvEntry[] }>(`/apps/${appId}/portal/config/`);

export const savePortalConfig = (appId: string, entries: Record<string, string>) =>
	api.put<{ path: string; root: AppRootId; entries: EnvEntry[]; task: TaskSummary | null }>(
		`/apps/${appId}/portal/config/`,
		{ entries }
	);

// --------------------------------------------------------------------------- //
// App actions and the task queue
// --------------------------------------------------------------------------- //

export type TaskStatus = 'queued' | 'running' | 'completed';

export interface TaskSummary {
	/** The queue file name; also the id used to fetch details. */
	id: string;
	name: string;
	status: TaskStatus;
	/** Only set once the task finished. */
	success: boolean | null;
	created_at: string | null;
	/** 'app' for anything the portal triggered, 'system' for backups and updates. */
	kind: 'app' | 'system';
	app_id: string | null;
	/** Stopped through the WebSuite rather than finished on its own. */
	cancelled: boolean;
}

export interface TaskDetail {
	id: string;
	status: TaskStatus;
	log: string;
	exit_code: number | null;
	success: boolean | null;
	start_time: string | null;
	end_time: string | null;
	/** Minutes, as the old portal writes it. */
	duration: string | null;
	cancelled: boolean;
	/** Wartet ungewöhnlich lange, während nichts läuft (`queue_health.py`). */
	stalled?: boolean;
}

export interface AppActionResult {
	app_id: string;
	action: AppAction;
	/** Null when the task was gone before the response was written. */
	task: TaskSummary | null;
}

/**
 * Queues the action. Answers 202 -- the work runs in the server's task queue,
 * which takes minutes; follow it through the task endpoints.
 */
export const runAppAction = (appId: string, action: AppAction, force = false) =>
	api.post<AppActionResult>(`/apps/${appId}/action/`, force ? { action, force } : { action });

/** What the server lacks for an app; part of a 409 `hardware_insufficient`. */
export interface HardwareShortfall {
	kind: 'ram' | 'disk';
	required_mb: number;
	free_mb: number;
}

export type AppHealthState = 'running' | 'degraded' | 'stopped' | 'failed' | 'unknown';

export interface AppHealthPart {
	name: string;
	kind: 'container' | 'service';
	state: string;
	status?: string;
}

export interface AppHealth {
	health: AppHealthState;
	detail: AppHealthPart[];
}

/** Run state of every installed app; the server caches it for 15 seconds. */
export const getAppHealth = () => api.get<{ apps: Record<string, AppHealth> }>('/apps/health/');

export const getTasks = () => api.get<{ tasks: TaskSummary[] }>('/tasks/');

export const getTask = (id: string) => api.get<TaskDetail>(`/tasks/${encodeURIComponent(id)}/`);

/**
 * Stops a queued or running task. A running one is terminated with all its
 * processes; the queue records it as failed and moves on to the next task.
 */
export const cancelTask = (id: string) =>
	api.post<{ id: string; previous_status: TaskStatus; cancelled: true }>(
		`/tasks/${encodeURIComponent(id)}/cancel/`
	);

// --------------------------------------------------------------------------- //
// First-time setup
// --------------------------------------------------------------------------- //

export type SetupApp = 'nextcloud' | 'desktop' | 'matrix' | 'jitsi' | 'xfce' | 'mail';
export type SetupOffice = 'collabora' | 'onlyoffice' | '';
export type SetupAccess = 'local' | 'public' | 'lite_port' | 'lite_domain';

export interface SetupCatalogEntry {
	id: string;
	ram_mb: number;
	disk_mb: number;
	subdomains: string[];
}

export interface SetupSystem {
	hostname: string;
	ip: string;
	cpus: number;
	ram_mb: number;
	disk_free_mb: number;
	internet: boolean;
}

export type SetupState =
	| { configured: true }
	| {
			configured: false;
			/** A run (new or classic installer) already began on this server. */
			started: boolean;
			/** This browser session entered the setup code. */
			verified: boolean;
			dry_run: boolean;
			system: SetupSystem;
			apps: SetupCatalogEntry[];
			base: { ram_mb: number; disk_mb: number };
			subdomains: string[];
			/** Only for the browser on the server's own screen. */
			code: string | null;
	  };

export interface SetupConfig {
	language: 'de' | 'en';
	apps: SetupApp[];
	office: SetupOffice;
	access: SetupAccess;
	domain: string;
	portal_domain: string;
	root_domain: string;
}

export type SetupStepState = 'done' | 'warning' | 'running' | 'failed' | 'pending';

export interface SetupProgress {
	status: 'idle' | 'running' | 'failed' | 'done';
	steps: { id: string; state: SetupStepState }[];
	current?: string | null;
	elapsed?: number;
	rebooting?: boolean;
	/** Steps that ended with an error but the installation carried on. */
	warnings?: string[];
	dry_run?: boolean;
	config?: SetupConfig;
	access?: {
		/** The WebSuite. */
		portal_url: string;
		/** The old Libre Workspace portal, still reachable. */
		classic_url: string;
		username: string;
		apps: { id: string; url: string }[];
		local: boolean;
		ip: string;
		etc_hosts?: string;
		cert_url?: string;
	};
	/** Only for the session that entered the setup code. */
	log_tail?: string;
}

export interface SetupCheck {
	ok: boolean;
	fields: Record<string, string>;
	password_message: string;
}

export interface SetupDnsRecord {
	/** As entered at the provider: "@" (the domain itself) or "*" (every subdomain). */
	host: '@' | '*';
	/** Full name, e.g. "*.meine-firma.de". */
	name: string;
	type: 'A' | 'AAAA' | 'MX';
	expected: string;
	found: string[];
	state: 'ok' | 'wrong' | 'missing';
	/** MX only. */
	priority?: number;
}

export interface SetupDnsResult {
	/** Public addresses of this server; empty when they could not be determined. */
	ipv4: string;
	ipv6: string;
	records: SetupDnsRecord[];
}

export const getSetupState = () => api.get<SetupState>('/setup/state/');

export const verifySetupCode = (code: string) =>
	api.post<{ verified: boolean }>('/setup/verify-code/', { code });

export const checkSetup = (config: SetupConfig, password?: string) =>
	api.post<SetupCheck>('/setup/check/', password === undefined ? config : { ...config, password });

export const checkSetupDns = (domain: string, apps: SetupApp[]) =>
	api.post<SetupDnsResult>('/setup/dns-check/', { domain, apps });

/** Starts the installation. Answers 202 with the first progress snapshot. */
export const startSetup = (config: SetupConfig, password: string) =>
	api.post<SetupProgress>('/setup/start/', { ...config, password });

export const getSetupProgress = () => api.get<SetupProgress>('/setup/progress/');

/** Development only (dry run): allow another simulated run. */
export const resetSetup = () => api.post<{ reset: boolean }>('/setup/reset/');

/** Switch the nightly update of one app on or off. */
export const setAppAutoUpdates = (appId: string, enabled: boolean) =>
	api.post<{ app_id: string; automatic_updates: boolean }>(`/apps/${appId}/auto-updates/`, {
		enabled
	});

// ---------------------------------------------------------------- Benutzer und Gruppen
// Samba AD von Libre Workspace, über die Erweiterung (`views_idm.py`). Nur für Administratoren.

export interface DirectoryUser {
	cn: string;
	username: string;
	first_name: string;
	last_name: string;
	display_name: string;
	mail: string;
	enabled: boolean;
	admin: boolean;
	user_admin: boolean;
	/** Gruppen ohne die des Systems. */
	groups: string[];
	/** Administrator und Systembenutzer: nicht löschen, nicht abschalten. */
	protected: boolean;
}

export interface NewDirectoryUser {
	username: string;
	password: string;
	first_name?: string;
	last_name?: string;
	mail?: string;
	admin?: boolean;
	user_admin?: boolean;
	groups?: string[];
}

export type DirectoryUserChange = Partial<
	Pick<DirectoryUser, 'first_name' | 'last_name' | 'display_name' | 'mail' | 'enabled' | 'admin' | 'user_admin'>
>;

export interface DirectoryGroup {
	cn: string;
	description: string;
	/** Neue Benutzer kommen automatisch hinein. */
	default_group: boolean;
	members: string[];
	/** Administratoren-Gruppen: Mitglieder über „Administrator“ am Benutzer. */
	privileged: boolean;
}

const seg = (value: string) => encodeURIComponent(value);

export const getUsers = () => api.get<{ users: DirectoryUser[] }>('/users/');
export const createUser = (user: NewDirectoryUser) => api.post<DirectoryUser>('/users/', user);
export const updateUser = (cn: string, change: DirectoryUserChange) =>
	api.patch<DirectoryUser>(`/users/${seg(cn)}/`, change);
export const deleteUser = (cn: string) => api.del<null>(`/users/${seg(cn)}/`);
export const setUserPassword = (cn: string, password: string) =>
	api.post<null>(`/users/${seg(cn)}/password/`, { password });
export const setUserGroups = (cn: string, groups: string[]) =>
	api.put<DirectoryUser>(`/users/${seg(cn)}/groups/`, { groups });

export const getGroups = () => api.get<{ groups: DirectoryGroup[] }>('/groups/');
export const createGroup = (group: { cn: string; description?: string; default_group?: boolean }) =>
	api.post<DirectoryGroup>('/groups/', group);
export const updateGroup = (cn: string, change: { description?: string; default_group?: boolean }) =>
	api.patch<DirectoryGroup>(`/groups/${seg(cn)}/`, change);
export const deleteGroup = (cn: string) => api.del<null>(`/groups/${seg(cn)}/`);
export const setGroupMembers = (cn: string, members: string[]) =>
	api.put<DirectoryGroup>(`/groups/${seg(cn)}/members/`, { members });
