import type { Component } from 'svelte';
import type { ModuleSettingsSpec, ModuleValues } from './settingsDraft';

/**
 * Wie ein Modul seine Einstellungen beschreibt.
 *
 * Das Modul liefert die Beschreibung seiner Felder ({@link ModuleSettingsSpec})
 * und eine Komponente. Die Seite (`ModuleSettingsPage`) hält den Entwurf, zählt die offenen Abschnitte,
 * speichert alles in einem Aufruf - und reicht der Komponente nur, was sie zum
 * Zeichnen braucht. Die Komponente kennt den Store nicht; sie bekommt ihre Werte
 * und vier Rückrufe.
 */

/** Was die Reiter-Komponente eines Moduls bekommt. */
export interface ModuleSettingsTabProps {
  /** Die Werte des Entwurfs - nur die dieses Moduls. */
  values: ModuleValues;
  /** Einen Wert in den Entwurf schreiben. Gespeichert wird mit dem Knopf oben. */
  set: (key: string, value: unknown) => void;
  /** Ob in diesem Abschnitt etwas offen ist - der Name ohne Modulkennung (`grading`). */
  isDirty: (section: string) => boolean;
  /** Den Abschnitt auf den gesicherten Stand zurücknehmen. */
  discard: (section: string) => void;
}

/**
 * Die Einstellungen eines Moduls - gezeichnet **im Modul**, nicht in den
 * Einstellungen der Plattform. Das Modul legt dafür eine eigene Route an und
 * stellt `ModuleSettingsPage` hinein (`core/frontend/platform/`); die lädt,
 * hält den Entwurf und speichert nur die Werte dieses Moduls.
 */
export interface ModuleSettingsContribution {
  spec: ModuleSettingsSpec;
  component: Component<ModuleSettingsTabProps>;
}
