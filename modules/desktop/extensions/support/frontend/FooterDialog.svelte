<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Plus, Trash2 } from '@lucide/svelte';
  import * as Dialog from '#core/design/ui/dialog/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { saveFooter, type Footer, type FooterLink, type Support } from './footer';

  /**
   * Links und Support bearbeiten - nur für Administratoren. Geprüft wird am
   * Server (`PUT /api/desktop/footer`), hier nur, was man sofort sieht.
   */
  interface Props {
    footer: Footer;
    open: boolean;
    onclose: () => void;
    onsaved: (footer: Footer) => void;
  }

  let { footer, open, onclose, onsaved }: Props = $props();

  let links = $state<FooterLink[]>([]);
  let support = $state<Support>({ label: '', contact: '', email: '', phone: '', hours: '', url: '' });
  let saving = $state(false);
  let error = $state<string | null>(null);

  $effect(() => {
    if (open) {
      links = footer.links.map((l) => ({ ...l }));
      support = { ...footer.support };
      error = null;
    }
  });

  const SUPPORT_FIELDS: { key: keyof Support; label: string; placeholder: string }[] = [
    { key: 'label', label: 'desktop.support.field.label', placeholder: 'desktop.support.field.label.placeholder' },
    { key: 'contact', label: 'desktop.support.field.contact', placeholder: '' },
    { key: 'email', label: 'desktop.support.field.email', placeholder: 'desktop.support.field.email.placeholder' },
    { key: 'phone', label: 'desktop.support.field.phone', placeholder: '+49 30 123456' },
    { key: 'hours', label: 'desktop.support.field.hours', placeholder: 'desktop.support.field.hours.placeholder' },
    { key: 'url', label: 'desktop.support.field.url', placeholder: 'https://…' }
  ];

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    saving = true;
    error = null;
    try {
      const kept = links.filter((l) => l.label.trim() || l.url.trim());
      onsaved(await saveFooter({ links: kept, support: $state.snapshot(support) }));
    } catch (e) {
      error = (e as Error).message;
    } finally {
      saving = false;
    }
  }
</script>

<Dialog.Root {open} onOpenChange={(value) => !value && onclose()}>
  <Dialog.Content class="max-h-[90vh] overflow-y-auto sm:max-w-lg">
    <Dialog.Header>
      <Dialog.Title>{t('desktop.support.title')}</Dialog.Title>
      <Dialog.Description>{t('desktop.support.hint')}</Dialog.Description>
    </Dialog.Header>

    <form id="desktop-footer" onsubmit={submit} class="space-y-5">
      <fieldset class="space-y-2">
        <legend class="text-sm font-medium">Links</legend>
        {#each links as link, index (index)}
          <div class="flex items-center gap-2">
            <Input bind:value={link.label} placeholder={t('desktop.support.link.text')} aria-label={t('desktop.support.link.textOf', { n: index + 1 })} class="w-1/3" />
            <Input bind:value={link.url} placeholder={t('desktop.support.link.url')} aria-label={t('desktop.support.link.urlOf', { n: index + 1 })} />
            <Button
              type="button"
              variant="ghost"
              size="icon"
              aria-label={t('desktop.support.link.remove', { n: index + 1 })}
              onclick={() => links.splice(index, 1)}
            >
              <Trash2 class="size-4" />
            </Button>
          </div>
        {/each}
        <Button type="button" variant="outline" size="sm" onclick={() => links.push({ label: '', url: '' })}>
          <Plus class="size-4" />
          {t('desktop.support.link.add')}
        </Button>
      </fieldset>

      <fieldset class="space-y-3">
        <legend class="text-sm font-medium">Support</legend>
        {#each SUPPORT_FIELDS as field (field.key)}
          <div class="grid gap-1.5">
            <Label for="desktop-support-{field.key}">{t(field.label)}</Label>
            <Input id="desktop-support-{field.key}" bind:value={support[field.key]} placeholder={field.placeholder ? t(field.placeholder) : ''} />
          </div>
        {/each}
      </fieldset>

      {#if error}
        <p class="text-destructive text-sm" role="alert">{error}</p>
      {/if}
    </form>

    <Dialog.Footer>
      <Button type="button" variant="outline" onclick={onclose}>{t('common.cancel')}</Button>
      <Button type="submit" form="desktop-footer" disabled={saving}>
        {saving ? t('desktop.support.saving') : t('common.save')}
      </Button>
    </Dialog.Footer>
  </Dialog.Content>
</Dialog.Root>
