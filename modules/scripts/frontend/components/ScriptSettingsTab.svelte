<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Field, FieldDescription, FieldLabel } from '#core/design/ui/field/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import RecordingStorage from './RecordingStorage.svelte';
  import { RadioGroup, RadioGroupItem } from '#core/design/ui/radio-group/index.ts';
  import * as Select from '#core/design/ui/select/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import type { ModuleSettingsTabProps } from '#core/platform/moduleSettings.ts';
  import { localModels } from '#modules/scripts/frontend/lib/localRecognition.svelte.ts';
  import type { ScriptSettings, SpeechEngine } from '../lib/settings';

  /**
   * Der Reiter „Üben": Bewertung und Spracherkennung.
   *
   * Stand bis zum Umbau nach dem White Paper mitten in der Einstellungsseite der
   * Plattform. Jetzt zeichnet das Modul ihn selbst; die Seite reicht die Werte
   * des Entwurfs und die Rückrufe herein und speichert mit ihrem einen Knopf.
   */
  let { values, set, isDirty, discard }: ModuleSettingsTabProps = $props();

  let settings = $derived(values as unknown as ScriptSettings);

  /*
   * Wohin das Audio geht, steht bei jeder Wahl - nicht nur bei der, die den
   * Rechner nicht verlässt. Bis 0.7 trug nur „Lokal" diesen Satz, und wer die
   * Vorgabe liess, erfuhr nie, dass seine Stimme in Chrome an Google ging.
   */
  const ENGINES = [
    {
      id: 'auto',
      label: t('scripts.msg.automatisch'),
      hint: t('scripts.msg.nimmtDieErkennungDesBrowsers')
    },
    {
      id: 'webspeech',
      label: 'Web Speech',
      hint: t('scripts.msg.schnellBrauchtChromeOderSafari')
    },
    {
      id: 'local',
      label: t('scripts.msg.lokalWhisper'),
      hint: t('scripts.msg.laeuftAufDiesemRechner2')
    }
  ] as const;

  const GRADING = [
    { key: 'wrong_word_penalty', label: t('scripts.msg.falscheWoerter'), hint: t('scripts.msg.abzugProFalschemWort') },
    { key: 'missing_word_penalty', label: t('scripts.msg.fehlendeWoerter'), hint: t('scripts.msg.abzugProFehlendemWort') },
    {
      key: 'extra_word_penalty',
      label: t('scripts.msg.zusaetzlicheWoerter'),
      hint: t('scripts.msg.abzugProWortDasNicht')
    },
    { key: 'success_reward', label: t('scripts.msg.perfekteEingabe'), hint: t('scripts.msg.punkteBeiFehlerfreierEingabe') }
  ] as const;

  let whisperLabel = $derived(
    t(localModels().find((model) => model.id === settings.whisper_model)?.label ?? settings.whisper_model)
  );
</script>

<!-- Eine Wurzel mit `space-y-8` statt eines Abstand-Divs (Designrichtlinie). -->
<div class="space-y-8">
<SettingsSection
  title={t('scripts.ui.bewertung')}
  description={t('scripts.ui.wasEinFehlerKostetUnd')}
  dirty={isDirty('grading')}
  ondiscard={() => discard('grading')}
>
  <div class="grid gap-6 sm:grid-cols-2">
    {#each GRADING as entry (entry.key)}
      <Field>
        {#snippet children()}
          <FieldLabel for={entry.key}>
            {#snippet children()}{entry.label}{/snippet}
          </FieldLabel>
          <Input
            id={entry.key}
            type="number"
            step="0.1"
            min="0"
            max="5"
            value={settings[entry.key]}
            oninput={(event) => set(entry.key, Number(event.currentTarget.value))}
          />
          <FieldDescription>
            {#snippet children()}{entry.hint}{/snippet}
          </FieldDescription>
        {/snippet}
      </Field>
    {/each}
  </div>
</SettingsSection>


<SettingsSection
  title={t('scripts.ui.spracherkennung')}
  description={t('scripts.ui.giltFuerAlleDreiUebungen')}
  dirty={isDirty('recognition')}
  ondiscard={() => discard('recognition')}
>
  <div class="space-y-4">
    <RadioGroup
      value={settings.speech_engine}
      onValueChange={(value) => set('speech_engine', value as SpeechEngine)}
      class="gap-3"
    >
      {#snippet children()}
        {#each ENGINES.filter((e) => e.id !== 'local' || localModels().length > 0) as engine (engine.id)}
          <FieldLabel for={`engine-${engine.id}`}>
            {#snippet children()}
              <Field orientation="horizontal">
                {#snippet children()}
                  <RadioGroupItem value={engine.id} id={`engine-${engine.id}`} aria-labelledby={`engine-label-${engine.id}`} />
                  <div class="space-y-0.5">
                    <span id={`engine-label-${engine.id}`} class="text-sm font-medium">{engine.label}</span>
                    <FieldDescription>
                      {#snippet children()}{engine.hint}{/snippet}
                    </FieldDescription>
                  </div>
                {/snippet}
              </Field>
            {/snippet}
          </FieldLabel>
        {/each}
      {/snippet}
    </RadioGroup>

    <!-- Das Modell nur mit der Erweiterung `scripts.whisper`. -->
    {#if localModels().length}
    <Field>
      {#snippet children()}
        <FieldLabel for="whisper-model">
          {#snippet children()}{t('scripts.c.settings.whisperModel')}{/snippet}
        </FieldLabel>
        <Select.Root
          type="single"
          value={settings.whisper_model}
          onValueChange={(value) => set('whisper_model', value)}
        >
          {#snippet children()}
            <Select.Trigger id="whisper-model" class="w-full">
              {#snippet children()}{whisperLabel}{/snippet}
            </Select.Trigger>
            <Select.Content>
              {#snippet children()}
                {#each localModels() as model (model.id)}
                  <Select.Item value={model.id} label={t(model.label)} />
                {/each}
              {/snippet}
            </Select.Content>
          {/snippet}
        </Select.Root>
        <FieldDescription>
          {#snippet children()}
            {t('scripts.c.settings.whisperModelHint')}
          {/snippet}
        </FieldDescription>
      {/snippet}
    </Field>
    {/if}
  </div>
</SettingsSection>

<SettingsSection
  title={t('scripts.settings.reminder')}
  description={t('scripts.settings.reminderHint')}
  dirty={isDirty('reminder')}
  ondiscard={() => discard('reminder')}
>
  <Field orientation="horizontal">
    {#snippet children()}
      <Switch
        id="due-reminder"
        checked={settings.due_reminder}
        onCheckedChange={(value) => set('due_reminder', value === true)}
      />
      <FieldLabel for="due-reminder">
        {#snippet children()}{t('scripts.settings.reminderLabel')}{/snippet}
      </FieldLabel>
    {/snippet}
  </Field>
</SettingsSection>

<SettingsSection
  title={t('scripts.settings.recordings')}
  description={t('scripts.settings.recordingsHint')}
  dirty={isDirty('recordings')}
  ondiscard={() => discard('recordings')}
>
  <div class="space-y-4">
    <Field>
      {#snippet children()}
        <FieldLabel for="keep-days">
          {#snippet children()}{t('scripts.settings.keepDays')}{/snippet}
        </FieldLabel>
        <Input
          id="keep-days"
          type="number"
          min="0"
          max="3650"
          step="1"
          class="w-32"
          value={settings.recordings_keep_days}
          oninput={(event) => set('recordings_keep_days', Math.max(0, Math.round(Number(event.currentTarget.value) || 0)))}
        />
        <FieldDescription>
          {#snippet children()}{t('scripts.settings.keepDaysHint')}{/snippet}
        </FieldDescription>
      {/snippet}
    </Field>
    <RecordingStorage keepDays={settings.recordings_keep_days} />
  </div>
</SettingsSection>
</div>
