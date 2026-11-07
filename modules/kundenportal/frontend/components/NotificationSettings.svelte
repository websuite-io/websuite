<!--
  „Benachrichtigungen“ auf der Kontoseite des Portals (0.6): welche Mails dieser Zugang bekommt -
  Antworten des Teams, Status, die Frage nach der Zufriedenheit (nur mit `tickets.zufriedenheit`), dazu die
  Mails, die Erweiterungen anmelden (`more`, etwa „Neue Fragen für Sie“ von `kundenportal.bausteine` - Name und
  Tooltip aus deren Texten: `<kennung>.mail`, `<kennung>.mailHint`).
  Jeder Schalter speichert sofort (`backend/profile.py`).
-->
<script lang="ts">
  import { toast } from 'svelte-sonner';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { saveNotifications } from '../lib/api';
  import type { PortalNotifications } from '../types';

  let { value = $bindable() }: { value: PortalNotifications } = $props();

  type Kind = 'replies' | 'status' | 'rating';
  const kinds = $derived<Kind[]>(value.rating_available ? ['replies', 'status', 'rating'] : ['replies', 'status']);
  let busy = $state(false);

  async function toggle(kind: Kind, checked: boolean) {
    const before = value[kind];
    value = { ...value, [kind]: checked };
    busy = true;
    try {
      value = await saveNotifications({ [kind]: checked });
      toast.success(t('kundenportal.notify.saved'));
    } catch (e) {
      value = { ...value, [kind]: before };
      toast.error(t('kundenportal.notify.failed'), { description: (e as Error).message });
    } finally {
      busy = false;
    }
  }

  async function toggleMore(kind: string, checked: boolean) {
    const before = value.more;
    value = { ...value, more: value.more.map((m) => (m.kind === kind ? { ...m, on: checked } : m)) };
    busy = true;
    try {
      value = await saveNotifications({ more: { [kind]: checked } });
      toast.success(t('kundenportal.notify.saved'));
    } catch (e) {
      value = { ...value, more: before };
      toast.error(t('kundenportal.notify.failed'), { description: (e as Error).message });
    } finally {
      busy = false;
    }
  }
</script>

<SettingsSection title={t('kundenportal.notify.title')} description={t('kundenportal.notify.hint')}>
  <div class="space-y-4">
    {#each kinds as kind (kind)}
      <div class="flex items-center justify-between gap-4">
        <Label for="notify-{kind}" class="inline-flex items-center gap-1.5">
          {t(`kundenportal.notify.${kind}`)}<InfoHint text={t(`kundenportal.notify.${kind}Hint`)} />
        </Label>
        <Switch id="notify-{kind}" checked={value[kind]} disabled={busy} onCheckedChange={(checked) => toggle(kind, checked)} />
      </div>
    {/each}
    {#each value.more ?? [] as more (more.kind)}
      {@const id = `notify-${more.kind.replace(/\W/g, '-')}`}
      <div class="flex items-center justify-between gap-4">
        <Label for={id} class="inline-flex items-center gap-1.5">
          {t(`${more.kind}.mail`)}<InfoHint text={t(`${more.kind}.mailHint`)} />
        </Label>
        <Switch {id} checked={more.on} disabled={busy} onCheckedChange={(checked) => toggleMore(more.kind, checked)} />
      </div>
    {/each}
  </div>
</SettingsSection>
