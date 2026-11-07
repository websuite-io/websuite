# Word-Import und Export

Skripte werden nicht in der App geschrieben, sondern in Word — und nach jeder Runde
Anrufe neu importiert. [`docxImport.ts`](../../../modules/scripts/frontend/lib/docxImport.ts) übersetzt die
Word-Struktur in Abschnitte, Verzweigungen und Regieanweisungen,
[`scriptVersions.ts`](../../../modules/scripts/frontend/lib/scriptVersions.ts) legt jede Runde als eigene
Fassung im selben Skript ab (samt Schnappschuss der Abschnitte und der Originaldatei),
[`scriptExport.ts`](../../../modules/scripts/frontend/lib/scriptExport.ts) schreibt zurück — Export und
Import ergeben denselben Baum. Die Spezifikation dazu, nach der es gebaut wurde:
[`word-import-export.md`](word-import-export.md).
