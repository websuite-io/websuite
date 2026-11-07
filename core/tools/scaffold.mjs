#!/usr/bin/env node
/**
 * `npm run neu` - das Gerüst für ein neues Modul oder eine neue Erweiterung.
 *
 *   npm run neu -- modul <name> [--label "…"] [--label-en "…"] [--produkt <produkt>] [--autor "…"]
 *   npm run neu -- erweiterung <modul>.<name> [--platz <platz>] [--label "…"] [--label-en "…"]
 *
 * Angelegt wird, was ein Modul nach den Regeln in `docs/konzept/erweiterungen.md` braucht: `module.json`, Django-App mit
 * Modell, Tabelle (Zusatzfelder an), Router, Sicherungsbeitrag, Texten und einem Test; im Browser
 * `register()`, Seiten mit `PageShell`/`AppSidebarLayout`, Plätze für Erweiterungen und die
 * Einstellungsseite mit dem Schalter der Erweiterungen. Eine Erweiterung bekommt `extension.json`,
 * Router und Signal unter ihrer Kennung (`connect_receiver`), einen Beitrag zu einem Platz ihres
 * Moduls und den Test „aus heißt aus“.
 *
 * Der Befehl fragt nichts und überschreibt nichts: ein vorhandener Ordner, ein vergebener Name oder
 * ein unbekannter Platz brechen ab, bevor eine Datei entsteht. Migrationen erzeugt Django
 * (`makemigrations`), nicht dieser Befehl - der Befehl nennt am Ende die Schritte.
 *
 * Getestet in `scaffold.test.ts`.
 */
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { CORE_ROUTES } from './sync-routes.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');

/** Wie `NAME_PATTERN` in `core/backend/registry/activation.py` - der Name ist Teil des Python-Pfads. */
const NAME = /^[a-z][a-z0-9_]{0,30}[a-z0-9]$/;

/** Django-Labels, die schon vergeben sind, ohne dass ein Ordner unter `modules/` so heisst. */
const RESERVED_LABELS = new Set([
  'core', 'platform', 'admin', 'auth', 'contenttypes', 'sessions', 'messages', 'staticfiles', 'ninja'
]);

/** Python-Schlüsselwörter - als Ordner im Importpfad nicht zu gebrauchen. */
const PYTHON_KEYWORDS = new Set([
  'false', 'none', 'true', 'and', 'as', 'assert', 'async', 'await', 'break', 'class', 'continue',
  'def', 'del', 'elif', 'else', 'except', 'finally', 'for', 'from', 'global', 'if', 'import', 'in',
  'is', 'lambda', 'nonlocal', 'not', 'or', 'pass', 'raise', 'return', 'try', 'while', 'with', 'yield'
]);

export class ScaffoldError extends Error {}

/** @param {string} root @param {string} dir */
function folders(root, dir) {
  const path = join(root, dir);
  if (!existsSync(path)) return [];
  return readdirSync(path).filter((name) => !name.startsWith('.') && statSync(join(path, name)).isDirectory());
}

/** Die Django-Labels der Erweiterungen (`crm_nocodb`, `core_mcp`) - ein Modul darf nicht so heissen. */
/** @param {string} root */
function extensionLabels(root) {
  const labels = new Set();
  for (const module of folders(root, 'modules')) {
    for (const ext of folders(root, join('modules', module, 'extensions'))) labels.add(`${module}_${ext}`);
  }
  for (const ext of folders(root, join('core', 'extensions'))) labels.add(`core_${ext}`);
  return labels;
}

/** @param {string} name @param {string} what */
function checkPattern(name, what) {
  if (typeof name !== 'string' || !NAME.test(name)) {
    throw new ScaffoldError(
      `${JSON.stringify(name)} ist kein gültiger Name für ${what}: Kleinbuchstaben, Ziffern und _, ` +
        'mit einem Buchstaben vorn, 2 bis 32 Zeichen - der Name ist zugleich Teil des Python-Pfads.'
    );
  }
  if (name.startsWith('t_')) {
    throw new ScaffoldError(`${name}: Namen mit t_ gehören den eigenen Tabellen (Einstellungen → Eigene Tabellen).`);
  }
  if (name.includes('__')) throw new ScaffoldError(`${name}: zwei _ hintereinander verwirren Django-Abfragen.`);
  if (PYTHON_KEYWORDS.has(name)) throw new ScaffoldError(`${name} ist ein Python-Schlüsselwort.`);
}

/** Prüft einen Modulnamen - wirft `ScaffoldError` mit dem Grund. */
/** @param {string} root @param {string} name */
export function checkModuleName(root, name) {
  checkPattern(name, 'ein Modul');
  if (existsSync(join(root, 'modules', name))) throw new ScaffoldError(`modules/${name}/ gibt es schon - nichts überschrieben.`);
  if (CORE_ROUTES.has(name)) throw new ScaffoldError(`/${name} bedient der Core selbst - ein Modul kann nicht so heissen.`);
  if (RESERVED_LABELS.has(name)) throw new ScaffoldError(`${name} ist als Django-App schon vergeben.`);
  if (extensionLabels(root).has(name)) {
    throw new ScaffoldError(`${name} ist das Django-Label einer Erweiterung (<modul>_<name>) - bitte anders nennen.`);
  }
  if (existsSync(join(root, 'products', name))) throw new ScaffoldError(`${name} heisst schon ein Produkt.`);
}

/** Prüft `<modul>.<name>` einer neuen Erweiterung und gibt `[modul, name]` zurück. */
/** @param {string} root @param {string} id */
export function checkExtensionId(root, id) {
  const parts = typeof id === 'string' ? id.split('.') : [];
  if (parts.length !== 2) throw new ScaffoldError(`${JSON.stringify(id)}: eine Erweiterung heisst <modul>.<name>, etwa crm.beispiel.`);
  const [module, name] = parts;
  if (!existsSync(join(root, 'modules', module, 'module.json'))) {
    throw new ScaffoldError(`Das Modul ${module} gibt es nicht (modules/${module}/module.json fehlt).`);
  }
  checkPattern(name, 'eine Erweiterung');
  if (existsSync(join(root, 'modules', module, 'extensions', name))) {
    throw new ScaffoldError(`modules/${module}/extensions/${name}/ gibt es schon - nichts überschrieben.`);
  }
  if (existsSync(join(root, 'modules', `${module}_${name}`))) {
    throw new ScaffoldError(`Das Django-Label ${module}_${name} hat schon das Modul modules/${module}_${name}/.`);
  }
  if (existsSync(join(root, 'modules', module, 'routes', name))) {
    throw new ScaffoldError(`/${module}/${name} ist schon eine Seite des Moduls - bitte anders nennen.`);
  }
  return [module, name];
}

/** Die Plätze, die ein Modul anbietet - jedes `<Contributions name="…">` in seinem Frontend. */
/** @param {string} root @param {string} module @returns {string[]} */
export function placesOf(root, module) {
  const places = new Set();
  /** @param {string} dir */
  const walk = (dir) => {
    if (!existsSync(dir)) return;
    for (const name of readdirSync(dir)) {
      const path = join(dir, name);
      if (statSync(path).isDirectory()) walk(path);
      else if (name.endsWith('.svelte')) {
        for (const match of readFileSync(path, 'utf8').matchAll(/<Contributions\b[^>]*?\bname="([a-z0-9_.]+)"/g)) places.add(match[1]);
      }
    }
  };
  walk(join(root, 'modules', module, 'frontend'));
  return [...places].sort();
}

// --- Hilfen ------------------------------------------------------------------

/** `beispiel_app` → `BeispielApp` */
/** @param {string} name */
export function pascal(name) {
  return name.split('_').filter(Boolean).map((part) => part[0].toUpperCase() + part.slice(1)).join('');
}

/** `beispiel_app` → `Beispiel App` */
/** @param {string} name */
function words(name) {
  return name.split('_').filter(Boolean).map((part) => part[0].toUpperCase() + part.slice(1)).join(' ');
}

/** `1.3.1` → `>=1.3,<2.0` - dieselbe Form wie in den vorhandenen Modulen. */
/** @param {string} version */
export function compatible(version) {
  const match = /^(\d+)\.(\d+)/.exec(version || '');
  if (!match) throw new ScaffoldError(`${JSON.stringify(version)} ist keine Version wie 1.3.1.`);
  return `>=${match[1]}.${match[2]},<${Number(match[1]) + 1}.0`;
}

/** @param {string} path */
function readJson(path) {
  return JSON.parse(readFileSync(path, 'utf8'));
}

/** Für Python-Zeichenketten in doppelten Anführungszeichen. */
/** @param {string} text */
function py(text) {
  return JSON.stringify(text);
}

/** Für TypeScript-Zeichenketten in einfachen Anführungszeichen. */
/** @param {string} text */
function ts(text) {
  return `'${text.replace(/\\/g, '\\\\').replace(/'/g, "\\'")}'`;
}

/** @param {string} root */
function author(root) {
  try {
    return execFileSync('git', ['config', 'user.name'], { cwd: root, encoding: 'utf8' }).trim() || 'Unbekannt';
  } catch {
    return 'Unbekannt';
  }
}

/** Schreibt die Dateien - erst wenn alle Prüfungen bestanden sind, und nie über eine vorhandene. */
/** @param {string} root @param {Record<string, string>} files */
function writeAll(root, files) {
  for (const path of Object.keys(files)) {
    if (existsSync(join(root, path))) throw new ScaffoldError(`${path} gibt es schon - nichts überschrieben.`);
  }
  for (const [path, text] of Object.entries(files)) {
    mkdirSync(dirname(join(root, path)), { recursive: true });
    writeFileSync(join(root, path), text);
  }
  return Object.keys(files).sort();
}

/**
 * Trägt ein Modul in `products/<produkt>/product.json` ein - als Text, damit die Datei ihre
 * Form behält (sie ist von Hand gesetzt), und geprüft, indem das Ergebnis wieder gelesen wird.
 */
/** @param {string} root @param {string} product @param {string} module */
export function addToProduct(root, product, module) {
  const path = join(root, 'products', product, 'product.json');
  if (!existsSync(path)) throw new ScaffoldError(`products/${product}/product.json gibt es nicht.`);
  const text = readFileSync(path, 'utf8');
  const data = JSON.parse(text);
  if (!Array.isArray(data.modules)) throw new ScaffoldError(`products/${product}/product.json hat keine Liste "modules".`);
  if (data.modules.includes(module)) return false;
  const match = /("modules"\s*:\s*\[)([\s\S]*?)(\s*\])/.exec(text);
  if (!match) throw new ScaffoldError(`products/${product}/product.json: "modules" nicht gefunden.`);
  const inner = match[2];
  const indent = /\n([ \t]+)"/.exec(inner)?.[1] ?? '    ';
  const added = inner.trim() ? `${inner},\n${indent}"${module}"` : `\n${indent}"${module}"`;
  const result = text.slice(0, match.index) + match[1] + added + match[3] + text.slice(match.index + match[0].length);
  const check = JSON.parse(result);
  if (!check.modules.includes(module) || check.modules.length !== data.modules.length + 1) {
    throw new ScaffoldError(`products/${product}/product.json ließ sich nicht sicher ändern - bitte von Hand eintragen.`);
  }
  writeFileSync(path, result);
  return true;
}

// --- Modul -------------------------------------------------------------------

/**
 * Legt `modules/<name>/` an. Gibt die angelegten Dateien (relativ zur Wurzel) und die nächsten
 * Schritte zurück.
 */
/**
 * @param {string} root @param {string} name
 * @param {{ label?: string, labelEn?: string, product?: string, author?: string, year?: number }} [options]
 */
export function scaffoldModule(root, name, options = {}) {
  checkModuleName(root, name);
  if (options.product && !existsSync(join(root, 'products', options.product, 'product.json'))) {
    throw new ScaffoldError(`products/${options.product}/product.json gibt es nicht.`);
  }
  const core = readJson(join(root, 'core', 'core.json'));
  const label = options.label || words(name);
  const labelEn = options.labelEn || label;
  const P = pascal(name);
  const by = options.author || author(root);
  const year = options.year || new Date().getFullYear();
  const base = `modules/${name}`;
  const table = `${name}_entries`;

  const files = {
    [`${base}/module.json`]: JSON.stringify({
      name,
      label,
      label_en: labelEn,
      version: '0.1.0',
      stage: 'beta',
      requires_core: compatible(core.version),
      kind: 'app',
      depends_on: [],
      permissions: ['db'],
      npm_dependencies: ['@lucide/svelte'],
      extension_points: [`${name}.actions`, `${name}.settings`],
      public_api: []
    }, null, 2) + '\n',
    [`${base}/__init__.py`]: '',
    [`${base}/COPYRIGHT.md`]: copyright(label, by, year),
    [`${base}/backend/__init__.py`]: '',
    [`${base}/backend/apps.py`]: apps(name, label, P),
    [`${base}/backend/models.py`]: models(name, label),
    [`${base}/backend/migrations/__init__.py`]: '',
    [`${base}/backend/tables.py`]: tables(name, table),
    [`${base}/backend/api.py`]: api(name),
    [`${base}/backend/backup.py`]: backup(name, label, P, table),
    [`${base}/backend/messages.py`]: backendMessages(label),
    [`${base}/backend/test_api.py`]: moduleTest(name, label, table),
    [`${base}/public/__init__.py`]: publicInit(name, label),
    [`${base}/extensions/__init__.py`]: '',
    [`${base}/frontend/module.ts`]: moduleTs(name, label),
    [`${base}/frontend/messages.ts`]: moduleMessages(name, label, labelEn),
    [`${base}/frontend/api.ts`]: frontendApi(name),
    [`${base}/frontend/components/${P}Layout.svelte`]: layout(name),
    [`${base}/frontend/pages/${P}Page.svelte`]: page(name, label),
    [`${base}/frontend/pages/SettingsPage.svelte`]: settingsPage(name),
    [`${base}/routes/+layout.svelte`]: route(label, 'Das Layout', `${name}/frontend/components/${P}Layout.svelte`, true),
    [`${base}/routes/+page.svelte`]: route(label, 'Die Seite', `${name}/frontend/pages/${P}Page.svelte`),
    [`${base}/routes/einstellungen/+page.svelte`]: route(label, 'Die Einstellungen', `${name}/frontend/pages/SettingsPage.svelte`)
  };
  // Der Text der AGPL wie bei den anderen Modulen - ohne ihn fehlt er im Paket.
  if (existsSync(join(root, 'LICENSE'))) files[`${base}/LICENSE`] = readFileSync(join(root, 'LICENSE'), 'utf8');

  const written = writeAll(root, files);
  const inProduct = options.product ? addToProduct(root, options.product, name) : false;
  if (inProduct) written.push(`products/${options.product}/product.json`);

  const hints = [
    inProduct
      ? `Im Produkt eingetragen: products/${options.product}/product.json`
      : `Ins Produkt eintragen: "${name}" unter "modules" in products/<produkt>/product.json (oder mit --produkt <produkt>)`,
    `Migration erzeugen: .venv/bin/python core/backend/manage.py makemigrations ${name}`,
    `Datenbank: .venv/bin/python core/backend/manage.py migrate ${name}`,
    'Routen synchronisieren: node core/tools/sync-routes.mjs (macht auch npm run check und der laufende Vite-Server)',
    `Prüfen: npm run check && npx vitest run && .venv/bin/pytest -q modules/${name}`,
    'Läuft schon ein Server: Django neu starten - ein neues Modul kommt erst beim Start in INSTALLED_APPS',
    `Doku (nur im WebSuite-Repository): docs/module/${name}/index.md mit **Aktuelle Version:** v0.1.0 (Beta) und Eintrag in products/websuite/mkdocs.yml`
  ];
  return { files: written, hints };
}

/** @param {string} label @param {string} by @param {number | string} year */
function copyright(label, by, year) {
  return `# Urheberrecht und Lizenz

**Modul ${label}** für modulstack.app — Copyright (C) ${year} ${by}

SPDX-License-Identifier: \`AGPL-3.0-or-later\`

Dieses Modul baut auf **modulstack.app** auf (Core: \`websuite-io/modulstack\`) und steht wie dieser
unter der GNU Affero General Public License, Version 3 oder (nach Ihrer Wahl) jeder späteren
Version. Der vollständige Text steht in [\`LICENSE\`](LICENSE).

\`\`\`
This program is free software: you can redistribute it and/or modify
it under the terms of the GNU Affero General Public License as published
by the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU Affero General Public License for more details.

You should have received a copy of the GNU Affero General Public License
along with this program.  If not, see <https://www.gnu.org/licenses/>.
\`\`\`
`;
}

/** @param {string} name @param {string} label @param {string} P */
function apps(name, label, P) {
  return `from django.apps import AppConfig


class ${P}Config(AppConfig):
    """
    ${label} - angelegt mit \`npm run neu -- modul ${name}\`.

    Was das Modul der Plattform sagt, meldet es hier an: Tabellen (\`tables.py\`, mit Zusatzfeldern),
    Router (\`api.py\`, unter \`/api/${name}\`) und Sicherungsbeitrag (\`backup.py\`). Der Core kennt
    das Modul nicht - er erfährt alles über diese Anmeldung.
    """

    name = "modules.${name}.backend"
    label = "${name}"
    verbose_name = ${py(label)}

    def ready(self):
        from core.backend.registry import register_backup, register_router, register_tables

        from .api import router
        from .backup import ${P}Backup
        from .tables import TABLES

        register_tables(TABLES, module="${name}")
        register_router("/${name}", router, module="${name}")
        register_backup(${P}Backup(), module="${name}")
        # Ein eigenes Recht (Einstellungen → Gruppen) - geprüft mit \`has_right(user, "${name}.export")\`
        # aus \`core.backend.registry.rights\` oder in \`tables.py\` als \`read_right\`/\`write_rights\`:
        # from core.backend.registry import register_right
        # register_right("${name}.export", module="${name}")
`;
}

/** @param {string} name @param {string} label */
function models(name, label) {
  return `"""
Die Daten von ${label}.

**Eintrag** - das Beispiel des Gerüsts: umbenennen, Felder ergänzen, dann
\`manage.py makemigrations ${name}\`. Gemeinsame Daten wie im CRM (\`scope="shared"\` in \`tables.py\`):
jedes Konto mit Zugang zum Modul sieht alles; \`user\` heisst „angelegt von" und wird beim Entfernen
eines Kontos nur geleert.

Ein neues Feld braucht drei Dinge: die Spalte in \`tables.py\`, die Migration und den
Sicherungsbeitrag (\`backup.py\`) - sonst fehlt es nach dem Wiederherstellen.
"""

from django.conf import settings
from django.db import models

from core.backend.database.errors import DataRuleError
from core.backend.database.models import Owned
from core.backend.i18n import tr


class Entry(Owned):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)
    title = models.CharField(max_length=200)
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ("-updated_at",)

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        # Regeln stehen am Modell - so gelten sie auf jedem Weg (API, Import, MCP, Sicherung).
        self.title = (self.title or "").strip()
        if not self.title:
            raise DataRuleError(tr("Ein Eintrag braucht einen Titel."))
        return super().save(*args, **kwargs)
`;
}

/** @param {string} name @param {string} table */
function tables(name, table) {
  return `"""
Die Tabellen von \`${name}\` - erreichbar unter \`/api/db/<name>\` (lesen, anlegen, ändern, löschen).

Wer das Modul sehen darf (Einstellungen → Gruppen), liest und schreibt alles darin. Feinere Rechte:
\`read_right\`, \`read_rights\`, \`write_rights\` (\`core/backend/database/tables.py\`).
"""

from core.backend.database.tables import Table

from .models import Entry

ENTRY_COLUMNS = ("id", "user_id", "created_at", "updated_at", "title", "notes")

TABLES = {
    "${table}": Table(
        Entry,
        ENTRY_COLUMNS,
        readonly=("id", "user_id", "created_at", "updated_at"),
        scope="shared",
        search=("title", "notes"),
        # Zusatzfelder des Core (Einstellungen → Zusatzfelder): eigene Felder ohne Migration.
        customizable=True,
        label="${name}.entries.title",
        label_columns=("title",),
        row_href="/${name}?eintrag={id}",
    ),
}
`;
}

/** @param {string} name */
function api(name) {
  return `"""
\`/api/${name}\` - eigene Endpunkte des Moduls.

Anlegen, Ändern und Löschen gehen über \`/api/db/${name}_entries\` (\`tables.py\`) - mit denselben
Prüfungen wie jeder andere Weg. Hier steht, was die Tabelle nicht kann: Auswertungen, Abläufe,
Antworten in eigener Form. Abgeschaltet antwortet die Tür des Core mit 404 (\`module_gate.py\`).
"""

import uuid

from ninja import Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.i18n import tr

from .models import Entry

router = Router(auth=django_auth)

#: Mehr zeigt die Liste nicht - wer mehr braucht, blättert über \`/api/db\`.
LIMIT = 500


def entry_info(entry: Entry) -> dict:
    return {"id": str(entry.id), "title": entry.title, "notes": entry.notes,
            "updated_at": entry.updated_at.isoformat()}


@router.get("/entries")
def list_entries(request):
    """Die Einträge, die neuesten zuerst."""
    return {"entries": [entry_info(entry) for entry in Entry.objects.all()[:LIMIT]]}


@router.get("/entries/{entry_id}")
def get_entry(request, entry_id: uuid.UUID):
    entry = Entry.objects.filter(pk=entry_id).first()
    if entry is None:
        raise HttpError(404, tr("Diesen Eintrag gibt es nicht."))
    return entry_info(entry)
`;
}

/** @param {string} name @param {string} label @param {string} P @param {string} table */
function backup(name, label, P, table) {
  return `"""
Was ${label} zur Sicherung beiträgt (Einstellungen → Sicherung).

Exportiert wird die ganze Tabelle (gemeinsame Daten). Eingelesen wird nur, was fehlt; „Alles
ersetzen" löscht nichts - die Daten gehören dem Team, nicht dem Konto, das einspielt.
"""

from django.contrib.auth import get_user_model

from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr
from core.backend.platform.backup import as_int, as_uuid

from .models import Entry


class ${P}Backup:
    module = "${name}"
    order = 100

    def tables(self):
        return ("${table}",)

    def files(self, user):
        return iter(())

    def clear(self, user) -> None:
        """Bewusst nichts - siehe oben."""

    def restore(self, user, data, open_file, written_paths) -> dict[str, int]:
        users = set(get_user_model().objects.values_list("pk", flat=True))
        known = set(Entry.objects.values_list("pk", flat=True))
        written = 0
        for row in data.get("${table}") or []:
            pk = as_uuid(row.get("id"))
            if pk is None or pk in known:
                continue
            author = as_int(row.get("user_id"), None)
            try:
                Entry(id=pk, user_id=author if author in users else user.pk,
                      title=str(row.get("title") or "")[:200], notes=str(row.get("notes") or "")).save()
            except DataRuleError:
                continue
            known.add(pk)
            written += 1
        return {tr("Einträge"): written} if written else {}
`;
}

/** @param {string} label */
function backendMessages(label) {
  return `"""Die Meldungen von ${label} auf Englisch - der deutsche Satz aus \`tr("…")\` ist der Schlüssel (\`core/backend/i18n/\`)."""

en = {
    "Ein Eintrag braucht einen Titel.": "An entry needs a title.",
    "Diesen Eintrag gibt es nicht.": "This entry does not exist.",
    "Einträge": "Entries",
}
`;
}

/** @param {string} name @param {string} label @param {string} table */
function moduleTest(name, label, table) {
  return `"""${label}: lesen, anlegen über die Tabelle, Sicherung - und abgeschaltet ist das Modul zu."""

import json

import pytest
from django.contrib.auth import get_user_model

from core.backend.registry.state import ModuleState, write_state

from .backup import ${pascal(name)}Backup
from .models import Entry


@pytest.fixture
def anna(client, db):
    user = get_user_model().objects.create_user("anna", password="geheim123")
    assert client.login(username="anna", password="geheim123")
    return user


def post(client, path, body):
    return client.post(path, data=json.dumps(body), content_type="application/json")


def test_liste_und_einzeln(client, anna):
    entry = Entry.objects.create(user=anna, title="Erster")
    assert [e["title"] for e in client.get("/api/${name}/entries").json()["entries"]] == ["Erster"]
    assert client.get(f"/api/${name}/entries/{entry.id}").json()["title"] == "Erster"
    assert client.get("/api/${name}/entries/00000000-0000-0000-0000-000000000000").status_code == 404


def test_anlegen_ueber_die_tabelle(client, anna):
    created = post(client, "/api/db/${table}", {"title": "  Zweiter  "})
    assert created.status_code in (200, 201), created.content
    assert Entry.objects.get().title == "Zweiter"
    assert post(client, "/api/db/${table}", {"title": " "}).status_code == 400


def test_ohne_anmeldung_nichts(client, db):
    assert client.get("/api/${name}/entries").status_code == 401


def test_abgeschaltet_antwortet_die_tuer(client, anna, settings):
    write_state(settings.DATA_DIR, ModuleState(("${name}",), frozenset({"${name}"})))
    assert client.get("/api/${name}/entries").status_code == 404


def test_sicherung_spielt_fehlendes_ein(anna):
    entry = Entry.objects.create(user=anna, title="Gesichert")
    row = {"id": str(entry.id), "user_id": anna.pk, "title": "Gesichert", "notes": ""}
    entry.delete()
    written = ${pascal(name)}Backup().restore(anna, {"${table}": [row, row]}, None, set())
    assert sum(written.values()) == 1 and Entry.objects.get().title == "Gesichert"
`;
}

/** @param {string} name @param {string} label */
function publicInit(name, label) {
  return `"""
Was ${label} anderen Modulen und Erweiterungen anbietet - und nur das.

Andere importieren aus \`modules.${name}.public\` (mit \`depends_on\` in ihrer \`module.json\`), nie aus
\`backend/\`. Was hier steht, ist eine Zusage: ein Update ändert es nicht still. Etwa ein Signal
(\`entry_saved = Signal()\`), an das sich Erweiterungen mit \`connect_receiver\` hängen.
"""
`;
}

/** @param {string} name @param {string} label */
function moduleTs(name, label) {
  return `import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * ${label} meldet sich an - das Gegenstück zu \`ready()\` in \`backend/apps.py\`.
 *
 * Erweiterungen tragen über die Plätze \`${name}.actions\` (über der Liste) und \`${name}.settings\`
 * (Einstellungen) bei; geschaltet werden sie auf der Einstellungsseite (\`settingsHref\`).
 */
export function register(): void {
  modules.register({
    id: ${ts(name)},
    label: ${ts(`${name}.title`)},
    description: ${ts(`${name}.description`)},
    icon: 'Box',
    href: ${ts(`/${name}`)},
    settingsHref: ${ts(`/${name}/einstellungen`)},
    order: 100,
    builtin: true,
    messages: { de, en }
  });
}
`;
}

/** @param {string} name @param {string} label @param {string} labelEn */
function moduleMessages(name, label, labelEn) {
  const de = {
    title: label,
    description: `${label} - ein eigenes Modul.`,
    'nav.entries': 'Einträge',
    'nav.settings': 'Einstellungen',
    'entries.title': 'Einträge',
    'entries.empty': 'Noch keine Einträge.',
    'entries.loadFailed': 'Die Einträge ließen sich nicht laden.',
    'settings.title': 'Einstellungen',
    'settings.adminOnly': 'Die Einstellungen ändern nur Administratoren.',
    'settings.empty': 'Keine Erweiterung bringt Einstellungen mit.'
  };
  const en = {
    title: labelEn,
    description: `${labelEn} - a custom module.`,
    'nav.entries': 'Entries',
    'nav.settings': 'Settings',
    'entries.title': 'Entries',
    'entries.empty': 'No entries yet.',
    'entries.loadFailed': 'The entries could not be loaded.',
    'settings.title': 'Settings',
    'settings.adminOnly': 'Only administrators change the settings.',
    'settings.empty': 'No extension brings settings.'
  };
  /** @param {Record<string, string>} texts */
  const lines = (texts) => Object.entries(texts).map(([key, text]) => `  ${ts(`${name}.${key}`)}: ${ts(text)}`).join(',\n');
  return `/** Die Texte von „${label}“ - jeder Schlüssel unter der Kennung des Moduls (\`${name}.…\`). */
export const de = {
${lines(de)}
};

export const en: Record<keyof typeof de, string> = {
${lines(en)}
};
`;
}

/** @param {string} name */
function frontendApi(name) {
  return `import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/** Das Modul im Browser - Gegenstück: \`modules/${name}/backend/api.py\`. */

export interface Entry {
  id: string;
  title: string;
  notes: string;
  updated_at: string;
}

export async function listEntries(): Promise<Entry[]> {
  const response = await apiFetch('/api/${name}/entries');
  const data = await readJson<{ entries: Entry[] }>(response);
  if (!response.ok) throw new Error(failureMessage(response, data));
  return data?.entries ?? [];
}
`;
}

/** @param {string} name */
function layout(name) {
  return `<script lang="ts">
  import type { Snippet } from 'svelte';
  import { page } from '$app/state';
  import { Box, Settings } from '@lucide/svelte';
  import AppSidebarLayout from '#core/shell/AppSidebarLayout.svelte';
  import type { SideGroup } from '#core/shell/sideList.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /** Die Seiten des Moduls in der Seitenleiste - Reiter in der Kopfzeile gibt es nicht. */
  let { children }: { children: Snippet } = $props();

  const groups: SideGroup[] = $derived([
    { items: [{ id: 'eintraege', label: t('${name}.nav.entries'), href: '/${name}', icon: Box }] },
    { items: [{ id: 'einstellungen', label: t('${name}.nav.settings'), href: '/${name}/einstellungen', icon: Settings }] }
  ]);
  const activeId = $derived(page.url.pathname.startsWith('/${name}/einstellungen') ? 'einstellungen' : 'eintraege');
</script>

<AppSidebarLayout title={t('${name}.title')} {groups} {activeId}>
  {@render children()}
</AppSidebarLayout>
`;
}

/** @param {string} name @param {string} label */
function page(name, label) {
  return `<script lang="ts">
  import { onMount } from 'svelte';
  import { Box } from '@lucide/svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import Contributions from '#core/shell/Contributions.svelte';
  import PageShell from '#core/shell/PageShell.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { listEntries, type Entry } from '../api';

  /**
   * Die Einträge von ${label}. Über der Liste der Platz \`${name}.actions\` - dort tragen
   * Erweiterungen Knöpfe bei, ohne dass diese Seite sie kennt.
   */
  let entries = $state<Entry[] | null>(null);
  let failed = $state(false);

  onMount(async () => {
    if (!(await requireUser())) return;
    try {
      entries = await listEntries();
    } catch {
      failed = true;
    }
  });
</script>

<svelte:head><title>{t('${name}.title')}</title></svelte:head>

<PageShell>
  <div class="space-y-8">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <h1 class="text-2xl font-bold tracking-tight">{t('${name}.entries.title')}</h1>
      <div class="flex flex-wrap gap-2"><Contributions name="${name}.actions" /></div>
    </div>
    {#if failed}
      <p class="text-sm text-destructive">{t('${name}.entries.loadFailed')}</p>
    {:else if entries === null}
      <Skeleton class="h-24 w-full" />
    {:else if !entries.length}
      <div class="flex items-center gap-3 rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">
        <Box class="size-5 shrink-0" />
        {t('${name}.entries.empty')}
      </div>
    {:else}
      <ul class="divide-y rounded-lg border bg-card">
        {#each entries as entry (entry.id)}
          <li class="space-y-1 p-4 sm:px-5">
            <p class="text-sm font-medium">{entry.title}</p>
            {#if entry.notes}<p class="text-sm text-muted-foreground">{entry.notes}</p>{/if}
          </li>
        {/each}
      </ul>
    {/if}
  </div>
</PageShell>
`;
}

/** @param {string} name */
function settingsPage(name) {
  return `<script lang="ts">
  import { onMount } from 'svelte';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import ModuleExtensions from '#core/platform/ModuleExtensions.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import PageShell from '#core/shell/PageShell.svelte';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /** Die Einstellungen des Moduls: Erweiterungen schalten, ihre Einstellungen (Platz \`${name}.settings\`). */
  onMount(() => void requireUser());

  let filled = $derived(modules.contributions('${name}.settings').length > 0);
</script>

<svelte:head><title>{t('${name}.settings.title')}</title></svelte:head>

<PageShell>
  <div class="space-y-8">
    <h1 class="text-2xl font-bold tracking-tight">{t('${name}.settings.title')}</h1>
    {#if !$currentUser?.is_staff}
      <p class="text-sm text-muted-foreground">{t('${name}.settings.adminOnly')}</p>
    {:else}
      <ModuleExtensions module="${name}" />
      {#if filled}
        <Contributions name="${name}.settings" />
      {:else}
        <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('${name}.settings.empty')}</div>
      {/if}
    {/if}
  </div>
</PageShell>
`;
}

/** @param {string} label @param {string} what @param {string} target @param {boolean} [withChildren] */
function route(label, what, target, withChildren = false) {
  const component = withChildren ? 'Layout' : 'Page';
  return `<script lang="ts">
  // ${what} gehört dem Modul „${label}“; hier steht nur, unter welcher Adresse es erscheint.
  import ${component} from '#modules/${target}';${withChildren ? '\n\n  let { children } = $props();' : ''}
</script>

<${component}${withChildren ? ' {children}' : ''} />
`;
}

// --- Erweiterung -------------------------------------------------------------

/**
 * Legt `modules/<modul>/extensions/<name>/` an. `place`: ein Platz des Moduls, zu dem sie einen
 * Knopf beiträgt (`crm.organization.actions`) - ohne Angabe steht der Beitrag auskommentiert da.
 */
/**
 * @param {string} root @param {string} id
 * @param {{ label?: string, labelEn?: string, place?: string }} [options]
 */
export function scaffoldExtension(root, id, options = {}) {
  const [module, name] = checkExtensionId(root, id);
  const places = placesOf(root, module);
  const place = options.place || '';
  if (place && !places.includes(place)) {
    throw new ScaffoldError(
      `Den Platz ${place} bietet ${module} nicht an. ` +
        (places.length ? `Vorhanden: ${places.join(', ')}` : `${module} bietet keine Plätze an (<Contributions name="…">).`)
    );
  }
  const core = readJson(join(root, 'core', 'core.json'));
  const spec = readJson(join(root, 'modules', module, 'module.json'));
  const label = options.label || words(name);
  const labelEn = options.labelEn || label;
  const P = pascal(name);
  const base = `modules/${module}/extensions/${name}`;
  const ext = `${module}.${name}`;

  const files = {
    [`${base}/extension.json`]: JSON.stringify({
      name,
      module,
      label,
      label_en: labelEn,
      version: '0.1.0',
      stage: 'beta',
      requires_core: compatible(core.version),
      requires_module: compatible(spec.version),
      summary: `${label} - eine Erweiterung von ${spec.label || module}.`,
      summary_en: `${labelEn} - an extension of ${spec.label_en || spec.label || module}.`,
      icon: 'Puzzle',
      depends_on: [],
      permissions: [],
      npm_dependencies: ['@lucide/svelte', 'svelte-sonner']
    }, null, 2) + '\n',
    [`${base}/__init__.py`]: '',
    [`${base}/backend/__init__.py`]: '',
    [`${base}/backend/apps.py`]: extensionApps(module, name, label, spec.label || module, P),
    [`${base}/backend/api.py`]: extensionApi(ext),
    [`${base}/backend/receivers.py`]: extensionReceivers(ext),
    [`${base}/backend/messages.py`]: extensionBackendMessages(label),
    [`${base}/backend/test_${name}.py`]: extensionTest(module, name),
    [`${base}/frontend/extension.ts`]: extensionTs(module, name, label, place, places),
    [`${base}/frontend/messages.ts`]: extensionMessages(ext, label, labelEn),
    [`${base}/frontend/${P}Button.svelte`]: extensionButton(module, name, label, place)
  };
  // Ohne `extensions/__init__.py` ist der Ordner kein Paket - bei Modulen ohne Erweiterung bisher.
  if (!existsSync(join(root, 'modules', module, 'extensions', '__init__.py'))) files[`modules/${module}/extensions/__init__.py`] = '';

  const written = writeAll(root, files);
  const hints = [
    `Kommt mit dem Modul ${module} - kein Eintrag im Produkt nötig; geschaltet wird in den Einstellungen von ${module}.`,
    place
      ? `Beitrag zum Platz ${place}: ${base}/frontend/${P}Button.svelte`
      : `Kein --platz: der Beitrag steht auskommentiert in extension.ts. Plätze von ${module}: ${places.join(', ') || '(keine)'}`,
    'Eigene Tabellen? models.py und dann: .venv/bin/python core/backend/manage.py makemigrations ' + `${module}_${name}`,
    `Prüfen: npm run check && npx vitest run && .venv/bin/pytest -q ${base}`,
    'Läuft schon ein Server: Django neu starten - eine neue Erweiterung kommt erst beim Start in INSTALLED_APPS'
  ];
  return { files: written, hints };
}

/** @param {string} module @param {string} name @param {string} label @param {string} moduleLabel @param {string} P */
function extensionApps(module, name, label, moduleLabel, P) {
  return `from django.apps import AppConfig


class ${pascal(module)}${P}Config(AppConfig):
    """
    ${label} - eine Erweiterung von ${moduleLabel}, angelegt mit \`npm run neu -- erweiterung ${module}.${name}\`.

    Alles der Erweiterung trägt ihre Kennung \`${module}.${name}\` - Router, Zeitpläne, Signale. Nur
    dann sperrt der Core es, wenn sie aus ist („aus heißt aus“, \`docs/konzept/erweiterungen.md\`).
    Sie importiert aus dem Core, aus sich selbst und aus \`modules.${module}.public\`.
    """

    name = "modules.${module}.extensions.${name}.backend"
    label = "${module}_${name}"
    verbose_name = ${py(`${moduleLabel}: ${label}`)}

    def ready(self):
        from django.contrib.auth.signals import user_logged_in

        from core.backend.registry import connect_receiver, register_router

        from .api import router
        from .receivers import on_login

        module = "${module}.${name}"
        register_router("/${module}/${name}", router, module=module)
        # Signale nur über \`connect_receiver\` - direkt am Signal verbunden liefe er auch, wenn sie aus ist.
        # Signale des Moduls kommen aus \`modules.${module}.public\`.
        connect_receiver(user_logged_in, on_login, module=module, dispatch_uid="${module}_${name}_on_login")
`;
}

/** @param {string} ext */
function extensionApi(ext) {
  return `"""\`/api/${ext.replace('.', '/')}\` - die Endpunkte der Erweiterung. Ist sie aus, antwortet die Tür des Core mit 404."""

from ninja import Router
from ninja.security import django_auth

from core.backend.i18n import tr

router = Router(auth=django_auth)


@router.get("/hello")
def hello(request):
    return {"text": tr("Die Erweiterung antwortet.")}
`;
}

/** @param {string} ext */
function extensionReceivers(ext) {
  return `"""Was die Erweiterung \`${ext}\` auf Signale tut - verbunden in \`apps.py\` über \`connect_receiver\`."""

import logging

logger = logging.getLogger(__name__)


def on_login(sender, request=None, user=None, **kwargs):
    """Beispiel: bei jeder Anmeldung etwas tun - hier nur ins Protokoll."""
    logger.info("Angemeldet: %s", getattr(user, "pk", None))
`;
}

/** @param {string} label */
function extensionBackendMessages(label) {
  return `"""Die Meldungen von ${label} auf Englisch - der deutsche Satz aus \`tr("…")\` ist der Schlüssel."""

en = {
    "Die Erweiterung antwortet.": "The extension answers.",
}
`;
}

/** @param {string} module @param {string} name */
function extensionTest(module, name) {
  const ext = `${module}.${name}`;
  return `"""Die Erweiterung \`${ext}\`: erreichbar, solange sie an ist - aus heißt aus (Router und Signal)."""

import logging

import pytest
from django.contrib.auth import get_user_model

from core.backend.registry.state import ModuleState, write_state

LOGGER = "modules.${module}.extensions.${name}.backend.receivers"


@pytest.fixture
def anna(db):
    return get_user_model().objects.create_user("anna", password="geheim123")


def anmelden(client):
    assert client.login(username="anna", password="geheim123")


def protokolliert(caplog) -> bool:
    return any(record.name == LOGGER for record in caplog.records)


def test_an(client, anna, caplog):
    with caplog.at_level(logging.INFO, logger=LOGGER):
        anmelden(client)
    assert protokolliert(caplog)
    assert client.get("/api/${module}/${name}/hello").json()["text"]


@pytest.mark.parametrize("aus", ["${ext}", "${module}"])
def test_aus_heisst_aus(client, anna, caplog, settings, aus):
    """Ist die Erweiterung oder ihr Modul aus, antwortet die Tür mit 404 und der Empfänger ruht."""
    write_state(settings.DATA_DIR, ModuleState(("${module}",), frozenset({aus})))
    with caplog.at_level(logging.INFO, logger=LOGGER):
        anmelden(client)
    assert not protokolliert(caplog)
    assert client.get("/api/${module}/${name}/hello").status_code == 404
`;
}

/** @param {string} module @param {string} name @param {string} label @param {string} place @param {string[]} places */
function extensionTs(module, name, label, place, places) {
  const ext = `${module}.${name}`;
  const P = pascal(name);
  const contribution = `${ts(place || places[0] || `${module}.actions`)}: () => import('./${P}Button.svelte')`;
  const body = place
    ? `    contributions: {\n      ${contribution}\n    },\n`
    : `    // Ein Platz des Moduls (\`npm run neu -- erweiterung … --platz <platz>\`). Angeboten: ${places.join(', ') || '(keine)'}\n` +
      `    contributions: {\n      // ${contribution}\n    },\n`;
  return `import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * ${label} - eine Erweiterung von \`${module}\`. Sie meldet sich mit \`extends\` an, erscheint nicht im
 * App-Menü und trägt über Plätze des Moduls bei; ist sie aus, zeigt die Registry nichts davon.
 * Eigene Seiten lägen in \`routes/\` und stünden hier unter \`pages\`.
 */
export function register(): void {
  modules.register({
    id: ${ts(ext)},
    label: ${ts(`${ext}.label`)},
    description: ${ts(`${ext}.description`)},
    icon: 'Puzzle',
    href: '',
    order: 100,
    kind: 'system',
    extends: ${ts(module)},
    builtin: true,
${body}    messages: { de, en }
  });
}
`;
}

/** @param {string} ext @param {string} label @param {string} labelEn */
function extensionMessages(ext, label, labelEn) {
  return `/** Die Texte der Erweiterung „${label}“ (\`${ext}\`). */
export const de = {
  ${ts(`${ext}.label`)}: ${ts(label)},
  ${ts(`${ext}.description`)}: ${ts(`${label} - eine eigene Erweiterung.`)},
  ${ts(`${ext}.button`)}: ${ts(label)}
};

export const en: Record<keyof typeof de, string> = {
  ${ts(`${ext}.label`)}: ${ts(labelEn)},
  ${ts(`${ext}.description`)}: ${ts(`${labelEn} - a custom extension.`)},
  ${ts(`${ext}.button`)}: ${ts(labelEn)}
};
`;
}

/** @param {string} module @param {string} name @param {string} label @param {string} place */
function extensionButton(module, name, label, place) {
  const ext = `${module}.${name}`;
  return `<script lang="ts">
  import { Puzzle } from '@lucide/svelte';
  import { toast } from 'svelte-sonner';
  import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * Der Beitrag von „${label}“ zum Platz ${place ? `\`${place}\`` : 'des Moduls'}: ein Knopf, der die
   * Erweiterung fragt und die Antwort als Toast zeigt. Was der Platz an Props hergibt (etwa
   * \`organizationId\`), kommt über \`$props()\` an.
   */
  let busy = $state(false);

  async function ask() {
    busy = true;
    try {
      const response = await apiFetch('/api/${module}/${name}/hello');
      const data = await readJson<{ text: string }>(response);
      if (!response.ok) throw new Error(failureMessage(response, data));
      toast.success(data?.text ?? '');
    } catch (error) {
      toast.error((error as Error).message);
    } finally {
      busy = false;
    }
  }
</script>

<Button variant="outline" disabled={busy} onclick={ask}><Puzzle size={16} class="mr-1" />{t('${ext}.button')}</Button>
`;
}

// --- Aufruf ------------------------------------------------------------------

const USAGE = `Aufruf:
  npm run neu -- modul <name> [--label "…"] [--label-en "…"] [--produkt <produkt>] [--autor "…"]
  npm run neu -- erweiterung <modul>.<name> [--platz <platz>] [--label "…"] [--label-en "…"]`;

/** @type {Record<string, string>} */
const OPTIONS = { '--label': 'label', '--label-en': 'labelEn', '--produkt': 'product', '--autor': 'author', '--platz': 'place' };

/** `['modul', 'x', '--label', 'X']` → `{ kind, name, options }` */
/** @param {string[]} argv */
export function parseArgs(argv) {
  const [kind, name, ...rest] = argv;
  /** @type {Record<string, string>} */
  const options = {};
  for (let i = 0; i < rest.length; i += 2) {
    const key = OPTIONS[rest[i]];
    if (!key || rest[i + 1] === undefined || rest[i + 1].startsWith('--')) {
      throw new ScaffoldError(`Unbekannte oder leere Option ${rest[i]}.\n${USAGE}`);
    }
    options[key] = rest[i + 1];
  }
  if (!['modul', 'erweiterung'].includes(kind) || !name) throw new ScaffoldError(USAGE);
  if (kind === 'modul' && options.place) throw new ScaffoldError('--platz gilt nur für eine Erweiterung.');
  if (kind === 'erweiterung' && (options.product || options.author)) {
    throw new ScaffoldError('Eine Erweiterung kommt mit ihrem Modul - --produkt und --autor gelten nur für ein Modul.');
  }
  return { kind, name, options };
}

/** @param {string[]} argv @param {string} [root] */
export function run(argv, root = ROOT) {
  const { kind, name, options } = parseArgs(argv);
  return kind === 'modul' ? scaffoldModule(root, name, options) : scaffoldExtension(root, name, options);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    const { files, hints } = run(process.argv.slice(2));
    console.log(`Angelegt (${files.length} Dateien):`);
    for (const file of files) console.log(`  ${relative(ROOT, join(ROOT, file)).split(sep).join('/')}`);
    console.log('\nWeiter:');
    for (const hint of hints) console.log(`  - ${hint}`);
  } catch (error) {
    console.error(error instanceof Error ? error.message : error);
    process.exit(1);
  }
}
