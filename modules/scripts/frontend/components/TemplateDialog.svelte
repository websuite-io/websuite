<script lang="ts">
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { goto } from '$app/navigation';
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { BUILTIN_TEMPLATES } from '#modules/scripts/frontend/lib/templates.ts';
  import { copyScript, createScriptFromImport } from '#modules/scripts/frontend/lib/scriptCreate.ts';
  import type { Script } from '#modules/scripts/frontend/types.ts';

  /**
   * Neues Skript aus einer Vorlage (1.0): die mitgelieferten (Kaltakquise, Rückruf, Einwände) und
   * die eigenen - Skripte mit `is_template`, auch geteilte. Das neue Skript gehört dem Konto.
   */
  interface Props {
    own: Script[];
    onClose: () => void;
  }

  let { own, onClose }: Props = $props();

  type Choice = { kind: 'builtin'; id: string } | { kind: 'own'; id: string };
  let choice = $state<Choice>({ kind: 'builtin', id: BUILTIN_TEMPLATES[0].id });
  let title = $state('');
  let busy = $state(false);

  const builtin = $derived(BUILTIN_TEMPLATES.find((tpl) => choice.kind === 'builtin' && tpl.id === choice.id));
  const ownChoice = $derived(own.find((s) => choice.kind === 'own' && s.id === choice.id));
  const suggested = $derived(builtin ? builtin.build(language.locale).title : (ownChoice?.title ?? ''));

  async function create() {
    busy = true;
    const name = title.trim() || suggested;
    try {
      let id: string | undefined;
      if (builtin) {
        id = (await createScriptFromImport(builtin.build(language.locale), { title: name }))?.script.id;
      } else if (ownChoice) {
        id = (await copyScript(ownChoice.id, { title: name, isTemplate: false }))?.id;
      }
      if (!id) throw new Error(t('scripts.templates.failed'));
      onClose();
      goto(`/scripts/${id}/edit`);
    } catch (e) {
      toast.error(t('scripts.templates.failed'), { description: e instanceof Error ? e.message : String(e) });
    } finally {
      busy = false;
    }
  }

  const isChosen = (kind: Choice['kind'], id: string) => choice.kind === kind && choice.id === id;
</script>

<Dialog open onOpenChange={(open) => !open && onClose()}>
  <DialogContent class="sm:max-w-lg">
    <DialogHeader>
      <DialogTitle>{t('scripts.templates.title')}</DialogTitle>
    </DialogHeader>

    <div class="space-y-4">
      <div class="space-y-2" role="radiogroup" aria-label={t('scripts.templates.title')}>
        {#each BUILTIN_TEMPLATES as tpl (tpl.id)}
          <button
            type="button"
            role="radio"
            aria-checked={isChosen('builtin', tpl.id)}
            class="w-full rounded-md border p-3 text-left transition-colors hover:bg-muted/40 {isChosen('builtin', tpl.id)
              ? 'border-primary ring-1 ring-primary'
              : ''}"
            onclick={() => (choice = { kind: 'builtin', id: tpl.id })}
          >
            <span class="block text-sm font-medium">{t(tpl.label)}</span>
            <span class="block text-xs text-muted-foreground">{t(tpl.hint)}</span>
          </button>
        {/each}
        {#if own.length}
          <p class="pt-2 text-xs font-medium text-muted-foreground">{t('scripts.templates.own')}</p>
          {#each own as tpl (tpl.id)}
            <button
              type="button"
              role="radio"
              aria-checked={isChosen('own', tpl.id)}
              class="w-full rounded-md border p-3 text-left transition-colors hover:bg-muted/40 {isChosen('own', tpl.id)
                ? 'border-primary ring-1 ring-primary'
                : ''}"
              onclick={() => (choice = { kind: 'own', id: tpl.id })}
            >
              <span class="block text-sm font-medium">{tpl.title}</span>
              {#if tpl.share_level && tpl.share_level !== 'owner' && tpl.owner_name}
                <span class="block text-xs text-muted-foreground">{t('sharing.sharedBy', { owner: tpl.owner_name })}</span>
              {/if}
            </button>
          {/each}
        {/if}
      </div>
      <div class="space-y-1.5">
        <Label for="template-title">{t('scripts.templates.name')}</Label>
        <Input id="template-title" bind:value={title} placeholder={suggested} />
      </div>
    </div>

    <DialogFooter>
      <Button variant="ghost" onclick={onClose}>{t('common.cancel')}</Button>
      <Button disabled={busy} onclick={create}>{t('scripts.templates.create')}</Button>
    </DialogFooter>
  </DialogContent>
</Dialog>
