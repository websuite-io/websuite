<script lang="ts">
  import { Button } from '#core/design/ui/button/index.ts';
  import { Field, FieldDescription, FieldLabel } from '#core/design/ui/field/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { TriangleAlert } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * „Alles ersetzen" - mit einem getippten Benutzernamen, nicht mit einem Häkchen.
   *
   * Ein eigener Dialog und **keine** Erweiterung von `confirm-dialog`: der hat
   * genau eine Aufgabe (eine Frage, zwei Knöpfe), und eine ist genug. Ein
   * Eingabefeld hineinzuschrauben würde ihn für die zwanzig anderen Aufrufstellen
   * verkomplizieren, die keines brauchen.
   *
   * Der Server prüft denselben Namen noch einmal. Dieser Dialog ist die
   * Bequemlichkeit, nicht die Sicherung.
   */
  interface Props {
    open: boolean;
    username: string;
    filename: string;
    busy?: boolean;
    onconfirm: (confirm: string) => void;
    oncancel: () => void;
  }

  let { open, username, filename, busy = false, onconfirm, oncancel }: Props = $props();

  let typed = $state('');
  let dialog = $state<HTMLDialogElement | null>(null);

  let matches = $derived(typed === username);

  // Geteilt um die Platzhalter: Dateiname und Benutzername stehen hervorgehoben da.
  let text = $derived(t('backup.replace.text').split('{filename}'));
  let typeToConfirm = $derived(t('backup.replace.typeToConfirm').split('{username}'));

  $effect(() => {
    if (!dialog) return;
    if (open && !dialog.open) {
      typed = '';
      // `showModal` statt `show`: nur so liegt der Rest der Seite im
      // Hintergrund des Top Layers und ist `inert`.
      dialog.showModal();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  });

  function submit(event: SubmitEvent) {
    event.preventDefault();
    if (!matches || busy) return;
    onconfirm(typed);
  }
</script>

<dialog
  bind:this={dialog}
  class="m-auto w-[min(32rem,calc(100vw-2rem))] rounded-lg border bg-card p-6 text-card-foreground shadow-lg"
  oncancel={(event) => {
    // Escape: der Dialog würde sich selbst schliessen, aber der Zustand oben
    // wüsste nichts davon.
    event.preventDefault();
    if (!busy) oncancel();
  }}
>
  <form class="space-y-5" onsubmit={submit}>
    <div class="flex gap-3">
      <TriangleAlert class="mt-0.5 size-5 shrink-0 text-destructive" />
      <div class="space-y-1">
        <h2 class="text-lg font-semibold tracking-tight">{t('backup.replace.title')}</h2>
        <p class="text-sm text-muted-foreground">
          {text[0]}<span class="font-medium text-foreground">{filename}</span>{text[1] ?? ''}
        </p>
      </div>
    </div>

    <Field>
      {#snippet children()}
        <FieldLabel for="replace-confirm">
          {#snippet children()}{typeToConfirm[0]}<code class="font-mono">{username}</code>{typeToConfirm[1] ?? ''}{/snippet}
        </FieldLabel>
        <Input id="replace-confirm" bind:value={typed} autocomplete="off" disabled={busy} />
        <FieldDescription>
          {#snippet children()}
            {t('backup.replace.why')}
          {/snippet}
        </FieldDescription>
      {/snippet}
    </Field>

    <div class="flex justify-end gap-2">
      <!-- Der Fokus startet auf „Abbrechen" - wie im Bestätigungsdialog, und
           aus demselben Grund. -->
      <Button type="button" variant="outline" onclick={oncancel} disabled={busy}>
        {t('common.cancel')}
      </Button>
      <Button type="submit" variant="destructive" disabled={!matches || busy}>
        {busy ? t('backup.import.reading') : t('backup.replace.confirm')}
      </Button>
    </div>
  </form>
</dialog>
