import { restClient } from '#core/api/restClient.ts';

/**
 * Die Datenschicht. Eine, nicht zwei.
 *
 * Hier stand einmal eine Weiche: eine Umgebungsvariable liess die ganze App
 * gegen IndexedDB im Browser laufen, alles andere gegen Django. Der
 * Browser-Modus war der Stand vor dem Server und ist mit ihm erledigt - was
 * blieb, war eine Verzweigung, die niemand mehr nahm, und ein Modulname
 * (`supabaseClient`), der auf eine Datenbank zeigte, die es nicht mehr gibt.
 *
 * Der Abfrage-Dialekt bleibt, wie er war - `.from().select().eq()`, ein
 * Ausschnitt aus PostgREST. Nicht aus Anhänglichkeit, sondern weil die
 * siebenundzwanzig Dateien, die ihn sprechen, sonst alle hätten umgeschrieben
 * werden müssen. Was er bedient, melden die Module an - etwa in `modules/scripts/backend/tables.py`.
 *
 * Das Doppel für die Tests liegt in `test/fake-db/` und spricht denselben
 * Dialekt - siehe die Begründung dort.
 */
export const db = restClient;
