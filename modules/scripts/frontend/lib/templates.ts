import type { Locale } from '#core/i18n/translate.ts';
import type { ImportedScript } from './scriptImport';

/**
 * Die mitgelieferten Vorlagen (1.0): Kaltakquise, Rückruf, Einwände - je Sprache der Oberfläche.
 *
 * Ein Gerüst, kein fertiges Skript: Abschnitte mit Ziel, Platzhalter in geschweiften Klammern
 * (`{Name}`, wie der Editor sie kennt) und die häufigen Antworten als Zweige. Wer es anlegt, hat
 * ein eigenes Skript und ändert es wie jedes andere. Eigene Vorlagen sind Skripte mit
 * `is_template` - sie stehen neben diesen.
 */
export interface BuiltinTemplate {
  id: 'cold-call' | 'callback' | 'objections';
  /** Schlüssel für `t()`. */
  label: string;
  hint: string;
  build: (locale: Locale) => ImportedScript;
}

type Texts = Record<Locale, Record<string, string>>;

function pick(texts: Texts, locale: Locale) {
  const chosen = texts[locale] ?? texts.de;
  return (key: string) => chosen[key] ?? texts.de[key];
}

const COLD_CALL: Texts = {
  de: {
    title: 'Kaltakquise',
    gatekeeper: 'Empfang',
    gatekeeperGoal: 'Zum Entscheider durchgestellt werden',
    gatekeeperText: 'Guten Tag, {Ihr Name} von {Firma}. Ich möchte kurz mit {Ansprechpartner} sprechen – es geht um {Thema}.',
    opening: 'Einstieg',
    openingGoal: 'Aufmerksamkeit gewinnen und den Grund nennen',
    openingText: 'Guten Tag {Name}, {Ihr Name} von {Firma}. Ich rufe an, weil wir {Nutzen in einem Satz}. Haben Sie zwei Minuten?',
    needs: 'Bedarf',
    needsGoal: 'Herausfinden, ob es passt',
    needsText: 'Wie lösen Sie {Aufgabe} heute? Was stört Sie daran am meisten?',
    close: 'Termin',
    closeGoal: 'Einen festen Termin vereinbaren',
    closeText: 'Dann zeige ich Ihnen das gern in zwanzig Minuten. Passt Ihnen {Tag} um {Uhrzeit}?',
    later: 'Später anrufen',
    laterGoal: 'Einen Rückruf mit Zeitpunkt festhalten',
    laterText: 'Verstehe. Wann erreiche ich Sie am besten – eher vormittags oder nachmittags?',
    bye: 'Verabschiedung',
    byeGoal: 'Freundlich und klar beenden',
    byeText: 'Danke für Ihre Zeit, {Name}. Ich schicke Ihnen die Einladung gleich zu. Einen schönen Tag noch!',
    through: 'Stellt durch',
    noTime: 'Keine Zeit',
    yes: 'Ja, kurz',
    fits: 'Passt',
    agreed: 'Termin steht'
  },
  en: {
    title: 'Cold call',
    gatekeeper: 'Reception',
    gatekeeperGoal: 'Get put through to the decision maker',
    gatekeeperText: 'Good morning, {your name} from {company}. I would like a quick word with {contact} – it is about {topic}.',
    opening: 'Opening',
    openingGoal: 'Win attention and give the reason',
    openingText: 'Good morning {name}, {your name} from {company}. I am calling because we {benefit in one sentence}. Do you have two minutes?',
    needs: 'Needs',
    needsGoal: 'Find out whether it fits',
    needsText: 'How do you handle {task} today? What bothers you most about it?',
    close: 'Appointment',
    closeGoal: 'Agree on a fixed appointment',
    closeText: 'Then I would be glad to show you in twenty minutes. Does {day} at {time} suit you?',
    later: 'Call later',
    laterGoal: 'Note a callback with a time',
    laterText: 'I see. When is the best time to reach you – morning or afternoon?',
    bye: 'Goodbye',
    byeGoal: 'End friendly and clearly',
    byeText: 'Thank you for your time, {name}. I will send you the invitation right away. Have a good day!',
    through: 'Puts you through',
    noTime: 'No time',
    yes: 'Yes, briefly',
    fits: 'It fits',
    agreed: 'Appointment set'
  }
};

const CALLBACK: Texts = {
  de: {
    title: 'Rückruf',
    opening: 'Bezug herstellen',
    openingGoal: 'An das letzte Gespräch anknüpfen',
    openingText: 'Guten Tag {Name}, {Ihr Name} von {Firma}. Wir hatten am {Datum} gesprochen, und Sie baten mich, heute noch einmal anzurufen.',
    update: 'Stand erfragen',
    updateGoal: 'Wissen, was sich seitdem getan hat',
    updateText: 'Konnten Sie sich {Angebot/Unterlagen} schon ansehen? Was ist Ihr Eindruck?',
    next: 'Nächster Schritt',
    nextGoal: 'Eine Entscheidung oder einen Termin festmachen',
    nextText: 'Was brauchen Sie noch, um zu entscheiden? Sollen wir das am {Tag} gemeinsam durchgehen?',
    again: 'Neuer Rückruf',
    againGoal: 'Den nächsten Anruf mit Zeitpunkt festhalten',
    againText: 'Kein Problem. Ich melde mich am {Tag} wieder – passt Ihnen {Uhrzeit}?',
    looked: 'Hat es angesehen',
    notYet: 'Noch nicht',
    yes: 'Ja'
  },
  en: {
    title: 'Callback',
    opening: 'Make the connection',
    openingGoal: 'Pick up from the last conversation',
    openingText: 'Good morning {name}, {your name} from {company}. We spoke on {date}, and you asked me to call again today.',
    update: 'Ask for news',
    updateGoal: 'Know what has happened since',
    updateText: 'Have you had a chance to look at {offer/documents}? What is your impression?',
    next: 'Next step',
    nextGoal: 'Settle a decision or an appointment',
    nextText: 'What else do you need to decide? Shall we go through it together on {day}?',
    again: 'New callback',
    againGoal: 'Note the next call with a time',
    againText: 'No problem. I will call again on {day} – does {time} suit you?',
    looked: 'Has looked at it',
    notYet: 'Not yet',
    yes: 'Yes'
  }
};

const OBJECTIONS: Texts = {
  de: {
    title: 'Einwände',
    objection: 'Einwand hören',
    objectionGoal: 'Den Einwand ernst nehmen und nachfragen',
    objectionText: 'Verstehe ich Sie richtig, dass {Einwand}? Was genau meinen Sie damit?',
    noTime: 'Keine Zeit',
    noTimeGoal: 'Einen besseren Zeitpunkt finden',
    noTimeText: 'Dann halte ich es kurz: Wann passt es Ihnen besser für fünf Minuten?',
    noNeed: 'Kein Bedarf',
    noNeedGoal: 'Herausfinden, ob wirklich kein Bedarf besteht',
    noNeedText: 'Das hören wir oft, bevor Kunden sehen, dass {Nutzen}. Wie machen Sie {Aufgabe} heute?',
    price: 'Zu teuer',
    priceGoal: 'Vom Preis auf den Wert lenken',
    priceText: 'Im Vergleich wozu? Wenn {Nutzen} Ihnen {Ersparnis} bringt, rechnet es sich nach {Zeitraum}.',
    mail: 'Schicken Sie mir was',
    mailGoal: 'Aus der Unterlage einen Termin machen',
    mailText: 'Mache ich gern. Damit es passt: Was ist für Sie am wichtigsten? Und wann sprechen wir darüber?',
    back: 'Zurück zum Gespräch',
    backGoal: 'Nach dem Einwand weitermachen',
    backText: 'Gut, dass wir darüber gesprochen haben. Dann schlage ich vor: {nächster Schritt}.'
  },
  en: {
    title: 'Objections',
    objection: 'Hear the objection',
    objectionGoal: 'Take the objection seriously and ask',
    objectionText: 'Do I understand you correctly that {objection}? What exactly do you mean?',
    noTime: 'No time',
    noTimeGoal: 'Find a better time',
    noTimeText: 'Then I will keep it short: when would five minutes suit you better?',
    noNeed: 'No need',
    noNeedGoal: 'Find out whether there really is no need',
    noNeedText: 'We often hear that before customers see that {benefit}. How do you do {task} today?',
    price: 'Too expensive',
    priceGoal: 'Turn from price to value',
    priceText: 'Compared to what? If {benefit} saves you {saving}, it pays off after {period}.',
    mail: 'Send me something',
    mailGoal: 'Turn the documents into an appointment',
    mailText: 'Gladly. So that it fits: what matters most to you? And when do we talk about it?',
    back: 'Back to the conversation',
    backGoal: 'Carry on after the objection',
    backText: 'Good that we talked about it. Then I suggest: {next step}.'
  }
};

export const BUILTIN_TEMPLATES: BuiltinTemplate[] = [
  {
    id: 'cold-call',
    label: 'scripts.templates.coldCall',
    hint: 'scripts.templates.coldCallHint',
    build(locale) {
      const w = pick(COLD_CALL, locale);
      const s = (key: string, name: string, outcome?: string) => ({
        key, title: w(name), goal: w(`${name}Goal`), text: w(`${name}Text`), outcome
      });
      return {
        title: w('title'),
        sections: [
          s('gatekeeper', 'gatekeeper'),
          s('opening', 'opening'),
          s('needs', 'needs', 'interested'),
          s('close', 'close', 'appointment'),
          s('later', 'later', 'callback'),
          s('bye', 'bye')
        ],
        branches: [
          { from: 'gatekeeper', to: 'opening', label: w('through') },
          { from: 'gatekeeper', to: 'later', label: w('noTime') },
          { from: 'opening', to: 'needs', label: w('yes') },
          { from: 'opening', to: 'later', label: w('noTime') },
          { from: 'needs', to: 'close', label: w('fits') },
          { from: 'close', to: 'bye', label: w('agreed'), outcome: 'appointment' }
        ]
      };
    }
  },
  {
    id: 'callback',
    label: 'scripts.templates.callback',
    hint: 'scripts.templates.callbackHint',
    build(locale) {
      const w = pick(CALLBACK, locale);
      const s = (key: string, outcome?: string) => ({
        key, title: w(key), goal: w(`${key}Goal`), text: w(`${key}Text`), outcome
      });
      return {
        title: w('title'),
        sections: [s('opening'), s('update'), s('next', 'appointment'), s('again', 'callback')],
        branches: [
          { from: 'opening', to: 'update', label: w('yes') },
          { from: 'update', to: 'next', label: w('looked') },
          { from: 'update', to: 'again', label: w('notYet') }
        ]
      };
    }
  },
  {
    id: 'objections',
    label: 'scripts.templates.objections',
    hint: 'scripts.templates.objectionsHint',
    build(locale) {
      const w = pick(OBJECTIONS, locale);
      const s = (key: string, outcome?: string) => ({
        key, title: w(key), goal: w(`${key}Goal`), text: w(`${key}Text`), outcome
      });
      return {
        title: w('title'),
        sections: [s('objection'), s('noTime', 'callback'), s('noNeed'), s('price'), s('mail'), s('back')],
        branches: [
          { from: 'objection', to: 'noTime', label: w('noTime') },
          { from: 'objection', to: 'noNeed', label: w('noNeed') },
          { from: 'objection', to: 'price', label: w('price') },
          { from: 'objection', to: 'mail', label: w('mail') },
          { from: 'noNeed', to: 'back', label: w('back') },
          { from: 'price', to: 'back', label: w('back') },
          { from: 'mail', to: 'back', label: w('back') }
        ]
      };
    }
  }
];
