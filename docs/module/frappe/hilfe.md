# So geht’s: Frappe

Die Anleitung für Administratoren, die die WebSuite mit ihrer Frappe-Instanz verbinden – der
Grundlage für Helpdesk, Frappe CRM, ERPNext und andere Frappe-Apps. Frappe hat keine eigene App im
Menü, nur eine Einstellungsseite: **Einstellungen → Module → Frappe**. Das „?“ oben rechts führt von
dort hierher.

## Verbinden

1. Unter **Verbindung** eine vorhandene Verbindung „Frappe“ wählen – oder **Neue Verbindung**.
2. Für eine neue: die **Adresse** der Instanz, bei Bedarf die **Adresse für den Browser (wenn
   anders)**, dazu **API-Schlüssel** und **API-Geheimnis**. Beides erzeugen Sie in Frappe am Benutzer
   unter API-Zugang; **Im Benutzer erzeugen** führt dorthin.
3. Ist die Verbindung gewählt, gilt sie sofort („Verbindung gespeichert“), und die Seite zeigt den
   Stand der Instanz.

Eine Verbindung genügt: Helpdesk, Frappe CRM und die anderen Erweiterungen nutzen dieselbe, wenn sie
auf dieser Instanz laufen.

## Stand der Instanz

Unter **Instanz** steht, als wer die WebSuite angemeldet ist und welche Apps auf der Site
installiert sind, jeweils mit Version. Das Symbol neben einer App öffnet sie in Frappe.

Oben rechts:

- **In Frappe öffnen** – der Schreibtisch von Frappe in einem neuen Fenster,
- **Neu laden** – den Stand noch einmal abfragen, etwa nachdem in Frappe eine App dazukam.

Antwortet Frappe nicht, steht der Fehler unter **Verbindung**; meist stimmen Adresse oder Schlüssel
nicht.

## Apps der Erweiterungen

Unter **Apps der Erweiterungen** steht für jede Erweiterung der Module, welche Frappe-App sie braucht
– und ob die auf der Site ist:

- **grün** – installiert,
- **rot** – fehlt,
- **grau** – unbekannt, weil keine Verbindung besteht, oder die Erweiterung ist aus
  (**Erweiterung aus**).

Fehlt eine App, sagt das **i** daneben, wie sie auf die Site kommt. Installiert wird in Frappe
selbst; die WebSuite installiert keine Apps nach.
