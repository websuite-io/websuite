<script lang="ts">
  /**
   * Die Felder eines NocoDB-Datensatzes als Liste: Name klein darüber, Wert
   * darunter, Adressen als Link. `order` legt die Reihenfolge fest (die Spalten
   * der Tabelle); Felder, die dort fehlen, kommen danach.
   */
  let {
    values,
    order = [],
    hide = ['Id', 'CreatedAt', 'UpdatedAt']
  }: { values: Record<string, unknown>; order?: string[]; hide?: string[] } = $props();

  let entries = $derived.by(() => {
    const keys = Object.keys(values).filter((key) => !hide.includes(key));
    const rank = (key: string) => {
      const i = order.indexOf(key);
      return i === -1 ? order.length : i;
    };
    return keys.sort((a, b) => rank(a) - rank(b)).map((key) => [key, values[key]] as const);
  });

  function isUrl(value: unknown): value is string {
    return typeof value === 'string' && /^https?:\/\/\S+$/i.test(value);
  }
</script>

<dl class="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
  {#each entries as [key, value] (key)}
    <div class="min-w-0 space-y-0.5">
      <dt class="text-xs text-muted-foreground">{key}</dt>
      <dd class="break-words whitespace-pre-line">
        {#if isUrl(value)}
          <a class="text-primary hover:underline" href={value} target="_blank" rel="noopener noreferrer">{value}</a>
        {:else}
          {String(value)}
        {/if}
      </dd>
    </div>
  {/each}
</dl>
