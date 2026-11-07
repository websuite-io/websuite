<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { db } from '#core/api/db.ts';
  import { canExport, currentUser } from '#core/auth/auth.ts';
  import * as DropdownMenu from '#core/design/ui/dropdown-menu/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { Download, FileText, FileType2 } from '@lucide/svelte';
  import { downloadBlob, exportFileName, scriptToOutline } from '#modules/scripts/frontend/lib/scriptExport.ts';
  import { activeExporters, type ScriptExporter } from '#modules/scripts/frontend/lib/documentFormats.ts';
  import { loadScriptBundle } from '#modules/scripts/frontend/lib/scriptVersions.ts';

  interface Props {
    scriptId: string;
  }

  let { scriptId }: Props = $props();

  let busy = $state(false);
  let error = $state('');

  /**
   * The script is fetched when the menu is used, not when the header is drawn.
   *
   * Exporting needs all three tables, and the header sits on every page of a
   * script - loading them up front would mean two extra requests on every
   * practice run for a menu nobody opened.
   */
  /** Text kann das Modul selbst; Word und weitere Formate bringen Erweiterungen mit (`scripts.word`). */
  async function run(kind: ScriptExporter | 'md') {
    if (busy || !$currentUser) return;
    busy = true;
    error = '';

    const bundle = await loadScriptBundle(scriptId, $currentUser.id);
    if (!bundle) {
      error = t('scripts.msg.dasSkriptKonnteNichtGeladen');
      busy = false;
      return;
    }

    const { script, sections, branches } = bundle;
    const name = exportFileName(script.title, script.current_version, kind === 'md' ? 'md' : kind.extension);

    if (kind !== 'md') {
      downloadBlob(await kind.write(script, sections, branches), name);
    } else {
      downloadBlob(
        new Blob([scriptToOutline(script, sections, branches)], {
          type: 'text/markdown;charset=utf-8'
        }),
        name
      );
    }

    busy = false;
  }
</script>

<!-- Nur mit dem Recht „Daten exportieren“ (`core.export`). Der Export läuft im Browser aus Daten,
     die das Konto ohnehin lesen darf - Ausblenden ist hier Ordnung, kein harter Schutz. -->
{#if $canExport}
  <div class="relative">
    <DropdownMenu.Root>
      <DropdownMenu.Trigger>
        {#snippet child({ props })}
          <!-- Nur das Symbol; die Beschriftung kommt beim Zeigen, wie bei den
               Knopfreihen in der Sprechübung. Bei offenem Menü schweigt der
               Tooltip: er käme sonst an derselben Stelle heraus wie das Menü,
               und der Zeiger steht nach dem Klick ja noch auf dem Knopf. -->
          <Hint text={props['aria-expanded'] ? '' : busy ? t('scripts.ui.exportiert') : t('scripts.ui.exportieren')}>
            <Button
              variant="ghost"
              size="sm"
              class="h-7 px-1.5 text-muted-foreground"
              aria-label={t('scripts.ui.exportieren')}
              disabled={busy}
              {...props}
            >
              <Download size={15} class={busy ? 'animate-pulse' : ''} />
            </Button>
          </Hint>
        {/snippet}
      </DropdownMenu.Trigger>
      <DropdownMenu.Content class="w-56">
        {#each activeExporters() as exporter (exporter.id + exporter.extension)}
          <DropdownMenu.Item onclick={() => run(exporter)}>
            <FileType2 size={14} class="mr-2 text-muted-foreground" />
            {t(exporter.label)}
          </DropdownMenu.Item>
        {/each}
        <DropdownMenu.Item onclick={() => run('md')}>
          <FileText size={14} class="mr-2 text-muted-foreground" />
          {t('scripts.ui.textMd')}
        </DropdownMenu.Item>
      </DropdownMenu.Content>
    </DropdownMenu.Root>

    {#if error}
      <p class="absolute right-0 top-full mt-1 whitespace-nowrap text-xs text-destructive">
        {error}
      </p>
    {/if}
  </div>
{/if}
