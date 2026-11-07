<script lang="ts">
  import { onMount, untrack } from 'svelte';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { windowManager } from '#core/shell/windowManager.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { ManagedWindow, RegisteredWindow, WindowAction } from '#core/shell/windows.ts';
  import { fits, layout, targetRect, zoneRect } from '../lib/snap';
  import { snapState } from '../lib/snapState.svelte';
  import { desktopState } from '../lib/desktopState.svelte';
  import { toStored } from '../lib/persist';
  import { cycleWindow, isChord, isEditable, matchShortcut, nudge, type ShortcutAction } from '../lib/shortcuts';
  import SnapThumb from './SnapThumb.svelte';
  import ShortcutsDialog from './ShortcutsDialog.svelte';
  import Window from './Window.svelte';

  /**
   * Die Fensterebene - Steckplatz `overlay`.
   *
   * Im WebSuite-Frontend stand hier eine feste Liste (`admin | iframe | app |
   * tasks`); hier sucht die Ebene die Komponente jeder Art in der Registry. Ein
   * neues Modul bringt seine Fenster mit, ohne diese Datei anzufassen.
   *
   * Die Ebene liegt unter der Kopfzeile (`top-12`, `z-[45]`): über dem
   * Seiteninhalt samt der Speicherleiste der Einstellungen (`z-40`), unter der
   * Kopfzeile (`z-50`) und den Dialogen. Sie selbst fängt keine Klicks ab
   * (`pointer-events-none`), nur ihre Fenster.
   *
   * Seit 0.4 auch: die Fenster des Kontos laden und speichern (`desktopState`), die Tastenkürzel
   * (`lib/shortcuts.ts`, auch aus dem Rahmen einer Seite weitergereicht), der Fokus beim Öffnen und
   * Schließen und eine Ansage für Bildschirmleser.
   */

  let ebene = $state<HTMLElement | null>(null);

  /** Wohin das gezogene Fenster beim Loslassen ginge - gezeichnet hinter ihm, über allen anderen. */
  const vorschau = $derived.by(() => {
    const drag = snapState.drag;
    if (!drag?.target || !ebene) return null;
    const box = ebene.getBoundingClientRect();
    return {
      rect: targetRect(drag.target, { width: box.width, height: box.height }),
      z: windowManager.get(drag.id)?.z ?? 0
    };
  });

  // Ein geschlossenes Fenster vergisst, wo es angedockt war.
  $effect(() => {
    const offen = new Set(windowManager.all.map((w) => w.id));
    for (const id of Object.keys(snapState.snapped)) {
      if (!offen.has(id)) delete snapState.snapped[id];
    }
  });

  // Fenster je Konto: jede Änderung geht gebündelt zum Server - erst, wenn sie von dort kamen.
  $effect(() => {
    if (!desktopState.ready || !desktopState.synced) return;
    // `toStored` liest jedes Feld - so folgt der Effekt jeder Lage, jedem Titel, jedem Andocken.
    const body = JSON.stringify(toStored(windowManager.all, snapState.snapped));
    untrack(() => desktopState.saver.schedule(body));
  });

  /*
   * Fokus: kommt ein Fenster nach vorn (öffnen, aus der Taskleiste, Alt+Umschalt+N) und steht der
   * Fokus nicht schon darin, geht er hinein; woher er kam, merkt sich `herkunft`. Geht das
   * Fenster zu oder wird minimiert, kommt er dorthin zurück.
   */
  const herkunft = new Map<string, Element>();
  let vorneZuletzt: string | undefined;
  let ersterLauf = true;

  function fensterElement(id: string): HTMLElement | null {
    return ebene?.querySelector<HTMLElement>(`[data-window-id="${CSS.escape(id)}"]`) ?? null;
  }

  function hineinFokussieren(id: string) {
    setTimeout(() => {
      const el = fensterElement(id);
      const active = document.activeElement;
      if (!el || (active && el.contains(active))) return;
      if (active && active !== document.body && !ebene?.contains(active)) herkunft.set(id, active);
      el.focus({ preventScroll: true });
    });
  }

  $effect(() => {
    const vorne = windowManager.topmost?.id;
    if (!desktopState.ready) return;
    untrack(() => {
      if (ersterLauf) {
        ersterLauf = false;
      } else if (vorne && vorne !== vorneZuletzt) {
        hineinFokussieren(vorne);
      }
      vorneZuletzt = vorne;
    });
  });

  let sichtbarZuletzt = new Set<string>();
  $effect(() => {
    const sichtbar = new Set(windowManager.visible.map((w) => w.id));
    untrack(() => {
      for (const id of sichtbarZuletzt) {
        if (sichtbar.has(id)) continue;
        const zurueck = herkunft.get(id);
        if (!windowManager.get(id)) herkunft.delete(id);
        setTimeout(() => {
          // Nur, wenn der Fokus mit dem Fenster verschwunden ist - nicht, wenn er schon woanders steht.
          if (document.activeElement && document.activeElement !== document.body) return;
          if (zurueck?.isConnected) (zurueck as HTMLElement).focus?.({ preventScroll: true });
          else if (windowManager.topmost) fensterElement(windowManager.topmost.id)?.focus({ preventScroll: true });
        });
      }
      sichtbarZuletzt = sichtbar;
    });
  });

  function flaeche() {
    const box = ebene?.getBoundingClientRect();
    return box ? { width: box.width, height: box.height } : null;
  }

  /** Am Handy sind Fenster Vollbild - dort gibt es weder Andocken noch Verschieben. */
  function schwebend(): boolean {
    return window.matchMedia('(min-width: 640px)').matches;
  }

  /** Die freie Lage eines Fensters, auch wenn es gerade angedockt oder maximiert ist. */
  function freieLage(win: ManagedWindow) {
    const angedockt = snapState.snapped[win.id];
    if (angedockt) return angedockt.restore;
    if (win.state === 'maximized' && win.restore) return win.restore;
    return { x: win.x, y: win.y, width: win.width, height: win.height };
  }

  function andocken(win: ManagedWindow, zone: 0 | 1): boolean {
    const area = flaeche();
    if (!area || !schwebend() || !fits(layout('halves'), area)) return false;
    const restore = freieLage(win);
    if (win.state === 'maximized') windowManager.toggleMaximize(win.id);
    snapState.snapped[win.id] = { zone: { layout: 'halves', zone }, restore };
    windowManager.setGeometry(win.id, zoneRect({ layout: 'halves', zone }, area));
    windowManager.focus(win.id);
    desktopState.announce(t(`desktop.snap.halves.${zone}`));
    return true;
  }

  function maximieren(win: ManagedWindow): boolean {
    if (!schwebend()) return false;
    const angedockt = snapState.snapped[win.id];
    if (angedockt) {
      delete snapState.snapped[win.id];
      windowManager.setGeometry(win.id, angedockt.restore);
    }
    windowManager.toggleMaximize(win.id);
    desktopState.announce(t(windowManager.get(win.id)?.state === 'maximized' ? 'desktop.window.maximize' : 'desktop.window.restore'));
    return true;
  }

  function verschiebenBeginnen(win: ManagedWindow): boolean {
    if (!schwebend()) return false;
    windowManager.present(win.id);
    desktopState.moving = win.id;
    fensterElement(win.id)?.focus({ preventScroll: true });
    desktopState.announce(t('desktop.window.moving'));
    return true;
  }

  /** Ein Kürzel ausführen - `id`: das Fenster, aus dessen Rahmen es kam; sonst das vorn. */
  function ausfuehren(action: ShortcutAction, id?: string): boolean {
    if (action === 'overview') {
      desktopState.overviewOpen = true;
      return true;
    }
    if (action === 'next' || action === 'previous') {
      const ziel = cycleWindow(windowManager.all.map((w) => w.id), id ?? windowManager.topmost?.id, action === 'next' ? 1 : -1);
      if (!ziel) return false;
      windowManager.present(ziel);
      desktopState.announce(t('desktop.announce.front', { name: t(windowManager.get(ziel)?.title ?? '') }));
      return true;
    }
    const win = id ? windowManager.get(id) : windowManager.topmost;
    if (!win) return false;
    const name = t(win.title);
    switch (action) {
      case 'close':
        windowManager.close(win.id);
        desktopState.announce(t('desktop.announce.closed', { name }));
        return true;
      case 'minimize':
        windowManager.minimize(win.id);
        desktopState.announce(t('desktop.announce.minimized', { name }));
        return true;
      case 'maximize':
        return maximieren(win);
      case 'snapLeft':
        return andocken(win, 0);
      case 'snapRight':
        return andocken(win, 1);
      case 'move':
        return verschiebenBeginnen(win);
    }
  }

  /** Ein Dialog über allem (etwa Einstellungen) hat Vorrang - dort gilt kein Kürzel. */
  function modalOffen(): boolean {
    return document.querySelector('[role="dialog"][aria-modal="true"],[role="alertdialog"]') !== null;
  }

  /** Jede Art wird einmal geladen, nicht bei jedem Fenster. */
  const geladen = new Map<string, ReturnType<RegisteredWindow['load']>>();

  function komponente(kind: string) {
    const art = modules.windows.find((w) => w.kind === kind);
    if (!art) return null;
    let promise = geladen.get(kind);
    if (!promise) {
      promise = art.load();
      geladen.set(kind, promise);
    }
    return promise;
  }

  onMount(() => {
    void desktopState.load();

    function onShortcut(event: KeyboardEvent) {
      if (event.defaultPrevented || !desktopState.shortcuts || desktopState.moving || !desktopState.ready) return;
      const action = matchShortcut(event);
      if (!action || (action === 'overview' && event.repeat)) return;
      if (isEditable(event.target) || isEditable(document.activeElement) || modalOffen()) return;
      if (ausfuehren(action)) event.preventDefault();
    }

    /* Verschieben mit der Tastatur: vor allen anderen (Escape schliesst hier nicht, es beendet). */
    function onMoveKey(event: KeyboardEvent) {
      const id = desktopState.moving;
      if (!id) return;
      const win = windowManager.get(id);
      if (!win || win.state === 'minimized') {
        desktopState.moving = null;
        return;
      }
      if (event.key === 'Enter' || event.key === 'Escape' || event.key === 'Tab') {
        if (event.key !== 'Tab') {
          event.preventDefault();
          event.stopPropagation();
        }
        desktopState.moving = null;
        desktopState.announce(t('desktop.window.movingDone'));
        return;
      }
      if (win.state === 'maximized') windowManager.toggleMaximize(id);
      const next = nudge({ x: win.x, y: win.y, width: win.width, height: win.height }, event.key, event.shiftKey);
      if (!next) return;
      event.preventDefault();
      event.stopPropagation();
      delete snapState.snapped[id];
      windowManager.setGeometry(id, next);
    }

    function onPointerEndMove() {
      desktopState.moving = null;
    }

    /*
     * Kürzel aus dem Rahmen einer Seite: dort läuft die App eingebettet und reicht Alt+Umschalt
     * weiter (`module.ts`). Angenommen nur von derselben Herkunft und nur von einem unserer Rahmen.
     */
    function onMessage(event: MessageEvent) {
      if (event.origin !== location.origin || !ebene) return;
      const data = event.data as { type?: unknown; code?: unknown } | null;
      if (!data || data.type !== 'desktop.shortcut' || typeof data.code !== 'string') return;
      if (!desktopState.shortcuts || modalOffen()) return;
      const frame = [...ebene.querySelectorAll('iframe')].find((f) => f.contentWindow === event.source);
      const id = frame?.closest<HTMLElement>('[data-window-id]')?.dataset.windowId;
      if (!id) return;
      const action = matchShortcut({ key: '', code: data.code, altKey: true, shiftKey: true, ctrlKey: false, metaKey: false });
      if (!action || !isChord({ key: '', code: data.code, altKey: true, shiftKey: true, ctrlKey: false, metaKey: false })) return;
      windowManager.focus(id);
      ausfuehren(action, id);
    }

    function onLeave() {
      void desktopState.saver.flush(true);
    }

    window.addEventListener('keydown', onMoveKey, true);
    window.addEventListener('keydown', onShortcut);
    window.addEventListener('pointerdown', onPointerEndMove, true);
    window.addEventListener('message', onMessage);
    window.addEventListener('pagehide', onLeave);
    const ab = () => {
      window.removeEventListener('keydown', onMoveKey, true);
      window.removeEventListener('keydown', onShortcut);
      window.removeEventListener('pointerdown', onPointerEndMove, true);
      window.removeEventListener('message', onMessage);
      window.removeEventListener('pagehide', onLeave);
    };

    /*
     * Escape schliesst das Fenster vorn - aber nur, wenn der Fokus darin steht.
     * Sonst schlösse ein Escape, das einem Dialog oder einem Eingabefeld der
     * Seite galt, nebenbei ein Fenster.
     */
    function onKey(event: KeyboardEvent) {
      if (event.key !== 'Escape' || event.defaultPrevented) return;
      const top = windowManager.topmost;
      const active = document.activeElement;
      if (!top || !active) return;
      if (active.closest(`[data-window-id="${CSS.escape(top.id)}"]`)) windowManager.close(top.id);
    }

    /*
     * Ein Klick in ein iframe erreicht das Fenster nicht - das Dokument verliert
     * nur den Fokus an den Rahmen. Daran erkennt die Ebene, welches Fenster
     * gemeint war, und holt es nach vorn.
     *
     * Aber nur, wenn der Zeiger über eben diesem Rahmen steht: Schliesst sich
     * ein Menü, gibt es den Fokus an das zurück, was ihn vorher hatte - oft das
     * iframe eines anderen Fensters. Ohne die Prüfung spränge dann das alte
     * Fenster über das gerade geöffnete.
     */
    let unterZeiger: EventTarget | null = null;
    function onOver(event: PointerEvent) {
      unterZeiger = event.target;
    }
    function onBlur() {
      setTimeout(() => {
        const active = document.activeElement;
        if (!(active instanceof HTMLIFrameElement) || active !== unterZeiger) return;
        const id = active.closest<HTMLElement>('[data-window-id]')?.dataset.windowId;
        if (id) windowManager.focus(id);
      });
    }

    /*
     * Ändert sich die Fläche, folgen angedockte Fenster ihrem Bereich - wie
     * unter Windows. Passt das Layout nicht mehr, lösen sie sich.
     */
    function onResize() {
      if (!ebene) return;
      const box = ebene.getBoundingClientRect();
      const area = { width: box.width, height: box.height };
      for (const [id, snapped] of Object.entries(snapState.snapped)) {
        if (windowManager.get(id)?.state === 'maximized') continue;
        if (fits(layout(snapped.zone.layout), area)) windowManager.setGeometry(id, zoneRect(snapped.zone, area));
        else delete snapState.snapped[id];
      }
    }

    window.addEventListener('keydown', onKey);
    window.addEventListener('resize', onResize);
    window.addEventListener('blur', onBlur);
    window.addEventListener('pointerover', onOver);
    return () => {
      ab();
      window.removeEventListener('keydown', onKey);
      window.removeEventListener('resize', onResize);
      window.removeEventListener('blur', onBlur);
      window.removeEventListener('pointerover', onOver);
    };
  });
</script>

<div bind:this={ebene} class="pointer-events-none fixed inset-x-0 top-12 bottom-0 z-[45]" aria-live="off">
  <!-- Vor den Fenstern und mit dem `z` des gezogenen: so liegt die Vorschau
       hinter ihm, aber über allen anderen. -->
  {#if vorschau}
    <div
      class="border-primary bg-primary/15 animate-in fade-in-0 absolute rounded-xl border-2 backdrop-blur-sm transition-[left,top,width,height] duration-150 ease-out motion-reduce:animate-none motion-reduce:transition-none"
      style="left:{vorschau.rect.x}px; top:{vorschau.rect.y}px; width:{vorschau.rect.width}px; height:{vorschau.rect.height}px; z-index:{vorschau.z}"
      aria-hidden="true"
    ></div>
  {/if}

  <!-- Erst, wenn die Fenster des Kontos da sind - sonst blitzten die des Tabs kurz auf. -->
  {#each desktopState.ready ? windowManager.visible : [] as win (win.id)}
    {@const promise = komponente(win.kind)}
    <Window {win}>
      {#if promise}
        {#await promise}
          <div class="text-muted-foreground flex h-full items-center justify-center text-sm">{t('common.loading')}</div>
        {:then { default: Inhalt }}
          <svelte:boundary>
            <Inhalt
              params={win.params}
              setTitle={(title: string) => windowManager.setTitle(win.id, title)}
              setAction={(action: WindowAction | null) => windowManager.setAction(win.id, action)}
              close={() => windowManager.close(win.id)}
            />
            {#snippet failed(error)}
              <p class="text-destructive p-4 text-sm">
                {t('desktop.window.renderFailed', { error: (error as Error)?.message ?? String(error) })}
              </p>
            {/snippet}
          </svelte:boundary>
        {:catch error}
          <p class="text-destructive p-4 text-sm">
            {t('desktop.window.loadFailed', { error: (error as Error)?.message ?? String(error) })}
          </p>
        {/await}
      {:else}
        <!-- Das Modul dieser Art ist abgeschaltet oder deinstalliert. -->
        <p class="text-muted-foreground p-4 text-sm">{t('desktop.window.unavailable')}</p>
      {/if}
    </Window>
  {/each}

  <!-- Die Leiste mit den Layouts, solange ein Fenster gezogen wird. Sie fängt
       keine Ereignisse (der Zeiger gehört dem Fenster); getroffen wird nach
       ihrer Lage in `lib/snap.ts`. -->
  {#if snapState.drag?.bar}
    {@const bar = snapState.drag.bar}
    {@const ziel = snapState.drag.target}
    <div
      class="bg-popover/75 ring-foreground/10 animate-in fade-in-0 slide-in-from-top-2 absolute z-[1000] rounded-lg shadow-md ring-1 backdrop-blur-xl backdrop-saturate-150 duration-150 motion-reduce:animate-none"
      style="left:{bar.rect.x}px; top:{bar.rect.y}px; width:{bar.rect.width}px; height:{bar.rect.height}px"
      aria-hidden="true"
    >
      {#each bar.items as item (item.layout)}
        <div class="absolute" style="left:{item.rect.x}px; top:{item.rect.y}px">
          <SnapThumb {item} active={ziel && ziel.layout === item.layout ? ziel.zone : null} />
        </div>
      {/each}
    </div>
  {/if}
</div>

<!-- Was Kürzel und Fenster tun, für Bildschirmleser (die Ebene selbst spricht nicht). -->
<div class="sr-only" role="status" aria-live="polite">{desktopState.announcement}</div>

<ShortcutsDialog />
