// @ts-nocheck - läuft im Browser der WordPress-Seite, nicht in der App; ohne Bau, ES5.
/*
 * WebSuite für WordPress - Teil „Kampagnen“.
 *
 * Kommt ein Besucher über eine Anzeige (utm_*, gclid, fbclid, li_fat_id in der Adresse),
 * merkt sich die Seite die Werte für die Sitzung des Browsers und hängt sie an jedes
 * eingebettete OpnForm-Formular. So kennt der Lead im CRM seine Kampagne, auch wenn das
 * Formular erst auf einer anderen Unterseite ausgefüllt wird.
 *
 * Dazu eine zufällige Besucher-Kennung (`besucher`): an Umami gemeldet (`umami.identify`, dort
 * „distinct ID“) und ebenfalls ans Formular gehängt - so findet die WebSuite später den Weg des
 * Besuchers vor der Anfrage.
 */
(function () {
  'use strict';

  var KEYS = ['utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content', 'gclid', 'fbclid', 'li_fat_id'];
  var STORE = 'websuite_campaign';
  var VISITOR = 'websuite_visitor';

  function visitorId() {
    try {
      var id = window.localStorage.getItem(VISITOR);
      if (!id) {
        id = (window.crypto && window.crypto.randomUUID ? window.crypto.randomUUID() : String(Math.random()).slice(2) + Date.now());
        window.localStorage.setItem(VISITOR, id);
      }
      return id;
    } catch (e) {
      return '';
    }
  }

  /** Umami lädt oft nach diesem Skript - zehn Sekunden lang nachsehen. */
  function identify(id, tries) {
    if (!id) return;
    if (window.umami && typeof window.umami.identify === 'function') {
      window.umami.identify(id);
    } else if ((tries || 0) < 20) {
      window.setTimeout(function () {
        identify(id, (tries || 0) + 1);
      }, 500);
    }
  }

  function remembered() {
    var found = {};
    var params = new URLSearchParams(window.location.search);
    KEYS.forEach(function (key) {
      var value = params.get(key);
      if (value) found[key] = value.slice(0, 200);
    });
    try {
      if (Object.keys(found).length) {
        window.sessionStorage.setItem(STORE, JSON.stringify(found));
        return found;
      }
      return JSON.parse(window.sessionStorage.getItem(STORE) || '{}');
    } catch (e) {
      return found;
    }
  }

  function decorate(values) {
    if (!Object.keys(values).length) return;
    document.querySelectorAll('iframe[src*="opnform"], iframe[data-src*="opnform"]').forEach(function (frame) {
      var attribute = frame.getAttribute('src') ? 'src' : 'data-src';
      var url;
      try {
        url = new URL(frame.getAttribute(attribute), window.location.href);
      } catch (e) {
        return;
      }
      var changed = false;
      Object.keys(values).forEach(function (key) {
        if (!url.searchParams.has(key)) {
          url.searchParams.set(key, values[key]);
          changed = true;
        }
      });
      if (changed) frame.setAttribute(attribute, url.toString());
    });
  }

  var values = remembered();
  var visitor = visitorId();
  if (visitor) values.besucher = visitor;
  identify(visitor);
  decorate(values);
  // Formulare, die erst später eingefügt werden (Pop-ups, Seitenbaukästen).
  if ('MutationObserver' in window) {
    new MutationObserver(function () {
      decorate(values);
    }).observe(document.body, { childList: true, subtree: true });
  }
})();
