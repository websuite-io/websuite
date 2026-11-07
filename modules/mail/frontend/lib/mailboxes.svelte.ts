import { loadMailboxes, type Mailbox } from '../api';

/** Die Postfächer, die das Konto liest - einmal geladen, für Seitenleiste und Seiten. */
class Mailboxes {
  list = $state<Mailbox[]>([]);
  admin = $state(false);
  canSend = $state(false);
  loaded = $state(false);
  failed = $state(false);
  #pending: Promise<void> | null = null;

  ensure(): Promise<void> {
    if (this.loaded) return Promise.resolve();
    return (this.#pending ??= this.reload());
  }

  async reload(): Promise<void> {
    try {
      const data = await loadMailboxes();
      this.list = data.mailboxes;
      this.admin = data.admin;
      this.canSend = data.can_send;
      this.failed = false;
    } catch {
      this.list = [];
      this.failed = true;
    } finally {
      this.loaded = true;
      this.#pending = null;
    }
  }
}

export const mailboxes = new Mailboxes();
