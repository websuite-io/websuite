import {
  Banknote,
  BookOpen,
  Box,
  Briefcase,
  Building2,
  Calendar,
  ChartColumn,
  Clock,
  Cloud,
  Database,
  FileText,
  Folder,
  Globe,
  Headphones,
  Image,
  Inbox,
  Kanban,
  KeyRound,
  Link,
  ListChecks,
  Mail,
  MessageSquare,
  Mic,
  Package,
  Palette,
  Phone,
  Puzzle,
  Receipt,
  Server,
  Settings,
  Sparkles,
  Star,
  Tag,
  Ticket,
  Timer,
  Users,
  Workflow,
  Wrench
} from '@lucide/svelte';
import { iconName, type IconName } from './registry';

/**
 * Von einem Namen zu einem Symbol.
 *
 * Getrennt von `registry.ts`, damit die Registry prüfbar bleibt: hier stehen
 * Svelte-Komponenten, und ein Test unter `environment: 'node'` könnte diese
 * Datei nicht einmal laden.
 *
 * `Record<IconName, …>` ist hier die eigentliche Absicherung. Wer `ICON_NAMES`
 * erweitert und die Zeile hier vergisst, bekommt es von `npm run check` gesagt -
 * das ist billiger und genauer als ein Test, der zwei Listen vergleicht.
 */
const ICONS: Record<IconName, typeof Box> = {
  Banknote,
  BookOpen,
  Box,
  Briefcase,
  Building2,
  Calendar,
  ChartColumn,
  Clock,
  Cloud,
  Database,
  FileText,
  Folder,
  Globe,
  Headphones,
  Image,
  Inbox,
  Kanban,
  KeyRound,
  Link,
  ListChecks,
  Mail,
  MessageSquare,
  Mic,
  Package,
  Palette,
  Phone,
  Puzzle,
  Receipt,
  Server,
  Settings,
  Sparkles,
  Star,
  Tag,
  Ticket,
  Timer,
  Users,
  Workflow,
  Wrench
};

/** Das Symbol zu einem Namen - und für einen unbekannten das neutrale Kästchen. */
export function icon(name: unknown): typeof Box {
  return ICONS[iconName(name)];
}
