<!--
  Organisationen in offenen Status („Leads“), darunter die neuen der letzten 7 Tage mit Trend
  gegenüber der Woche davor (Baustein Kennzahl, Core 1.3.2). Kunden im Tooltip. Seit CRM 0.7 aus
  `crm_organizations` - die Organisation führt den Status -, gezählt am Server.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { db } from '#core/api/db.ts';
  import { Stat, change } from '#core/design/ui/stat/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { OPEN_STATUSES } from '../lib/status';

  // Die Grösse braucht dieses Widget nicht; die Props bleiben für den Vertrag.
  let {}: WidgetProps = $props();

  const WEEK = 7 * 24 * 60 * 60 * 1000;
  let open = $state<number | null>(null);
  let customers = $state<number | null>(null);
  let fresh = $state<number | null>(null);
  let before = $state<number | null>(null);

  async function count(build: (q: ReturnType<typeof db.from>) => unknown): Promise<number | null> {
    const query = db.from('crm_organizations').select('*', { count: 'exact', head: true });
    build(query);
    const { count, error } = (await query) as { count?: number; error: unknown };
    return error ? null : (count ?? 0);
  }

  onMount(async () => {
    const now = Date.now();
    const weekAgo = new Date(now - WEEK).toISOString();
    const twoWeeksAgo = new Date(now - 2 * WEEK).toISOString();
    // Nacheinander, nicht gleichzeitig: SQLite (Entwicklung, kleine Server) sperrt sonst.
    open = await count((q) => q.in('status', [...OPEN_STATUSES]));
    customers = await count((q) => q.eq('status', 'kunde'));
    fresh = await count((q) => q.gte('created_at', weekAgo));
    before = await count((q) => q.gte('created_at', twoWeeksAgo).lt('created_at', weekAgo));
  });
</script>

<div title={t('crm.widget.leads.customers', { count: customers ?? '–' })}>
  <Stat
    label={t('crm.widget.leads.openLabel')}
    value={open === null ? '–' : String(open)}
    delta={fresh === null ? undefined : change(fresh, before)}
    caption={fresh === null ? undefined : t('crm.widget.leads.fresh', { count: fresh })}
    deltaHint={t('crm.widget.leads.freshHint')}
  />
</div>
