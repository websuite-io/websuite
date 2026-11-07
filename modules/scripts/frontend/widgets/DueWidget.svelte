<!--
  Fällige Übungen fürs Dashboard - echte Daten, nach derselben Regel wie die
  Seite „Fällige Übung“ (`isDue` in `lib/review.ts`). Das Dashboard kennt
  dieses Widget nicht; es steht in `register()` dieses Moduls.
-->
<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { onMount } from 'svelte';
  import { db } from '#core/api/db.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { loadProgressMap } from '../lib/progressStore';
  import { isDue } from '../lib/review';
  import type { ScriptSection } from '../types';

  let { report, size }: WidgetProps = $props();
  let due = $state<number | null>(null);

  onMount(async () => {
    const user = $currentUser;
    if (!user) return;
    const { data: rows } = await db.from('scripts').select('id, archived, is_template').eq('user_id', user.id);
    // Archivierte Skripte und Vorlagen übt man nicht (1.0).
    const list = (rows ?? []).filter((s: { archived?: boolean; is_template?: boolean }) => !s.archived && !s.is_template);
    const { data: sections } = await db.from('script_sections').select('*');
    const own = new Set((list ?? []).map((s: { id: string }) => s.id));
    const mine = ((sections ?? []) as ScriptSection[]).filter((s) => own.has(s.script_id) && !s.links_to_script_id);
    const progress = await loadProgressMap(user.id, mine.map((s) => s.id));
    const now = new Date();
    due = mine.filter((s) => isDue(progress.get(s.id) ?? {}, now)).length;
    report(due ? { tone: 'warning', label: t('scripts.widget.due.today') } : { tone: 'ok', label: t('scripts.widget.due.done') });
  });
</script>

<div class="flex h-full flex-col">
  <p class="text-3xl font-semibold tracking-tight tabular-nums">{due ?? '–'}</p>
  {#if size.h >= 2 && due}
    <Button size="sm" variant="outline" class="mt-auto w-fit" href="/scripts/practice">{t('scripts.ui.jetztUeben')}</Button>
  {/if}
</div>
