<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { onMount } from 'svelte';
  import { db } from '#core/api/db.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { Card, CardContent } from '#core/design/ui/card/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Mic, Video, Trash2 } from '@lucide/svelte';
  import type { RecordingKind } from '#modules/scripts/frontend/types.ts';

  let {
    scriptId,
    sections = []
  }: {
    scriptId?: string;
    sections?: { id: string; section_order: number }[];
  } = $props();

  interface Entry {
    id: string;
    kind: RecordingKind;
    sectionOrder: number;
    storagePath: string;
    duration: number;
    fileSize: number;
    createdAt: string;
    url: string | null;
  }

  const TARGETS: Record<RecordingKind, { table: string; bucket: string }> = {
    audio: { table: 'audio_recordings', bucket: 'audio-recordings' },
    video: { table: 'video_recordings', bucket: 'video-recordings' }
  };

  const SIGNED_URL_TTL_SECONDS = 3600;

  let entries = $state<Entry[]>([]);
  let loading = $state(true);
  let loadError = $state('');
  let deletingId = $state<string | null>(null);

  const dateFormat = new Intl.DateTimeFormat('de-DE', {
    dateStyle: 'medium',
    timeStyle: 'short'
  });

  function formatDuration(seconds: number): string {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  }

  function formatSize(bytes: number): string {
    if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
    return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  }

  async function loadKind(kind: RecordingKind, sectionIds: string[]): Promise<Entry[]> {
    const { table, bucket } = TARGETS[kind];
    // Die Nummer, wie sie der Abschnitt in der Liste trägt (1, 2, 3 …) - nicht das rohe `section_order`,
    // das bei manchen Skripten mit 0 beginnt.
    const orderBySection = new Map(
      [...sections].sort((a, b) => a.section_order - b.section_order).map((s, index) => [s.id, index + 1])
    );

    const { data, error } = await db
      .from(table)
      .select('id, section_id, storage_path, duration, file_size, created_at')
      .eq('user_id', $currentUser!.id)
      .in('section_id', sectionIds)
      .order('created_at', { ascending: false })
      .limit(20);

    if (error) {
      // A missing table means the migration has not been applied yet; the other
      // kind can still render, so this is reported rather than thrown.
      console.error(`Error loading ${table}:`, error);
      loadError = t('scripts.msg.aufnahmenKonntenNichtVollstaendigGeladen');
      return [];
    }
    if (!data || data.length === 0) return [];

    // The buckets are private, so playback needs short-lived signed URLs.
    const { data: signed } = await db.storage
      .from(bucket)
      .createSignedUrls(data.map((r) => r.storage_path), SIGNED_URL_TTL_SECONDS);

    const urls = new Map(
      (signed ?? []).map((s) => [s.path, s.error ? null : s.signedUrl])
    );

    return data.map((r) => ({
      id: r.id,
      kind,
      sectionOrder: orderBySection.get(r.section_id) ?? 0,
      storagePath: r.storage_path,
      duration: r.duration ?? 0,
      fileSize: r.file_size ?? 0,
      createdAt: r.created_at,
      url: urls.get(r.storage_path) ?? null
    }));
  }

  async function load() {
    const sectionIds = sections.map((s) => s.id);
    if (!$currentUser || sectionIds.length === 0) {
      loading = false;
      return;
    }

    loading = true;
    loadError = '';

    const [audio, video] = await Promise.all([
      loadKind('audio', sectionIds),
      loadKind('video', sectionIds)
    ]);

    entries = [...audio, ...video].sort((a, b) => b.createdAt.localeCompare(a.createdAt));
    loading = false;
  }

  async function remove(entry: Entry) {
    const confirmed = await confirmAction({
      title: t('scripts.msg.aufnahmeLoeschen'),
      description: t('scripts.msg.dieAufnahmeWirdDauerhaftEntfernt'),
      confirmLabel: t('scripts.ui.loeschen'),
      destructive: true
    });
    if (!confirmed) return;

    const { table, bucket } = TARGETS[entry.kind];
    deletingId = entry.id;

    try {
      // Storage first: if that fails we abort and keep the row, rather than
      // orphaning the file with no record of where it is.
      const { error: storageError } = await db.storage.from(bucket).remove([entry.storagePath]);
      if (storageError) {
        console.error('Error deleting recording file:', storageError);
        loadError = t('scripts.msg.dieAufnahmedateiKonnteNichtGeloescht');
        return;
      }

      const { error: dbError } = await db.from(table).delete().eq('id', entry.id);
      if (dbError) {
        console.error('Error deleting recording row:', dbError);
        loadError = t('scripts.msg.derEintragKonnteNichtGeloescht');
        return;
      }

      entries = entries.filter((e) => e.id !== entry.id);
    } finally {
      deletingId = null;
    }
  }

  onMount(load);
</script>

<div class="space-y-3">
  <h2 class="text-lg font-semibold tracking-tight">{t('scripts.c.recordings.title')}</h2>

  {#if loading}
    <p class="text-sm text-muted-foreground">{t('scripts.ui.laedtAufnahmen')}</p>
  {:else}
    {#if loadError}
      <p class="text-sm text-destructive-subtle-foreground">{loadError}</p>
    {/if}

    {#if entries.length === 0}
      <Card>
        <CardContent class="pt-6">
          <p class="text-sm text-muted-foreground">
            {t('scripts.c.recordings.empty')}
            {#if scriptId}
              {t('scripts.c.recordings.recordIn')}
              <a class="underline" href={`/scripts/${scriptId}/audio-practice`}>{t('scripts.c.audioPractice')}</a>{t('scripts.c.recordings.recordInEnd')}
            {/if}
          </p>
        </CardContent>
      </Card>
    {:else}
      {#each entries as entry (entry.kind + entry.id)}
        <Card>
          <CardContent class="pt-6 space-y-3">
            <div class="flex items-center gap-2 flex-wrap">
              {#if entry.kind === 'audio'}
                <Mic size={16} class="text-muted-foreground" />
              {:else}
                <Video size={16} class="text-muted-foreground" />
              {/if}
              <Badge variant="outline" class="text-xs">{t('scripts.c.section', { n: entry.sectionOrder })}</Badge>
              <span class="text-sm text-muted-foreground">
                {dateFormat.format(new Date(entry.createdAt))}
              </span>
              <!-- Duration comes from the database: WebM recordings carry no
                   duration in their header, so the media element reports
                   Infinity until the whole file has been buffered. -->
              <span class="text-sm text-muted-foreground">· {formatDuration(entry.duration)}</span>
              <span class="text-sm text-muted-foreground">· {formatSize(entry.fileSize)}</span>
              <Button
                variant="ghost"
                size="sm"
                class="ml-auto text-destructive-subtle-foreground hover:bg-destructive-subtle"
                onclick={() => remove(entry)}
                disabled={deletingId === entry.id}
              >
                <Trash2 size={16} />
                {deletingId === entry.id ? t('scripts.ui.loescht') : t('scripts.ui.loeschen')}
              </Button>
            </div>

            {#if entry.url}
              {#if entry.kind === 'audio'}
                <audio controls preload="none" src={entry.url} class="w-full"></audio>
              {:else}
                <!-- svelte-ignore a11y_media_has_caption -->
                <video controls preload="metadata" src={entry.url} class="w-full rounded"></video>
              {/if}
            {:else}
              <p class="text-sm text-muted-foreground">{t('scripts.ui.aufnahmeNichtVerfuegbar')}</p>
            {/if}
          </CardContent>
        </Card>
      {/each}
    {/if}
  {/if}
</div>
