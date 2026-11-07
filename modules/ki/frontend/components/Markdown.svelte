<script lang="ts">
  import { Streamdown } from 'svelte-streamdown';
  import Code from 'svelte-streamdown/code';
  import { ExternalLink } from '@lucide/svelte';
  import { safeHref } from '#core/design/safeHref.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { THEME } from './streamdownTheme';
  import { linkTarget } from '../linkTarget';

  /**
   * Die Antwort der KI als Markdown - auch halb fertig, während sie kommt (`svelte-streamdown`).
   *
   * Sicher, weil die Antwort fremder Text ist: rohes HTML bleibt Text (`renderHtml` aus), Bilder
   * lädt die Seite nie - sonst verriete ein Bild, was im Chat steht. Keine erlaubte Quelle reicht
   * nicht, weil `svelte-streamdown` Adressen, die mit `/` beginnen, als „relativ“ immer lädt (auch
   * `//host/…`); deshalb zeichnet das Snippet `image` nie ein `<img>`, nur den Alt-Text. Und
   * jeder Link geht zusätzlich durch `safeHref`. Kein rohes HTML im Markup. Formeln und Diagramme sind aus.
   * Neben jedem Link steht sein Ziel (`linkTarget`, KI 1.0) - der Text eines Links kann täuschen,
   * der Host daneben nicht.
   */
  let {
    content,
    streaming = false,
    linkFilter
  }: {
    content: string;
    streaming?: boolean;
    /** Engt Links weiter ein (nach `safeHref`) - etwa im Kunden-Portal nur eigene Adressen; `undefined` heißt kein Link. */
    linkFilter?: (href: string) => string | undefined;
  } = $props();

  const translations = $derived({
    controls: {
      copyCode: t('ki.markdown.copy'),
      copiedCode: t('ki.markdown.copied'),
      downloadCode: t('ki.markdown.download'),
      copyTable: t('ki.markdown.copy'),
      copiedTable: t('ki.markdown.copied'),
      downloadTable: t('ki.markdown.download'),
      linkBlocked: t('ki.markdown.blocked'),
      imageBlocked: t('ki.markdown.imageBlocked'),
      blockedUrl: t('ki.markdown.blocked')
    }
  });
</script>

<Streamdown
  {content}
  static={!streaming}
  renderHtml={false}
  allowedLinkPrefixes={['https://', 'http://', 'mailto:']}
  allowedImagePrefixes={[]}
  baseTheme="shadcn"
  theme={THEME}
  components={{ code: Code }}
  controls={{ code: { copy: true, download: false }, table: { copy: true, download: false, fullscreen: false } }}
  codeBlockMaxHeight="24rem"
  {translations}
  class="text-sm leading-relaxed break-words"
>
  {#snippet link({ token, children })}
    {@const safe = safeHref(token.href)}
    {@const href = safe && linkFilter ? linkFilter(safe) : safe}
    {#if href}
      {@const target = linkTarget(href)}
      <a {href} title={href} target="_blank" rel="noopener noreferrer" class="inline-flex items-baseline gap-0.5 font-medium text-primary underline-offset-2 hover:underline">
        {@render children()}<ExternalLink class="size-3 self-center" />
      </a>{#if target}<span class="ml-1 text-xs break-all text-muted-foreground" data-link-target>({target})</span>{/if}
    {:else}
      <span class="text-muted-foreground">{@render children()}</span>
    {/if}
  {/snippet}
  {#snippet image({ token })}
    <span class="text-muted-foreground">[{t('ki.markdown.imageBlocked')}{token.text ? `: ${token.text}` : ''}]</span>
  {/snippet}
</Streamdown>
