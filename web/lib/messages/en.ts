export const en = {
  "app.tagline": "Your AI finance team",
  "lang.switch": "Ελληνικά",
  "lang.switchLabel": "Switch language to Greek",
  "mode.sandbox": "Demo data",
  "mode.sandboxHint": "Showing sample data. Live bank calls are off.",
  "mode.live": "BoC sandbox",

  "connect.title": "See your cash 90 days ahead",
  "connect.body":
    "Connect your Bank of Cyprus account and Jinius. Tameio reads your transactions and invoices, spots a cash shortfall weeks early, and proposes how to close it. Nothing moves without your approval.",
  "connect.bank": "Connect Bank of Cyprus",
  "connect.connecting": "Opening Bank of Cyprus…",
  "connect.consentNote": "Read-only access to balances and transactions. You can revoke it at any time.",
  "connect.failed": "Bank of Cyprus didn't respond. Try again, or switch on demo data.",

  "callback.working": "Finishing your Bank of Cyprus connection…",
  "callback.failed": "The connection wasn't completed: {reason}",
  "callback.missingCode": "Bank of Cyprus didn't return an approval code. Start the connection again.",
  "callback.back": "Back to Tameio",

  "accounts.title": "Accounts",
  "accounts.available": "Available",
  "accounts.empty": "No accounts were shared with Tameio.",
  "tx.title": "Recent transactions",
  "tx.empty": "No transactions in this period.",

  "audit.title": "Activity",
  "audit.subtitle": "Every action Tameio or you take is recorded here.",
  "audit.empty": "No activity yet.",
  "audit.actor.user": "You",
  "audit.actor.system": "Tameio",

  "settings.revoke": "Disconnect bank",
  "settings.revokeConfirm": "Disconnect Bank of Cyprus? Tameio will stop reading your accounts.",

  "error.load": "Couldn't load this section: {reason}",
  "error.retry": "Try again",
};

export type Messages = Record<keyof typeof en, string>;
