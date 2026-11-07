import { getAppHealth, type AppHealth } from '#modules/libreworkspace/frontend/ws/api/client.ts';

/**
 * Run state of the installed apps, shared by the app list, the app window and
 * the desktop tiles.
 *
 * Polls only while at least one of them is on screen: each view calls watch()
 * from an $effect and gets the release function back as its cleanup. The server
 * answers from a 15-second cache, so several views cost one docker call.
 */
const POLL_MS = 30_000;

class AppHealthStore {
	apps = $state<Record<string, AppHealth>>({});

	private watchers = 0;
	private timer: ReturnType<typeof setTimeout> | undefined;

	of(appId: string | null | undefined): AppHealth | undefined {
		return appId ? this.apps[appId] : undefined;
	}

	watch(): () => void {
		this.watchers += 1;
		if (this.watchers === 1) void this.refresh();
		return () => {
			this.watchers -= 1;
			if (this.watchers === 0) clearTimeout(this.timer);
		};
	}

	async refresh() {
		clearTimeout(this.timer);
		try {
			this.apps = (await getAppHealth()).apps;
		} catch {
			// Signed out, or an older server without the endpoint: show nothing.
		}
		if (this.watchers > 0) this.timer = setTimeout(() => void this.refresh(), POLL_MS);
	}
}

export const appHealth = new AppHealthStore();
