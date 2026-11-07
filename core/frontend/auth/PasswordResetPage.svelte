<script lang="ts">
  import { BRAND } from '#core/design/brand/brand.ts';
  import { brand, refreshBrand } from '#core/design/brand/brandState.svelte.ts';
  import BackgroundImage from '#core/design/brand/BackgroundImage.svelte';
  import { page } from '$app/state';
  import { csrfToken } from '#core/api/csrf.ts';
  import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Card, CardContent, CardHeader, CardTitle } from '#core/design/ui/card/index.ts';
  import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
  import { CircleAlert } from '@lucide/svelte';
  import PageShell from '#core/shell/PageShell.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  void refreshBrand();

  /**
   * Passwort vergessen (Core 1.3) - zwei Schritte auf einer Seite:
   * ohne `uid`/`token` den Link anfordern, mit ihnen (aus der Mail) das neue Passwort setzen.
   * Dieselbe Seite dient der Einladung eines Kunden-Zugangs.
   */
  const uid = $derived(page.url.searchParams.get('uid') ?? '');
  const token = $derived(page.url.searchParams.get('token') ?? '');

  let login = $state('');
  let password = $state('');
  let repeat = $state('');
  let busy = $state(false);
  let error = $state('');
  let done = $state('');

  async function post(url: string, body: unknown) {
    const response = await apiFetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: JSON.stringify(body)
    });
    const data = await readJson(response);
    if (!response.ok) throw new Error(failureMessage(response, data));
  }

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (busy) return;
    error = '';
    if (uid && password !== repeat) {
      error = t('auth.password.mismatch');
      return;
    }
    busy = true;
    try {
      if (uid) {
        await post('/api/auth/password-reset/confirm', { uid, token, new_password: password });
        done = t('auth.reset.done');
      } else {
        await post('/api/auth/password-reset', { login });
        done = t('auth.reset.sent');
      }
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = false;
    }
  }
</script>

<svelte:head>
  <title>{t('auth.reset.pageTitle', { brand: BRAND.name })}</title>
</svelte:head>

<BackgroundImage light={brand.loginBackground} dark={brand.loginBackgroundDark} />
<PageShell width="sm" padded={false} class="relative z-10 grid h-full place-items-center">
  <div class="w-full space-y-8">
    <h1 class="mx-auto flex w-fit justify-center">
      <img src={brand.logoLight} alt={BRAND.name} class="h-10 w-auto dark:hidden" />
      <img src={brand.logoDark} alt={BRAND.name} class="hidden h-10 w-auto dark:block" />
    </h1>

    <Card class="w-full">
      <CardHeader>
        <CardTitle class="text-lg font-semibold tracking-tight">{uid ? t('auth.reset.setTitle') : t('auth.reset.title')}</CardTitle>
      </CardHeader>
      <CardContent>
        {#if done}
          <div class="space-y-4">
            <p class="text-sm">{done}</p>
            <Button href="/login" variant={uid ? 'default' : 'outline'} class="w-full">{t('auth.reset.toLogin')}</Button>
          </div>
        {:else}
          <form class="space-y-4" onsubmit={submit}>
            {#if uid}
              <div class="space-y-1.5">
                <Label for="new-password">{t('auth.password.new')}</Label>
                <Input id="new-password" type="password" autocomplete="new-password" bind:value={password} />
                <p class="text-xs text-muted-foreground">{t('auth.password.rules')}</p>
              </div>
              <div class="space-y-1.5">
                <Label for="repeat-password">{t('auth.password.repeat')}</Label>
                <Input id="repeat-password" type="password" autocomplete="new-password" bind:value={repeat} />
              </div>
            {:else}
              <div class="space-y-1.5">
                <Label for="reset-login">{t('auth.reset.login')}</Label>
                <!-- svelte-ignore a11y_autofocus -->
                <Input id="reset-login" autocomplete="username" autofocus bind:value={login} />
              </div>
            {/if}
            {#if error}
              <Alert variant="destructive">
                <CircleAlert />
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            {/if}
            <Button type="submit" class="w-full" disabled={busy || (uid ? !password || !repeat : !login.trim())}>
              {busy ? t('auth.busy') : uid ? t('auth.reset.set') : t('auth.reset.submit')}
            </Button>
            <p class="text-xs text-muted-foreground"><a href="/login" class="hover:text-foreground hover:underline">{t('auth.reset.toLogin')}</a></p>
          </form>
        {/if}
      </CardContent>
    </Card>
  </div>
</PageShell>
