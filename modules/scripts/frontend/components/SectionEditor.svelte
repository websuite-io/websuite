<script lang="ts">
  import type { ScriptSection } from '#modules/scripts/frontend/types.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import TagInput from '#modules/scripts/frontend/components/TagInput.svelte';
  import KeyPointsInput from '#modules/scripts/frontend/components/KeyPointsInput.svelte';
  import ScriptTextPreview from '#modules/scripts/frontend/components/ScriptTextPreview.svelte';
  import { suggestKeyWords } from '#modules/scripts/frontend/lib/gist.ts';
  import { formatSeconds, sizeHint, spokenSeconds, SIZE_HINT_TEXT } from '#modules/scripts/frontend/lib/chunkSize.ts';
  import { splitPoints } from '#modules/scripts/frontend/lib/chunkSize.ts';
  import { Scissors } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import OutcomeSelect from '#modules/scripts/frontend/components/OutcomeSelect.svelte';

  /**
   * Everything about one passage, in one place.
   *
   * It used to exist twice: the list had the text, the tree panel had the
   * goal and the grading, and neither said so. Editing a passage therefore
   * meant knowing which of the two views held the field you wanted. One
   * component, used by both, is most of what made the editor confusing.
   */
  interface Props {
    section: ScriptSection;
    /** Splitting is only offered where the list can absorb the new passage. */
    onsplit?: (at: number) => void;
    /** Off for a script that is settled - see `Script.notes_enabled`. */
    notesEnabled?: boolean;
    /** Ein Telefonskript: dann kann der Abschnitt eine Bedeutung beim Anruf tragen. */
    phone?: boolean;
    onchange?: () => void;
  }

  let { section = $bindable(), onsplit, notesEnabled = true, phone = false, onchange }: Props = $props();

  let seconds = $derived(spokenSeconds(section.section_text));
  let hint = $derived(sizeHint(section.section_text));
  let cuts = $derived(onsplit ? splitPoints(section.section_text) : []);

  function setGrading(grading: 'verbatim' | 'gist') {
    section.grading = grading;
    // An empty key-word list would mean "nothing has to be said" and pass
    // everything, so switching proposes a starting point to correct.
    if (grading === 'gist' && (section.key_words ?? []).length === 0) {
      section.key_words = suggestKeyWords(section.section_text);
    }
    onchange?.();
  }
</script>

<div class="space-y-4">
  <div class="space-y-1.5">
    <Textarea
      bind:value={section.section_text}
      placeholder={t('scripts.ui.textDesAbschnitts')}
      rows={5}
      spellcheck="true"
      class="font-mono text-sm"
      oninput={() => onchange?.()}
    />

    <div class="flex flex-wrap items-center justify-between gap-2">
      <!-- The length is the most honest measure of "one thought", so it sits
           next to the text rather than in a panel somewhere. -->
      <p
        class="text-xs {hint === 'long'
          ? 'text-warning-subtle-foreground'
          : 'text-muted-foreground'}"
      >
        {formatSeconds(seconds)} · {t(SIZE_HINT_TEXT[hint])}
      </p>

      {#if hint === 'long' && cuts.length > 0 && onsplit}
        <Button size="sm" variant="outline" onclick={() => onsplit(cuts[Math.floor(cuts.length / 2)])}>
          <Scissors size={13} class="mr-1.5" />
          {t('scripts.ui.inDerMitteTeilen')}
        </Button>
      {/if}
    </div>

  </div>

  <div class="space-y-1.5">
    <Label class="gap-1.5">{t('scripts.ui.zielDiesesAbschnitts')} <InfoHint text={t('scripts.edit.goalHint')} /></Label>
    <Input
      bind:value={section.goal}
      placeholder={t('scripts.ui.zBBedarfSichtbarMachen')}
      oninput={() => onchange?.()}
    />
  </div>

  <!--
    Steht bei "Ziel" und nicht bei den Schlüsselwörtern, obwohl beides Listen
    kurzer Texte sind: Ziel und Stichpunkte sind Hilfe, Bewertung und
    Schlüsselwörter sind Anforderung. Die beiden Paare auseinanderzuhalten ist
    der ganze Grund, warum es ein zweites Feld gibt.
  -->
  <div class="space-y-1.5">
    <Label class="gap-1.5">{t('scripts.edit.keyPoints')} <InfoHint text={t('scripts.edit.keyPointsHint')} /></Label>
    <KeyPointsInput
      points={section.key_points ?? []}
      onchange={(points) => {
        section.key_points = points;
        onchange?.();
      }}
    />
  </div>

  <div class="space-y-1.5">
    <Label class="gap-1.5">{t('scripts.ui.bewertung')} <InfoHint text={t('scripts.edit.gradingHint')} /></Label>
    <div class="flex flex-wrap gap-2">
      <Button
        size="sm"
        variant={(section.grading ?? 'verbatim') === 'verbatim' ? 'default' : 'outline'}
        onclick={() => setGrading('verbatim')}
      >
        {t('scripts.edit.verbatim')}
      </Button>
      <Button
        size="sm"
        variant={section.grading === 'gist' ? 'default' : 'outline'}
        onclick={() => setGrading('gist')}
      >
        {t('scripts.edit.gist')}
      </Button>
    </div>
  </div>

  {#if section.grading === 'gist'}
    <div class="space-y-1.5">
      <Label class="gap-1.5">{t('scripts.edit.keywords')} <InfoHint text={t('scripts.edit.keywordsHint')} /></Label>
      <TagInput
        tags={section.key_words ?? []}
        onchange={(words) => {
          section.key_words = words;
          onchange?.();
        }}
      />
    </div>
  {/if}

  {#if phone}
    <!-- Ein Abschnitt wie „Termin vereinbart“ ist selbst schon ein Ergebnis,
         egal über welche Antwort man hinkommt (Skript 0.11). -->
    <div class="space-y-1.5">
      <Label for="outcome-{section.id}" class="gap-1.5">
        {t('scripts.outcome.label')} <InfoHint text={t('scripts.outcome.hint')} />
      </Label>
      <OutcomeSelect
        id="outcome-{section.id}"
        value={section.outcome}
        onchange={(next) => {
          section.outcome = next;
          onchange?.();
        }}
      />
    </div>
  {/if}

  {#if notesEnabled}
    <!-- Ganz unten, weil die Notiz nicht zum Vortrag gehört: sie ist, was am
         Abschnitt noch zu tun ist, meistens in der Übung notiert. -->
    <div class="space-y-1.5">
      <Label class="gap-1.5">{t('scripts.edit.note')} <InfoHint text={t('scripts.edit.noteHint')} /></Label>
      <!-- Nicht `bind:value`: Abschnitte aus der Zeit vor dem Feld haben
           `null` stehen, und das ist kein Textwert. -->
      <Textarea
        value={section.note ?? ''}
        placeholder={t('scripts.ui.zBEinstiegIstZu')}
        rows={2}
        spellcheck="true"
        oninput={(event) => {
          section.note = (event.target as HTMLTextAreaElement).value;
          onchange?.();
        }}
      />
    </div>
  {/if}

  {#if section.section_text.trim()}
    <ScriptTextPreview text={section.section_text} />
  {/if}
</div>
