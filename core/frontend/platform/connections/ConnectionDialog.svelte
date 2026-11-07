<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { ExternalLink } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { HEADER_HEIGHT, windowManager } from '#core/shell/windowManager.svelte.ts';
  import {
    createConnection,
    fieldApplies,
    openTarget,
    updateConnection,
    type Connection,
    type ConnectionDraft,
    type ConnectionField,
    type ConnectionKind,
    type ConnectionsOverview
  } from '#core/api/connections.ts';

  /**
   * Eine Verbindung anlegen oder bearbeiten - derselbe Dialog unter
   * Einstellungen → Verbindungen und in den Einstellungen einer App
   * (`ConnectionPicker`). Die Felder sagt die Art (`kind.fields`).
   */
  let {
    open = $bindable(false),
    kinds,
    connection = null,
    kind = '',
    url = '',
    label = '',
    onsaved
  }: {
    open?: boolean;
    kinds: ConnectionKind[];
    /** Bearbeiten; ohne: anlegen. */
    connection?: Connection | null;
    /** Beim Anlegen vorgewählte Art - etwa aus den Einstellungen einer App. */
    kind?: string;
    /** Beim Anlegen vorbelegt - etwa die Adresse einer App, die auf dem Server gefunden wurde. */
    url?: string;
    label?: string;
    onsaved: (overview: ConnectionsOverview, id: string) => void;
  } = $props();

  let draft = $state<ConnectionDraft>({ kind: '', label: '', url: '', secret: '', options: {} });
  let busy = $state(false);
  /**
   * Was fehlt, je Feld - erst nach einem Klick auf „Speichern“ oder den Link daneben. Die Knöpfe
   * sind nie gesperrt: ein grauer Knopf sagt nicht, warum (gemeldet am 22.10.2026).
   */
  let errors = $state<Record<string, string>>({});
  /**
   * Ist links ein Fenster mit der Stelle in der App offen (`field.open`)? Dann bleibt der Dialog
   * rechts daneben bedienbar - ohne Abdunklung und Fokusfalle -, damit man den Schlüssel dort
   * kopiert und hier einfügt.
   */
  let beside = $state(false);
  /** Unter dieser Breite passen Fenster und Dialog nicht nebeneinander - dann ein Tab. */
  const SIDE_BY_SIDE = 900;
  const DIALOG_WIDTH = 448;

  $effect(() => {
    if (!open) {
      beside = false;
      return;
    }
    errors = {};
    draft = connection
      ? { kind: connection.kind, label: connection.label, url: connection.url, secret: '', options: { ...connection.options } }
      : { kind: kind || kinds[0]?.kind || '', label, url, secret: '', options: {} };
  });

  let current = $derived(kinds.find((k) => k.kind === draft.kind));
  /** Nur die Felder, die bei der jetzigen Auswahl gelten (`field.when`) - etwa der Benutzer nur bei Basic. */
  let shown = $derived((current?.fields ?? []).filter((field) => fieldApplies(field, current?.fields ?? [], value)));

  /** Eine Auswahl ohne Wert steht auf ihrer ersten Möglichkeit - so wird sie auch gespeichert. */
  function choice(field: ConnectionField): string {
    return value(field.name) || field.choices?.[0]?.value || '';
  }

  function value(name: string): string {
    if (name === 'url') return draft.url;
    if (name === 'secret') return draft.secret;
    return String(draft.options[name] ?? '');
  }

  function set(name: string, next: string) {
    if (errors[name]) errors = Object.fromEntries(Object.entries(errors).filter(([key]) => key !== name));
    if (name === 'url') draft.url = next;
    else if (name === 'secret') draft.secret = next;
    else draft.options = { ...draft.options, [name]: next };
  }

  /** Die Stelle des Feldes in der App - als Fenster links, sonst als Tab. */
  /** Den Fehler zeigen und den Cursor ins Feld setzen. */
  function missing(next: Record<string, string>): boolean {
    errors = next;
    const first = Object.keys(next)[0];
    if (!first) return false;
    document.getElementById(`connection-${first}`)?.focus();
    return true;
  }

  /** Was fehlt, bevor gespeichert wird: die Adresse, und beim Anlegen das Geheimnis. */
  function check(): Record<string, string> {
    const found: Record<string, string> = {};
    for (const field of shown) {
      if (field.type === 'url' && !openTarget(draft.url, '')) {
        found[field.name] = draft.url.trim() ? t('connections.invalidUrl') : t('connections.required');
      }
      if (field.type === 'secret' && !draft.secret.trim() && !connection?.has_secret) {
        found[field.name] = t('connections.required');
      }
    }
    return found;
  }

  function openField(field: ConnectionField) {
    const target = field.open ? openTarget(draft.url, field.open.path) : undefined;
    if (!target) {
      missing({ url: t('connections.openNeedsUrl') });
      return;
    }
    if (!windowManager.available || window.innerWidth < SIDE_BY_SIDE) {
      window.open(target, '_blank', 'noopener,noreferrer');
      return;
    }
    const gap = 16;
    beside = windowManager.openLink({
      url: target,
      title: draft.label.trim() || (current ? t(current.label) : target),
      jump: t(field.label),
      rect: {
        x: gap,
        y: gap,
        width: window.innerWidth - DIALOG_WIDTH - 3 * gap,
        height: window.innerHeight - HEADER_HEIGHT - 2 * gap
      }
    });
  }

  async function save() {
    if (!current || missing(check())) return;
    busy = true;
    // Ohne eigenen Namen heisst die Verbindung wie ihre Art - der Platzhalter zeigt es schon.
    const options = { ...draft.options };
    for (const field of current.fields) {
      if (field.type === 'select') options[field.name] = choice(field);
      if (field.type === 'toggle') options[field.name] = draft.options[field.name] === true;
    }
    const body = { ...draft, options, label: draft.label.trim() || t(current.label) };
    try {
      const overview = connection ? await updateConnection(connection.id, body) : await createConnection(body);
      toast.success(t('connections.saved'));
      open = false;
      onsaved(overview, connection?.id ?? overview.id ?? '');
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }
</script>

<Dialog bind:open>
  <DialogContent
    class="sm:max-w-md {beside ? 'sm:right-4 sm:left-auto sm:translate-x-0' : ''}"
    overlay={!beside}
    trapFocus={!beside}
    preventScroll={!beside}
    interactOutsideBehavior={beside ? 'ignore' : 'close'}
  >
    <DialogHeader>
      <DialogTitle>{connection ? t('connections.edit') : t('connections.add')}</DialogTitle>
    </DialogHeader>
    <div class="space-y-4">
      {#if !connection && !kind && kinds.length > 1}
        <div class="space-y-1.5">
          <label class="text-sm font-medium" for="connection-kind">{t('connections.kind')}</label>
          <select id="connection-kind" class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm" bind:value={draft.kind}>
            {#each kinds as option (option.kind)}<option value={option.kind}>{t(option.label)}</option>{/each}
          </select>
        </div>
      {/if}
      <div class="space-y-1.5">
        <label class="text-sm font-medium" for="connection-label">{t('connections.label')}</label>
        <Input id="connection-label" bind:value={draft.label} placeholder={current ? t(current.label) : ''} />
      </div>
      {#each shown as field (field.name)}
        {@const target = field.open ? openTarget(draft.url, field.open.path) : undefined}
        {#if field.type === 'select'}
          <div class="space-y-1.5">
            <label class="text-sm font-medium" for="connection-{field.name}">{t(field.label)}</label>
            <select
              id="connection-{field.name}"
              class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
              value={choice(field)}
              onchange={(e) => set(field.name, e.currentTarget.value)}
            >
              {#each field.choices ?? [] as option (option.value)}<option value={option.value}>{t(option.label)}</option>{/each}
            </select>
          </div>
        {:else if field.type === 'toggle'}
          <div class="flex items-center justify-between gap-2">
            <span class="flex items-center gap-1.5">
              <label class="text-sm font-medium" for="connection-{field.name}">{t(field.label)}</label>
              {#if field.hint}<InfoHint text={t(field.hint)} />{/if}
            </span>
            <Switch
              id="connection-{field.name}"
              checked={draft.options[field.name] === true}
              onCheckedChange={(checked) => (draft.options = { ...draft.options, [field.name]: checked })}
            />
          </div>
        {:else}
        <div class="space-y-1.5">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="flex items-center gap-1.5">
              <label class="text-sm font-medium" for="connection-{field.name}">{t(field.label)}</label>
              {#if field.hint}<InfoHint text={t(field.hint)} />{/if}
            </span>
            {#if field.open}
              <!-- Ein Textknopf, der sich selbst erklärt - ohne `Hint`, dessen Auslöser selbst ein
                   Knopf ist. Gesperrt, bis eine Adresse dasteht. -->
              <Button
                variant="ghost"
                size="xs"
                class="h-6 text-muted-foreground"
                title={target ?? t('connections.openNeedsUrl')}
                onclick={() => openField(field)}
              >
                <ExternalLink />
                {t(field.open.label)}
              </Button>
            {/if}
          </div>
          <Input
            id="connection-{field.name}"
            type={field.type === 'secret' ? 'password' : field.type === 'url' ? 'url' : 'text'}
            autocomplete="off"
            value={value(field.name)}
            oninput={(e) => set(field.name, e.currentTarget.value)}
            placeholder={field.type === 'secret' && connection?.has_secret ? t('connections.secretStored') : field.type === 'url' ? 'https://' : ''}
            aria-invalid={errors[field.name] ? true : undefined}
            aria-describedby={errors[field.name] ? `connection-${field.name}-error` : undefined}
          />
          {#if errors[field.name]}
            <p id="connection-{field.name}-error" class="text-sm text-destructive">{errors[field.name]}</p>
          {/if}
        </div>
        {/if}
      {/each}
    </div>
    <DialogFooter>
      <Button variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
      <Button disabled={busy} onclick={save}>{t('common.save')}</Button>
    </DialogFooter>
  </DialogContent>
</Dialog>
