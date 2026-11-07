/**
 * Administration menu, taken verbatim from planung/portal.md.
 *
 * Nothing here is wired up yet -- this stage delivers structure and layout
 * only. Keep this file the single place the tree is defined, so a change to
 * portal.md turns into one edit here.
 *
 * Spelling of the descriptions was corrected against portal.md because these
 * strings are shown in the interface.
 */

export interface LegacyPage {
	/** Path in the old portal, relative to the same host. */
	path: string;
	/** What the page is called there -- the naming often differs from ours. */
	label: string;
}

export interface AdminItem {
	id: string;
	label: string;
	description?: string;
	/**
	 * The matching page in the old portal, offered as a link until the websuite
	 * replaces it. Left out where the old portal has no counterpart.
	 */
	legacy?: LegacyPage;
}

export interface AdminArea {
	id: string;
	label: string;
	items: AdminItem[];
}

export const ADMIN_AREAS: AdminArea[] = [
	{
		id: 'dashboard',
		label: 'libreworkspace.admin.dashboard',
		items: [
			{
				id: 'tiles',
				label: 'libreworkspace.admin.tiles',
				legacy: { path: '/app_dashboard_entries', label: 'Kacheln' }
			},
			// The footer is new in the websuite; the old portal has nothing like it.
			{ id: 'footer', label: 'libreworkspace.admin.footer' }
		]
	},
	{
		id: 'apps',
		label: 'libreworkspace.admin.apps',
		items: [
			{
				id: 'installed',
				label: 'libreworkspace.admin.installed',
				description: 'libreworkspace.admin.installed.hint',
				legacy: { path: '/unix/module_management', label: 'Modulverwaltung' }
			},
			{
				id: 'store',
				label: 'libreworkspace.admin.store',
				description: 'libreworkspace.admin.store.hint',
				legacy: { path: '/addon_center/', label: 'Addon-Center' }
			}
		]
	},
	{
		id: 'users',
		label: 'libreworkspace.admin.users',
		items: [
			{
				id: 'users',
				label: 'libreworkspace.admin.users',
				legacy: { path: '/idm/user_overview', label: 'Benutzerübersicht' }
			},
			{
				id: 'groups',
				label: 'libreworkspace.admin.groups',
				description: 'libreworkspace.admin.groups.hint',
				legacy: { path: '/idm/group_overview', label: 'Gruppenübersicht' }
			},
			// Tags do not exist in the old portal, so there is nothing to link to.
			{
				id: 'tags',
				label: 'libreworkspace.admin.tags',
				description: 'libreworkspace.admin.tags.hint'
			}
		]
	},
	{
		id: 'system-administration',
		label: 'libreworkspace.admin.systemAdministration',
		// The task centre is not a setting: it lives in the footer, where it is
		// reachable while an installation runs in another window.
		items: [
			{
				id: 'backups',
				label: 'libreworkspace.admin.backups',
				legacy: { path: '/unix/backup_settings', label: 'Backup-Einstellungen' }
			},
			{
				id: 'data-transfer',
				label: 'libreworkspace.admin.dataTransfer',
				legacy: { path: '/unix/data_management', label: 'Datenverwaltung' }
			},
			{
				id: 'file-explorer',
				label: 'libreworkspace.admin.fileExplorer',
				legacy: { path: '/unix/file_explorer', label: 'Dateiexplorer' }
			}
		]
	},
	{
		id: 'system-configuration',
		label: 'libreworkspace.admin.systemConfiguration',
		// portal.md lists no sub-entries yet; an honest empty state beats invented ones.
		items: []
	}
];
