<script lang="ts">
  import { onMount } from 'svelte';
  import { Sparkles } from '@lucide/svelte';
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { acceptDraft, discardDraft, loadDraft, type ReplyDraft } from './api';

  /**
   * Beitrag zum Platz `tickets.reply.draft` (über dem Antwortfeld): der Entwurf der KI, den die
   * Aufgabe geschrieben hat - „Übernehmen“ setzt ihn ins Antwortfeld (gesendet wird dort, als
   * Antwort an den Kunden erst mit dem Schalter), „Verwerfen“ legt ihn weg. Solange die Aufgabe
   * noch schreibt, fragt die Karte alle 15 Sekunden nach, höchstens zehn Minuten.
   */
  let { setValue, context }: { setValue: (value: string) => void; context: { kind: string; id: string } } = $props();

  let draft = $state<ReplyDraft | null>(null);
  let busy = $state(false);
  const POLL = 15_000;
  const POLL_MAX = 40;

  onMount(() => {
    let polls = 0;
    let timer: ReturnType<typeof setTimeout> | null = null;
    const check = async () => {
      draft = await loadDraft(context.id).catch(() => null);
      if (draft?.status === 'pending' && polls++ < POLL_MAX) timer = setTimeout(check, POLL);
    };
    void check();
    return () => {
      if (timer) clearTimeout(timer);
    };
  });

  async function accept() {
    busy = true;
    try {
      const { text } = await acceptDraft(context.id);
      setValue(text);
      draft = null;
      toast.success(t('tickets.ki.draft.accepted'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }

  async function discard() {
    busy = true;
    try {
      await discardDraft(context.id);
      draft = null;
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }
</script>

{#if draft?.status === 'pending'}
  <p class="flex items-center gap-1.5 text-xs text-muted-foreground"><Sparkles class="size-3.5" />{t('tickets.ki.draft.pending')}</p>
{:else if draft?.status === 'draft'}
  <div class="space-y-4 rounded-md border bg-muted/40 p-3">
    <h3 class="flex items-center gap-1.5 text-sm font-medium"><Sparkles class="size-4 text-primary" />{t('tickets.ki.draft.title')}</h3>
    <p class="text-sm whitespace-pre-line">{draft.text}</p>
    <div class="flex flex-wrap gap-2">
      <Button size="sm" onclick={accept} disabled={busy}>{t('tickets.ki.draft.accept')}</Button>
      <Button size="sm" variant="ghost" onclick={discard} disabled={busy}>{t('tickets.ki.draft.discard')}</Button>
    </div>
  </div>
{/if}
