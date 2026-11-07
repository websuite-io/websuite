<script lang="ts">
  import { onMount } from 'svelte';
  import { ChevronDown, Sparkles } from '@lucide/svelte';
  import { toast } from 'svelte-sonner';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import * as Collapsible from '#core/design/ui/collapsible/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { ToggleGroup } from '#core/design/ui/toggle-group/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadSuggestContext, requestSuggestion, type SuggestContext } from '../api';
  import { kiState } from '../session.svelte';
  import { applySuggestion, createStreamReader, sentLength, type ApplyMode } from '../suggest';

  /**
   * Der Knopf „Vorschlag“ neben einem Textfeld eines anderen Moduls (KI 0.2) - über eine Erweiterung
   * jenes Moduls (`tickets.ki`, `crm.ki`), die damit den Platz neben dem Feld füllt.
   *
   * Erst steht da, was gesendet wird (Aufgabe, Kontext, der Entwurf aus dem Feld), dazu eine
   * Anweisung; „Senden“ holt den Vorschlag als Strom in die Vorschau. „Übernehmen“ ersetzt das Feld
   * oder hängt an, „Verwerfen“ schließt. Gespeichert wird nichts. Nur mit Recht und Anbieter
   * (`/api/ki/status`) - sonst kein Knopf.
   */
  interface Props {
    /** Art und Kennung des Objekts (`tickets.ticket`, die id) - vom Platz. */
    kind: string;
    id: string;
    /** Welches Feld (`reply`, `email`) - die Erweiterung weiss es. */
    field: string;
    /** Was im Feld steht, und wie es geändert wird - vom Platz. */
    value: string;
    setValue: (value: string) => void;
  }

  let { kind, id, field, value, setValue }: Props = $props();

  onMount(() => {
    void kiState.ensureStatus();
  });

  const shown = $derived(Boolean(kiState.status?.ready) && Boolean(id));

  let open = $state(false);
  let context = $state<SuggestContext | null>(null);
  let options = $state<Record<string, boolean>>({});
  let loading = $state(false);
  let showSent = $state(true);
  let instruction = $state('');
  let suggestion = $state('');
  let phase = $state<'ready' | 'streaming' | 'done'>('ready');
  let mode = $state<ApplyMode>('replace');
  let controller: AbortController | null = null;

  const draft = $derived(value.trim());
  const sentText = $derived(
    context ? [context.task, context.text, draft ? `${t('ki.suggest.draft')}\n${draft}` : ''].filter(Boolean).join('\n\n') : ''
  );

  async function load() {
    loading = true;
    try {
      context = await loadSuggestContext({ kind, id, field, options });
    } catch (error) {
      toast.error(t('ki.suggest.contextFailed'), { description: (error as Error).message });
      open = false;
    } finally {
      loading = false;
    }
  }

  function start() {
    context = null;
    options = {};
    instruction = '';
    suggestion = '';
    phase = 'ready';
    mode = 'replace';
    showSent = true;
    open = true;
    void load();
  }

  function toggle(name: string, checked: boolean) {
    options = { ...options, [name]: checked };
    void load();
  }

  async function send() {
    if (!context || phase === 'streaming') return;
    controller?.abort();
    const own = new AbortController();
    controller = own;
    suggestion = '';
    phase = 'streaming';
    showSent = false;
    let failed = '';
    try {
      const response = await requestSuggestion({ kind, id, field, options, instruction, draft: value }, own.signal);
      const reader = (response.body as ReadableStream<Uint8Array>).getReader();
      const decoder = new TextDecoder();
      const stream = createStreamReader();
      const take = (events: ReturnType<typeof stream.push>) => {
        for (const event of events) {
          if (event.type === 'delta') suggestion += event.text;
          else if (event.type === 'error') failed = event.text;
        }
      };
      for (;;) {
        const { done, value: chunk } = await reader.read();
        if (done) break;
        take(stream.push(decoder.decode(chunk, { stream: true })));
      }
      take(stream.end());
    } catch (error) {
      if ((error as Error).name !== 'AbortError') failed = (error as Error).message;
    } finally {
      if (controller === own) controller = null;
      phase = suggestion.trim() ? 'done' : 'ready';
    }
    if (failed) toast.error(t('ki.suggest.failed'), { description: failed });
  }

  function stop() {
    controller?.abort();
  }

  function accept() {
    setValue(applySuggestion(value, suggestion, mode));
    open = false;
    toast.success(t('ki.suggest.applied'));
  }

  // Zu, auch über Esc oder daneben: ein laufender Vorschlag hört auf.
  $effect(() => {
    if (!open) controller?.abort();
  });

  const modes = $derived([
    { value: 'replace' as const, label: t('ki.suggest.replace'), hint: t('ki.suggest.replaceHint') },
    { value: 'append' as const, label: t('ki.suggest.append'), hint: t('ki.suggest.appendHint') }
  ]);
</script>

{#if shown}
  <Hint text={t('ki.suggest.button')}>
    <Button type="button" variant="ghost" size="icon-sm" onclick={start} aria-label={t('ki.suggest.button')}>
      <Sparkles size={16} />
    </Button>
  </Hint>

  <Sheet.Root bind:open>
    <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-lg">
      <Sheet.Header>
        <Sheet.Title>{t('ki.suggest.title')}</Sheet.Title>
        {#if context?.title}<Sheet.Description>{context.title}</Sheet.Description>{/if}
      </Sheet.Header>

      <div class="space-y-4 px-4">
        {#if !context}
          <div class="space-y-2"><Skeleton class="h-5 w-40" /><Skeleton class="h-32 w-full" /></div>
        {:else}
          <Collapsible.Root bind:open={showSent}>
            <Collapsible.Trigger class="flex w-full items-center gap-1.5 text-sm font-medium">
              <ChevronDown size={16} class="transition-transform duration-200 {showSent ? 'rotate-180' : ''}" />
              {t('ki.suggest.sent')}
              <span class="ml-auto text-xs font-normal text-muted-foreground">
                {t('ki.suggest.chars', { count: sentLength(context, value, instruction).toLocaleString() })}
              </span>
            </Collapsible.Trigger>
            <Collapsible.Content class="overflow-hidden data-[state=closed]:animate-collapsible-up data-[state=open]:animate-collapsible-down">
              <pre
                class="mt-2 max-h-72 overflow-auto rounded-md border bg-muted/40 p-3 font-sans text-xs whitespace-pre-wrap {loading ? 'opacity-60' : ''}">{sentText}</pre>
            </Collapsible.Content>
          </Collapsible.Root>

          {#each context.options as option (option.name)}
            <div class="flex items-center gap-2">
              <Switch
                id="ki-option-{option.name}"
                checked={options[option.name] ?? option.value}
                onCheckedChange={(checked) => toggle(option.name, checked)}
                disabled={loading || phase === 'streaming'}
              />
              <Label for="ki-option-{option.name}" class="text-sm font-normal">{option.label}</Label>
              {#if option.hint}<InfoHint text={option.hint} />{/if}
            </div>
          {/each}

          <div class="space-y-1.5">
            <Label for="ki-instruction">{t('ki.suggest.instruction')}</Label>
            <Input
              id="ki-instruction"
              bind:value={instruction}
              maxlength={500}
              placeholder={t('ki.suggest.instructionPlaceholder')}
              disabled={phase === 'streaming'}
              onkeydown={(event) => {
                if (event.key === 'Enter') {
                  event.preventDefault();
                  void send();
                }
              }}
            />
          </div>

          {#if phase !== 'ready' || suggestion}
            <div class="space-y-1.5">
              <h3 class="text-sm font-medium">{t('ki.suggest.preview')}</h3>
              <div class="min-h-24 rounded-md border bg-card p-3 text-sm whitespace-pre-wrap" aria-live="polite" aria-busy={phase === 'streaming'}>
                {#if !suggestion && phase === 'streaming'}
                  <span class="text-muted-foreground">{t('ki.suggest.writing')}</span>
                {:else}{suggestion}{/if}{#if phase === 'streaming'}<span class="ml-0.5 inline-block animate-pulse text-primary">▍</span>{/if}
              </div>
            </div>
            {#if phase === 'done' && draft}
              <ToggleGroup options={modes} value={mode} onchange={(next) => (mode = next)} label={t('ki.suggest.mode')} />
            {/if}
          {/if}
        {/if}
      </div>

      <Sheet.Footer class="flex-row flex-wrap">
        {#if phase === 'streaming'}
          <Button variant="outline" onclick={stop}>{t('ki.input.stop')}</Button>
        {:else if phase === 'done'}
          <Button onclick={accept}>{t('ki.suggest.accept')}</Button>
          <Button variant="outline" onclick={send}>{t('ki.suggest.again')}</Button>
          <Button variant="outline" onclick={() => (open = false)}>{t('ki.suggest.discard')}</Button>
        {:else}
          <Button onclick={send} disabled={!context || loading}>{t('ki.suggest.send')}</Button>
          <Button variant="outline" onclick={() => (open = false)}>{t('ki.suggest.cancel')}</Button>
        {/if}
      </Sheet.Footer>
    </Sheet.Content>
  </Sheet.Root>
{/if}
