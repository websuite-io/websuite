<script lang="ts">
  import { mediaDevices, type DeviceKind } from '#core/platform/mediaDevices.svelte.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Field, FieldDescription, FieldLabel } from '#core/design/ui/field/index.ts';
  import * as Select from '#core/design/ui/select/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  interface Props {
    kind: DeviceKind;
    label: string;
    fallbackName: string;
    disabled?: boolean;
    onchange?: (deviceId: string | null) => void;
  }

  // Runes mode on purpose: this component reads rune-backed getters off
  // `mediaDevices`. A legacy `$:` statement resolves its dependencies at compile
  // time from the referenced variable (`mediaDevices`, an import that never
  // reassigns), so the list would not refresh when devices or labels change.
  let { kind, label, fallbackName, disabled = false, onchange }: Props = $props();

  let requesting = $state(false);

  let selectId = $derived(`device-select-${kind}`);
  let devices = $derived(
    kind === 'audioinput' ? mediaDevices.audioInputs : mediaDevices.videoInputs
  );
  let labelsKnown = $derived(devices.some((d) => !!d.label));

  /**
   * Das leere Gerät heisst `standard`, nicht `''`.
   *
   * Die Select-Komponente behandelt den Leerstring als „nichts gewählt" und
   * zeigt dann den Platzhalter - „Standardgerät" ist aber eine echte Wahl und
   * muss als solche dastehen. Übersetzt wird an den zwei Stellen unten.
   */
  const DEFAULT_VALUE = 'standard';

  let selected = $derived(mediaDevices.selectedId(kind) ?? DEFAULT_VALUE);

  let selectedLabel = $derived.by(() => {
    const id = mediaDevices.selectedId(kind);
    if (!id) return t('devices.default');
    const index = devices.findIndex((device) => device.deviceId === id);
    if (index < 0) return t('devices.default');
    return devices[index].label || `${fallbackName} ${index + 1}`;
  });

  function handleChange(value: string) {
    const deviceId = value === DEFAULT_VALUE ? null : value;
    mediaDevices.select(kind, deviceId);
    onchange?.(deviceId);
  }

  async function unlock() {
    requesting = true;
    try {
      await mediaDevices.requestAccess(kind);
    } finally {
      requesting = false;
    }
  }
</script>

<Field>
  {#snippet children()}
    <FieldLabel for={selectId}>
      {#snippet children()}{label}{/snippet}
    </FieldLabel>

    {#if devices.length === 0}
      <!-- Browsers hand out neither device ids nor labels until access has been
           granted once. Without this the control rendered nothing at all and the
           picker simply appeared to be broken. -->
      <Button size="sm" variant="outline" onclick={unlock} disabled={requesting || disabled}>
        {requesting ? t('devices.requesting') : t('devices.show')}
      </Button>
    {:else}
      <Select.Root type="single" value={selected} onValueChange={handleChange} {disabled}>
        {#snippet children()}
          <Select.Trigger id={selectId} class="w-full">
            {#snippet children()}{selectedLabel}{/snippet}
          </Select.Trigger>
          <Select.Content>
            {#snippet children()}
              <Select.Item value={DEFAULT_VALUE} label={t('devices.default')} />
              {#each devices as device, index (device.deviceId)}
                <Select.Item
                  value={device.deviceId}
                  label={device.label || `${fallbackName} ${index + 1}`}
                />
              {/each}
            {/snippet}
          </Select.Content>
        {/snippet}
      </Select.Root>

      {#if !labelsKnown}
        <FieldDescription>
          {#snippet children()}
            <button type="button" class="underline" onclick={unlock} disabled={requesting}>
              {requesting ? t('devices.requesting') : t('devices.showNames')}
            </button>
          {/snippet}
        </FieldDescription>
      {/if}
    {/if}
  {/snippet}
</Field>
