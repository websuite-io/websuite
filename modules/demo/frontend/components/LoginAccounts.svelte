<script lang="ts">
  import { onMount } from 'svelte';
  import { FlaskConical } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { getLoginAccounts, type DemoAccount } from '../api';

  /**
   * Die Demo-Zugänge unter der Karte auf der Anmeldeseite (Steckplatz `login`). Der Server antwortet
   * nur auf einer Demo-Instanz mit eingeschaltetem Schalter; sonst bleibt die Liste leer und nichts steht da.
   */
  let accounts = $state<DemoAccount[]>([]);

  onMount(async () => {
    try {
      accounts = (await getLoginAccounts()).accounts;
    } catch {
      accounts = [];
    }
  });
</script>

{#if accounts.length}
  <div class="space-y-3 rounded-lg border bg-card p-4 sm:p-5">
    <h2 class="flex items-center gap-2 text-sm font-medium"><FlaskConical size={16} class="text-warning" />{t('demo.login.title')}</h2>
    <ul class="space-y-1.5 text-sm">
      {#each accounts as account (account.username)}
        <li class="flex flex-col">
          <span class="text-muted-foreground">{t(`demo.accounts.role.${account.role}`)}</span>
          <span class="font-mono text-xs">{account.username} · {account.password}</span>
        </li>
      {/each}
    </ul>
  </div>
{/if}
