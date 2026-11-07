<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Alert, AlertDescription, AlertTitle } from '#core/design/ui/alert/index.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { CornerDownRight, Package, ShieldAlert, Trash2, Users } from '@lucide/svelte';
  import ModuleAccessDialog from '#core/platform/ModuleAccessDialog.svelte';
  import DataCatalogButton from '#core/platform/DataCatalogButton.svelte';
  import ModuleJobProgress from '#core/platform/ModuleJobProgress.svelte';
  import ModuleScheduleRow from '#core/platform/ModuleScheduleRow.svelte';
  import UninstallModuleDialog from '#core/platform/UninstallModuleDialog.svelte';
  import { connection } from '#core/shell/connection.svelte.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { modules as registry } from '#core/shell/registry.svelte.ts';
  import { icon } from '#core/shell/icons.ts';
  import { rememberAvailable } from '#core/shell/moduleAvailability.ts';
  import { t, inLanguage } from '#core/i18n/i18n.svelte.ts';
  import { enabledIds, installModule, latestJob, loadJob, loadModules, runSchedule, setExtensionEnabled, setModuleEnabled, uninstallModule, type ModuleJob, type ModuleOverview, accessMode } from '#core/api/modules.ts';

  /**
   * Module ein- und ausschalten, installieren, deinstallieren.
   *
   * **Schalten** wirkt sofort und ohne Neustart: das Modul bleibt geladen, seine
   * Daten bleiben, nur erreicht es keine Anfrage mehr (`module_gate.py`) und das
   * App-Menü blendet es aus. Was ein anderes Modul braucht, lässt sich nicht
   * ausschalten - der Schalter ist dann gesperrt und sagt, warum.
   *
   * **Installieren und Deinstallieren** laufen als Auftrag auf dem Server
   * (`installer/runner.py`). Diese Seite fragt ihn jede Sekunde ab, zeigt die
   * Schritte und kündigt den Neustart an (blaues Banner). Ist der Server mit dem
   * neuen Stand zurück, lädt sie neu - erst dann hat der Browser die neue
   * Oberfläche. Wer die Seite währenddessen neu lädt, findet den Auftrag wieder.
   */

  let overview = $state<ModuleOverview | null>(null);
  /** Die App, die andere installiert (`appStore`) - der Core nennt kein Modul beim Namen. */
  const store = $derived(registry.all.find((m) => m.appStore));
  let error = $state('');
  /** Welches Modul gerade geschaltet wird - sein Schalter wartet. */
  let busy = $state<string | null>(null);
  /**
   * Hochgezählt, wenn ein Schalten scheitert: der Schalter hat sich beim Klick
   * schon umgelegt und muss auf den Stand des Servers zurück (`#key` unten).
   */
  let attempt = $state(0);

  /** Der laufende oder zuletzt gescheiterte Auftrag. */
  let job = $state<ModuleJob | null>(null);
  let polling: ReturnType<typeof setTimeout> | null = null;
  let restartAnnounced = false;
  let fileInput = $state<HTMLInputElement | null>(null);
  let uploading = $state(false);
  /** Das Modul, dessen Freigabe gerade bearbeitet wird. */
  let accessFor = $state<ModuleOverview['modules'][number] | null>(null);
  /** Welches Modul der Deinstallieren-Dialog gerade fragt. */
  let removing = $state<{ name: string; label: string } | null>(null);

  let jobActive = $derived(
    job !== null && (job.status === 'queued' || job.status === 'running' || job.status === 'restarting')
  );

  onMount(async () => {
    try {
      overview = await loadModules();
      if (anyRunning) watchSchedules();
      // Auftraege der Server-Verwaltung sehen nur Administratoren.
      const last = $currentUser?.is_staff ? await latestJob() : null;
      if (last && last.status !== 'done') {
        job = last;
        if (jobActive) follow(last.id);
      }
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  });

  onDestroy(() => {
    if (polling) clearTimeout(polling);
    if (schedulePolling) clearTimeout(schedulePolling);
  });

  /** Solange eine Aufgabe läuft, alle drei Sekunden nachsehen - dann steht ihr Ergebnis da. */
  let schedulePolling: ReturnType<typeof setTimeout> | null = null;
  let anyRunning = $derived(overview?.modules.some((m) => m.schedules.some((s) => s.state === 'running')) ?? false);

  function watchSchedules(tries = 0) {
    if (schedulePolling) clearTimeout(schedulePolling);
    schedulePolling = setTimeout(async () => {
      overview = await loadModules().catch(() => overview);
      // Der Prozess braucht einen Moment, bis er „läuft“ meldet - darum ein paar Runden Vorlauf.
      if (anyRunning || tries < 2) watchSchedules(tries + 1);
    }, 3000);
  }

  async function startSchedule(module: string, name: string, label: string) {
    busy = name;
    try {
      overview = await runSchedule(module, name);
      toast.success(t('modules.schedule.started', { name: label }));
      watchSchedules();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      busy = null;
    }
  }

  /**
   * Den Auftrag abfragen, bis er fertig oder gescheitert ist. Während des
   * Neustarts scheitern die Anfragen - das ist erwartet, es geht einfach weiter.
   */
  function follow(id: string) {
    if (polling) clearTimeout(polling);
    polling = setTimeout(async () => {
      try {
        job = await loadJob(id);
      } catch {
        /* Server startet gerade neu. */
      }
      if (job?.status === 'restarting' && !restartAnnounced) {
        restartAnnounced = true;
        void connection.expectRestart();
      }
      if (job?.status === 'done') {
        // Beim Installieren steht der Anzeigename erst im Paket - „Paket prüfen“
        // meldet ihn als „Hallo 0.1.0“.
        const name =
          job.kind === 'install'
            ? (job.steps[0]?.detail.replace(/\s+\S+$/, '') || job.module)
            : labelOf(job.module);
        toast.success(t(job.kind === 'install' ? 'modules.toast.installed' : 'modules.toast.uninstalled', { name }));
        // Neu laden: erst dann hat der Browser die neu gebaute Oberfläche.
        setTimeout(() => location.reload(), 800);
        return;
      }
      if (job?.status === 'failed') {
        overview = await loadModules().catch(() => overview);
        return;
      }
      follow(id);
    }, 1000);
  }

  async function chooseFile(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    uploading = true;
    try {
      job = await installModule(file);
      restartAnnounced = false;
      follow(job.id);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      uploading = false;
    }
  }

  async function confirmUninstall(options: { dropTables: boolean; confirm: string }) {
    if (!removing) return;
    try {
      job = await uninstallModule(removing.name, options);
      restartAnnounced = false;
      removing = null;
      follow(job.id);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    }
  }

  /** Warum sich ein Modul nicht deinstallieren lässt - oder leer. */
  function uninstallBlocker(name: string): string {
    const mod = overview?.modules.find((m) => m.name === name);
    if (mod && mod.removable === false) return t('modules.blocker.product');
    if (mod?.required_by.length) return t('modules.blocker.requiredBy', { names: mod.required_by.map(labelOf).join(', ') });
    return '';
  }

  function labelOf(name: string): string {
    return overview?.modules.find((m) => m.name === name)?.label ?? name;
  }

  function enabledUsers(name: string): string[] {
    const mod = overview?.modules.find((m) => m.name === name);
    return (mod?.required_by ?? []).filter((n) => overview?.modules.find((m) => m.name === n)?.enabled);
  }

  function disabledDeps(name: string): string[] {
    const mod = overview?.modules.find((m) => m.name === name);
    return (mod?.depends_on ?? []).filter((n) => !overview?.modules.find((m) => m.name === n)?.enabled);
  }

  /** Warum der Schalter gesperrt ist - oder leer. */
  function blocker(name: string, enabled: boolean): string {
    if (!overview?.can_manage) return t('modules.blocker.adminOnly');
    if (enabled) {
      const users = enabledUsers(name);
      if (users.length) return t('modules.blocker.requiredBy', { names: users.map(labelOf).join(', ') });
    } else {
      const deps = disabledDeps(name);
      if (deps.length) return t('modules.blocker.dependenciesOff', { names: deps.map(labelOf).join(', ') });
    }
    return '';
  }

  /** Die Einstellungsseite eines Moduls - dort schaltet man seine Erweiterungen. */
  function settingsOf(name: string): string | undefined {
    return registry.find(name)?.settingsHref;
  }

  /** Eine Erweiterung schalten - geht nur, solange ihr Modul an ist. */
  async function toggleExtension(module: string, extension: string, label: string, enabled: boolean) {
    busy = `${module}.${extension}`;
    try {
      overview = await setExtensionEnabled(module, extension, enabled);
      rememberAvailable(enabledIds(overview.modules, overview.core, overview.product));
      toast.success(t(enabled ? 'modules.toast.enabled' : 'modules.toast.disabled', { name: label }));
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
      attempt += 1;
    } finally {
      busy = null;
    }
  }

  async function toggle(name: string, enabled: boolean) {
    busy = name;
    try {
      overview = await setModuleEnabled(name, enabled);
      rememberAvailable(enabledIds(overview.modules, overview.core, overview.product));
      toast.success(t(enabled ? 'modules.toast.enabled' : 'modules.toast.disabled', { name: labelOf(name) }));
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
      attempt += 1;
    } finally {
      busy = null;
    }
  }
</script>

<div class="space-y-8">
  {#if error}
    <Alert variant="destructive"><AlertDescription>{t('modules.loadFailed', { error })}</AlertDescription></Alert>
  {:else if !overview}
    <Skeleton class="h-40 w-full" />
  {:else}
    <SettingsSection
      title={t('modules.installed.title')}
      description={t('modules.installed.description')}
      card={false}
    >
      <ul class="divide-y rounded-lg border bg-card">
        {#each overview.modules as mod (mod.name)}
          {@const Icon = icon(registry.find(mod.name)?.icon)}
          {@const why = blocker(mod.name, mod.enabled)}
          <li class="flex flex-wrap items-center gap-3 px-4 py-3">
            <span
              class="flex size-8 items-center justify-center rounded-md border bg-muted text-muted-foreground {mod.enabled
                ? ''
                : 'opacity-50'}"
            >
              <Icon size={16} />
            </span>
            <div class="min-w-0 flex-1">
              <p class="font-medium {mod.enabled ? '' : 'text-muted-foreground'}">
                {inLanguage(mod, 'label')}
                <span class="font-mono text-xs text-muted-foreground">{mod.name}</span>
                {#if mod.kind === 'system'}
                  <Badge variant="secondary" class="ml-1 h-5 px-1.5 text-[0.65rem]" title={t('modules.system.hint')}>{t('modules.system.badge')}</Badge>
                {/if}
              </p>
              <p class="text-xs text-muted-foreground">
                {#if why}{why}{:else if mod.depends_on.length}{t('modules.dependsOn', { names: mod.depends_on.map(labelOf).join(', ') })}{:else}{t('modules.noDependencies')}{/if}
              </p>
            </div>
            {#if overview.can_manage}
              <!-- Freigabe je Gruppe (`registry/access.py`): „alle“ oder die Namen. -->
              <Button
                variant="ghost"
                size="sm"
                class="h-7 gap-1 px-2 text-xs text-muted-foreground"
                title={t('modules.access.button')}
                onclick={() => (accessFor = mod)}
              >
                <Users size={13} />{accessMode(mod) === 'groups'
                  ? mod.groups.join(', ')
                  : t(accessMode(mod) === 'admin' ? 'modules.access.admins' : 'modules.access.all')}
              </Button>
            {/if}
            {#if overview.can_manage}<DataCatalogButton id={mod.name} label={inLanguage(mod, 'label')} />{/if}
            <Badge variant="outline" class="font-mono">{mod.version}</Badge>
            {#key `${mod.enabled}-${attempt}`}
              <Switch
                checked={mod.enabled}
                disabled={busy !== null || why !== ''}
                aria-label={t(mod.enabled ? 'modules.switch.off' : 'modules.switch.on', { name: inLanguage(mod, 'label') })}
                title={why || undefined}
                onCheckedChange={(value) => toggle(mod.name, value)}
              />
            {/key}
            {#if overview.can_manage}
              {@const blocked = uninstallBlocker(mod.name)}
              <Button
                variant="ghost"
                size="icon-sm"
                aria-label={t('modules.uninstall.title', { name: inLanguage(mod, 'label') })}
                title={blocked || t('modules.uninstall.title', { name: inLanguage(mod, 'label') })}
                disabled={jobActive || blocked !== ''}
                onclick={() => (removing = { name: mod.name, label: inLanguage(mod, 'label') })}
              >
                <Trash2 />
              </Button>
            {/if}
            {#if mod.extensions.length && settingsOf(mod.name)}
              <!-- Geschaltet wird im Modul selbst (`ModuleExtensions.svelte`) - hier nur der Weg dorthin. -->
              <a
                href={settingsOf(mod.name)}
                class="flex basis-full items-center gap-2 pl-11 text-sm text-muted-foreground hover:text-foreground"
              >
                <CornerDownRight class="size-3.5 shrink-0" />
                {t('modules.extensions.summary', {
                  on: mod.extensions.filter((e) => e.enabled).length,
                  count: mod.extensions.length
                })}
                <!-- Der sichtbare Text bleibt Teil des Namens (axe: label-content-name-mismatch). -->
                <span class="sr-only">- {t('modules.extensions.openIn', { name: inLanguage(mod, 'label') })}</span>
              </a>
            {:else if settingsOf(mod.name) && mod.enabled}
              <!-- Ohne Erweiterungen, aber mit eigener Einstellungsseite (etwa Frappe): der Weg dorthin. -->
              <a
                href={settingsOf(mod.name)}
                class="flex basis-full items-center gap-2 pl-11 text-sm text-muted-foreground hover:text-foreground"
              >
                <CornerDownRight class="size-3.5 shrink-0" />
                {t('modules.ownSettings')}
                <span class="sr-only">- {t('modules.ownSettings.openIn', { name: inLanguage(mod, 'label') })}</span>
              </a>
            {:else if mod.extensions.length}
              <!-- Ein Modul ohne eigene Einstellungsseite (etwa das Dashboard): die Schalter hier.
                   Ist das Modul aus, sind seine Erweiterungen es auch. -->
              <ul class="min-w-0 basis-full space-y-1 pl-11">
                {#each mod.extensions as ext (ext.id ?? ext.name)}
                  {@const label = inLanguage(ext, 'label') || ext.name}
                  <li class="flex items-center gap-2 text-sm">
                    <CornerDownRight class="size-3.5 shrink-0 text-muted-foreground" />
                    <span class="min-w-0 flex-1 truncate {ext.enabled ? '' : 'text-muted-foreground'}">
                      {label}
                      <span class="font-mono text-xs text-muted-foreground">{ext.id}</span>
                      <span class="text-xs text-muted-foreground"> · {t('modules.extension')}</span>
                    </span>
                    {#if overview?.can_manage}<DataCatalogButton id={ext.id ?? `${mod.name}.${ext.name}`} {label} />{/if}
                    <Badge variant="outline" class="shrink-0 font-mono text-[0.7rem]">{ext.version}</Badge>
                    {#key `${ext.enabled}-${attempt}`}
                      <Switch
                        checked={ext.enabled}
                        disabled={busy !== null || !overview?.can_manage || !mod.enabled || ext.error === true || (ext.missing?.length ?? 0) > 0}
                        aria-label={t(ext.enabled ? 'modules.switch.off' : 'modules.switch.on', { name: label })}
                        title={!overview?.can_manage
                          ? t('modules.blocker.adminOnly')
                          : !mod.enabled
                          ? t('modules.extension.enableModuleFirst', { name: inLanguage(mod, 'label') })
                          : ext.missing?.length
                            ? t('modules.extensions.needs', { names: ext.missing.join(', ') })
                            : undefined}
                        onCheckedChange={(value) => toggleExtension(mod.name, ext.name, label, value)}
                      />
                    {/key}
                  </li>
                {/each}
              </ul>
            {/if}
            {#if mod.schedules.length}
              <!-- Aufgaben nach Zeitplan (`run_schedules`): letzter Lauf als Punkt, „Jetzt ausführen“. -->
              <ul class="min-w-0 basis-full space-y-1 pl-11">
                {#each mod.schedules as schedule (schedule.name)}
                  <ModuleScheduleRow
                    {schedule}
                    disabled={busy !== null || !mod.enabled || !overview.can_manage}
                    onrun={() => startSchedule(mod.name, schedule.name, t(schedule.label))}
                  />
                {/each}
              </ul>
            {/if}
          </li>
        {/each}
      </ul>
    </SettingsSection>

    {#if job}
      <ModuleJobProgress
        {job}
        label={job.kind === 'install'
          ? job.steps[0]?.detail.replace(/\s+\S+$/, '')
          : labelOf(job.module)}
      />
    {/if}

    {#if overview.can_manage}
      <!-- Installieren und Aktualisieren geschehen im Store - samt Hochladen eines
           Pakets. Wer den Store nicht hat, lädt hier weiter hoch. -->
      <SettingsSection
        title={t('modules.install.title')}
        description={t('modules.install.description')}
      >
        {#if store}
          <Button href={store.href}><Package />{t('modules.install.toStore')}</Button>
        {:else}
          <Alert variant="warning">
            <ShieldAlert />
            <AlertTitle>{t('modules.install.trust.title')}</AlertTitle>
            <AlertDescription>{t('modules.install.trust.text')}</AlertDescription>
          </Alert>
          <div class="flex flex-wrap items-center gap-3">
            <input
              bind:this={fileInput}
              type="file"
              accept=".zip,application/zip"
              class="hidden"
              onchange={chooseFile}
            />
            <Button onclick={() => fileInput?.click()} disabled={jobActive || uploading}>
              <Package />
              {uploading ? t('modules.install.uploading') : t('modules.install.choose')}
            </Button>
          </div>
        {/if}
      </SettingsSection>
    {/if}
  {/if}
</div>

<UninstallModuleDialog
  open={removing !== null}
  name={removing?.name ?? ''}
  label={removing?.label ?? ''}
  onconfirm={confirmUninstall}
  oncancel={() => (removing = null)}
/>

{#if accessFor}
  <ModuleAccessDialog
    module={accessFor}
    onClose={() => (accessFor = null)}
    onSaved={(result) => {
      overview = result;
      rememberAvailable(enabledIds(result.modules, result.core, result.product));
      accessFor = null;
    }}
  />
{/if}
