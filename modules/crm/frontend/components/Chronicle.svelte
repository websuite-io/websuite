<script lang="ts">
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import { Marker, MarkerContent, MarkerIcon } from '#core/design/ui/marker/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Phone, Mail, StickyNote, ArrowRightLeft, Pencil, Plus, CalendarCheck, Merge } from '@lucide/svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import type { Activity, ActivityKind, TeamMember } from '../types';
  import { byDay, describe, KIND_LABELS, personName } from '../lib/chronicle';

  /**
   * Die Chronik einer Organisation oder eines Kontakts.
   *
   * Zeitlich sortiert, nach Tagen gegliedert, jeder Eintrag verlinkt auf
   * die Person (seit CRM 0.9 ohne Lead). Gezeichnet mit `Marker` aus shadcn-svelte - so legt es die
   * Funktionsliste fest.
   */
  interface Props {
    activities: Activity[];
    people: Map<number, TeamMember>;
    loading?: boolean;
  }

  let { activities, people, loading = false }: Props = $props();

  const ICONS: Record<ActivityKind, typeof Phone> = {
    call: Phone,
    email: Mail,
    note: StickyNote,
    status_change: ArrowRightLeft,
    change: Pencil,
    created: Plus,
    followup: CalendarCheck,
    merged: Merge
  };

  let days = $derived(byDay(activities, language.locale));

  function time(iso: string) {
    return new Date(iso).toLocaleTimeString(language.locale, { hour: '2-digit', minute: '2-digit' });
  }
</script>

{#if loading}
  <div class="space-y-3">
    {#each [1, 2, 3] as i (i)}<Skeleton class="h-10 w-full" />{/each}
  </div>
{:else if days.length === 0}
  <p class="text-sm text-muted-foreground">{t('crm.chronicle.empty')}</p>
{:else}
  <div class="space-y-5">
    {#each days as day (day.day)}
      <section class="space-y-3">
        <Marker variant="separator"><MarkerContent>{day.label}</MarkerContent></Marker>
        <ol class="space-y-3">
          {#each day.entries as entry (entry.id)}
            {@const Icon = ICONS[entry.kind]}
            <li>
              <Marker class="items-start">
                <MarkerIcon class="mt-0.5"><Icon /></MarkerIcon>
                <MarkerContent class="flex-1 space-y-0.5">
                  <div class="flex flex-wrap items-baseline gap-x-2 text-foreground">
                    <span class="font-medium">{t(KIND_LABELS[entry.kind])}</span>
                    <span class="text-xs text-muted-foreground">
                      {time(entry.occurred_at)} · {personName(entry.user_id != null ? people.get(entry.user_id) : null, t)}
                      · <RecordNumber value={entry.display_id} />
                    </span>
                  </div>
                  {@const text = describe(entry, people, t)}
                  {#if text}
                    <div>{text}</div>
                  {/if}
                  {#if entry.notes}
                    <p class="whitespace-pre-line text-foreground/90">{entry.notes}</p>
                  {/if}
                  <div class="flex flex-wrap gap-x-3 text-xs">
                    {#if entry.contact_id}
                      <a href="/crm/kontakt/{entry.contact_id}">
                        {[entry.contact_first_name, entry.contact_last_name].filter(Boolean).join(' ') || t('crm.field.contact')}
                      </a>
                    {/if}
                    {#if entry.script_id && modules.find('scripts') && modules.isAvailable('scripts')}
                      <!-- Nur wer das Skript besitzt, kann es öffnen; der Titel steht trotzdem. Ohne Modul Skript (seit CRM 0.8 möglich) kein Link. -->
                      <a href="/scripts/{entry.script_id}">{t('crm.chronicle.openScript')}</a>
                    {/if}
                  </div>
                </MarkerContent>
              </Marker>
            </li>
          {/each}
        </ol>
      </section>
    {/each}
  </div>
{/if}
