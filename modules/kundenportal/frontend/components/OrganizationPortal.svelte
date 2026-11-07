<!--
  Was das Kunden-Portal zur Seite der Organisation im CRM beiträgt (`contributions['crm.organization']`):
  die Zugänge (nur Admins) und der Ansprechpartner im Portal (0.5, wer das CRM sieht).
-->
<script lang="ts">
  import OrganizationContact from './OrganizationContact.svelte';
  import PortalAccounts from './PortalAccounts.svelte';

  let { organizationId }: { organizationId: string } = $props();
</script>

<PortalAccounts {organizationId} />
<OrganizationContact {organizationId} />
