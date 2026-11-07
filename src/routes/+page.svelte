<script lang="ts">
  import { onMount, onDestroy } from 'svelte';
  import { goto } from '$app/navigation';
  import { currentUser } from '#core/auth/auth.ts';
  import { modules } from '#core/shell/registry.svelte.ts';

  let unsubscribe: (() => void) | undefined;

  onMount(() => {
    unsubscribe = currentUser.subscribe((user) => {
      if (user) {
        goto(modules.portalHome(user) ?? '/dashboard');
      } else {
        goto('/login');
      }
    });
  });

  onDestroy(() => {
    if (unsubscribe) {
      unsubscribe();
    }
  });
</script>

<div class="flex justify-center items-center min-h-screen">
  <div class="w-12 h-12 border-4 border-muted border-t-primary rounded-full animate-spin"></div>
</div>
