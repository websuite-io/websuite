"""Die Meldungen von `core.oidc` auf Englisch - siehe `core/backend/i18n/`."""

en = {
    "Die Anmeldung über einen Anmeldedienst ist nicht eingerichtet.": "Sign-in through an identity provider is not set up.",
    "Der Anmeldedienst nennt sich „{value}“, eingestellt ist „{ISSUER}“.": "The identity provider calls itself “{value}”, the configured one is “{ISSUER}”.",
    "Der Anmeldedienst hat keine Tokens geschickt.": "The identity provider sent no tokens.",
    "Das ID-Token stammt von einem anderen Aussteller.": "The ID token comes from a different issuer.",
    "Das ID-Token ist nicht für diese App ausgestellt.": "The ID token was not issued for this app.",
    "Das ID-Token passt nicht zu dieser Anmeldung.": "The ID token does not match this sign-in.",
    "Das ID-Token ist abgelaufen.": "The ID token has expired.",
    "Die Angaben des Anmeldedienstes widersprechen sich.": "The identity provider's details contradict each other.",
    "Dieses Konto ist hier gesperrt.": "This account is locked here.",
    "Der Anmeldedienst ist nicht erreichbar ({exc}).": "The identity provider cannot be reached ({exc}).",
    "Dem Anmeldedienst fehlt „{field}“.": "The identity provider lacks “{field}”.",
    "Der Anmeldedienst hat ein unlesbares ID-Token geschickt.": "The identity provider sent an unreadable ID token.",
    "Der Anmeldedienst hat den Code nicht angenommen.": "The identity provider did not accept the code.",
    "Der Anmeldedienst hat nicht gesagt, wer angemeldet ist.": "The identity provider did not say who signed in.",
    "Ein Konto „{username}“ gibt es hier schon. Ein Administrator kann es im Admin unter „Oidc identities“ verknüpfen (Kennung beim Anmeldedienst: {subject}).": "An account “{username}” already exists here. An administrator can link it in the admin under “Oidc identities” (identifier at the identity provider: {subject}).",
    "Dieses Konto meldet sich hier nicht an.": "This account does not sign in here.",
}
