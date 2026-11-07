/**
 * lw.js -- what a module's settings page talks to the portal through.
 *
 * The page runs in a sandboxed iframe without allow-same-origin, so it has an
 * opaque origin: no session cookie, no fetch to /api/v2, no access to the
 * portal's DOM. Everything goes over a MessagePort the portal transfers once,
 * right after the page loads, and every call is authorised again on the server.
 *
 * Usage:
 *
 *   <script src="_lw/lw.js"></script>
 *   <script>
 *     lw.ready.then(async (info) => {
 *       document.querySelector('h1').textContent = info.name;
 *       const config = await lw.getConfig();
 *     });
 *
 *     speichern.onclick = async () => {
 *       await lw.setConfig({ MCP_PORT: '8931' });
 *       const run = await lw.run('apply', { mode: 'soft' });
 *       run.onProgress((task) => { protokoll.textContent = task.log; });
 *       const result = await run.done;      // { exit_code, success, log }
 *     };
 *   </script>
 */
(function () {
	'use strict';

	var PROTOCOL = 1;
	// Everything but `run` is a single API call; if the portal has not answered
	// by then, something is wrong rather than slow.
	var TIMEOUT_MS = 15000;

	var port = null;
	var queued = [];
	var pending = {};
	var counter = 0;
	var runs = {};
	var info = null;

	function LwError(error) {
		var self = new Error((error && (error.detail || error.code)) || 'unbekannter Fehler');
		self.name = 'LwError';
		self.code = (error && error.code) || 'unknown_error';
		self.detail = error && error.detail;
		self.fields = error && error.fields;
		return self;
	}

	function send(message) {
		if (port) port.postMessage(message);
		else queued.push(message);
	}

	function request(method, params) {
		return new Promise(function (resolve, reject) {
			var id = 'r' + ++counter;
			var timer = setTimeout(function () {
				delete pending[id];
				reject(LwError({ code: 'timeout', detail: 'Das Portal hat nicht geantwortet.' }));
			}, TIMEOUT_MS);

			pending[id] = {
				resolve: function (value) {
					clearTimeout(timer);
					resolve(value);
				},
				reject: function (error) {
					clearTimeout(timer);
					reject(error);
				}
			};
			send({ lw: PROTOCOL, id: id, type: 'request', method: method, params: params || {} });
		});
	}

	function onResponse(message) {
		var entry = pending[message.id];
		if (!entry) return;
		delete pending[message.id];
		if (message.ok) entry.resolve(message.result);
		else entry.reject(LwError(message.error));
	}

	/** Progress of a queued action; the portal polls the task and forwards it. */
	function onEvent(message) {
		if (message.event !== 'task') return;
		var data = message.data || {};
		var run = runs[data.task_id];
		if (!run) return;

		run.listeners.forEach(function (listener) {
			try {
				listener(data);
			} catch (error) {
				console.error('lw: onProgress hat geworfen', error);
			}
		});

		if (data.status === 'completed') {
			delete runs[data.task_id];
			run.finish(data);
		} else if (data.status === 'lost') {
			delete runs[data.task_id];
			run.fail(LwError({ code: 'task_lost', detail: 'Die Aufgabe ist nicht mehr auffindbar.' }));
		}
	}

	function onPortMessage(event) {
		var message = event.data;
		if (!message || message.lw !== PROTOCOL) return;
		if (message.type === 'response') onResponse(message);
		else if (message.type === 'event') onEvent(message);
	}

	var resolveReady;
	var ready = new Promise(function (resolve) {
		resolveReady = resolve;
	});

	// The handshake is the only message that arrives on the window: it carries
	// the port everything else uses. It is sent with targetOrigin '*' because an
	// opaque origin cannot be addressed any other way -- which is why it carries
	// no secret, only the app id and the list of methods.
	window.addEventListener('message', function (event) {
		var message = event.data;
		if (!message || message.lw !== PROTOCOL || message.type !== 'init') return;
		if (port) return; // one handshake per page

		port = event.ports && event.ports[0];
		if (!port) return;
		port.onmessage = onPortMessage;
		port.start();

		info = {
			app_id: message.app_id,
			name: message.name,
			page: message.page,
			installed: message.installed,
			version: message.version,
			capabilities: message.capabilities || []
		};

		queued.splice(0).forEach(function (item) {
			port.postMessage(item);
		});
		resolveReady(info);
	});

	var lw = {
		protocol: PROTOCOL,
		ready: ready,

		/** What the portal knows about this app. Available after `ready`. */
		getInfo: function () {
			return info ? Promise.resolve(info) : ready;
		},

		/** The declared configuration keys with their current values. */
		getConfig: function () {
			return request('getConfig');
		},

		/**
		 * Write declared configuration keys. Sending an empty string for a
		 * secret keeps the stored value -- it was never sent to this page.
		 */
		setConfig: function (values) {
			return request('setConfig', { entries: values || {} });
		},

		/**
		 * Start a declared action. Resolves as soon as it is queued; the work
		 * itself runs as root in the server's task queue and can take minutes.
		 *
		 *   run.task_id            the queue file name
		 *   run.onProgress(cb)     called with {status, log, exit_code}
		 *   run.done               resolves when the task finished
		 */
		run: function (action, params) {
			return request('run', { action: action, params: params || {} }).then(function (result) {
				var listeners = [];
				var finish;
				var fail;
				var done = new Promise(function (resolve, reject) {
					finish = resolve;
					fail = reject;
				});

				runs[result.task_id] = { listeners: listeners, finish: finish, fail: fail };

				return {
					task_id: result.task_id,
					done: done,
					onProgress: function (listener) {
						if (typeof listener === 'function') listeners.push(listener);
						return this;
					}
				};
			});
		},

		/** Show a message in the portal, outside the frame. */
		notify: function (text, level) {
			return request('notify', { text: String(text), level: level || 'info' });
		},

		/** Ask the portal for a different frame height, in pixels. */
		resize: function (height) {
			return request('resize', { height: Math.round(height) });
		},

		/** Keep the frame as tall as the document. Call once after rendering. */
		autoResize: function () {
			var last = 0;
			var measure = function () {
				var height = Math.ceil(document.documentElement.scrollHeight);
				if (height && Math.abs(height - last) > 8) {
					last = height;
					lw.resize(height);
				}
			};
			measure();
			if (typeof ResizeObserver === 'function') {
				new ResizeObserver(measure).observe(document.documentElement);
			} else {
				setInterval(measure, 1000);
			}
		}
	};

	window.lw = lw;
})();
