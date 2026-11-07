<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { ChevronDown } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import * as Collapsible from '#core/design/ui/collapsible/index.ts';
  import { loadInfo } from '#core/api/info.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { bugReport, collectContext, sendBugReport, type BugContext } from './bugReport.svelte';

  /**
   * „Fehler melden“: was passiert ist, was man erwartet hat, auf Wunsch ein
   * Bildschirmfoto. Was die App anhängt, steht aufklappbar da - man sieht es, bevor
   * man absendet. Sicherheitslücken gehören nicht hierher.
   */
  let what = $state('');
  let expected = $state('');
  let screenshot = $state<File | null>(null);
  let context = $state<BugContext | null>(null);
  let showContext = $state(false);
  let sending = $state(false);

  $effect(() => {
    if (!bugReport.open) return;
    what = '';
    expected = '';
    screenshot = null;
    showContext = false;
    context = collectContext({});
    void loadInfo()
      .then((info) => {
        const versions = { core: info.core.release ?? info.core.version, ...Object.fromEntries(info.modules.map((m) => [m.name, m.version])) };
        context = collectContext(versions);
      })
      .catch(() => undefined);
  });

  async function send() {
    if (!what.trim() || !context) return;
    sending = true;
    try {
      await sendBugReport(what.trim(), expected.trim(), context, screenshot);
      toast.success(t('bugreport.sent'));
      bugReport.open = false;
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      sending = false;
    }
  }
</script>

<Dialog bind:open={bugReport.open}>
  <DialogContent class="max-h-[85dvh] overflow-y-auto sm:max-w-lg">
    <DialogHeader>
      <DialogTitle>{t('bugreport.title')}</DialogTitle>
    </DialogHeader>
    <div class="space-y-4">
      <div class="space-y-1.5">
        <Label for="bug-what">{t('bugreport.what')}</Label>
        <Textarea id="bug-what" rows={4} bind:value={what} />
      </div>
      <div class="space-y-1.5">
        <Label for="bug-expected">{t('bugreport.expected')}</Label>
        <Textarea id="bug-expected" rows={2} bind:value={expected} />
      </div>
      <div class="space-y-1.5">
        <Label for="bug-screenshot">{t('bugreport.screenshot')}</Label>
        <input
          id="bug-screenshot"
          type="file"
          accept="image/png,image/jpeg,image/webp"
          class="block w-full text-sm file:mr-3 file:rounded-md file:border file:bg-background file:px-3 file:py-1.5 file:text-sm"
          onchange={(e) => (screenshot = e.currentTarget.files?.[0] ?? null)}
        />
      </div>
      {#if context}
        <Collapsible.Root bind:open={showContext}>
          <Collapsible.Trigger class="flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
            <ChevronDown size={16} class="transition-transform duration-200 {showContext ? 'rotate-180' : ''}" />
            {t('bugreport.context')}
          </Collapsible.Trigger>
          <Collapsible.Content class="overflow-hidden data-[state=closed]:animate-collapsible-up data-[state=open]:animate-collapsible-down">
            <pre class="mt-2 max-h-48 overflow-auto rounded-md border bg-muted/40 p-3 text-xs">{JSON.stringify(context, null, 2)}</pre>
          </Collapsible.Content>
        </Collapsible.Root>
      {/if}
      <p class="text-xs text-muted-foreground">{t('bugreport.security')}</p>
    </div>
    <DialogFooter>
      <Button variant="ghost" onclick={() => (bugReport.open = false)}>{t('common.cancel')}</Button>
      <Button disabled={sending || !what.trim()} onclick={send}>{t('bugreport.send')}</Button>
    </DialogFooter>
  </DialogContent>
</Dialog>
