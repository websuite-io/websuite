/** Status eines Tickets, wie ein Kunde ihn liest - die Werte aus `modules/tickets` (`Ticket.STATUSES`). */

import type { BadgeVariant } from '#core/design/ui/badge/index.ts';

const STATUS: Record<string, { key: string; variant: BadgeVariant }> = {
  open: { key: 'kundenportal.status.open', variant: 'info' },
  in_progress: { key: 'kundenportal.status.inProgress', variant: 'warning' },
  waiting: { key: 'kundenportal.status.waiting', variant: 'secondary' },
  done: { key: 'kundenportal.status.done', variant: 'success' }
};

export const statusKey = (value: string) => STATUS[value]?.key ?? value;
export const statusVariant = (value: string): BadgeVariant => STATUS[value]?.variant ?? 'outline';
