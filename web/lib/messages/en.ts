import * as shell from "./pages/shell";
import * as cashflow from "./pages/cashflow";
import * as ledger from "./pages/ledger";
import * as agents from "./pages/agents";
import * as brief from "./pages/brief";
import * as settings from "./pages/settings";
import * as reports from "./pages/reports";
import * as financing from "./pages/financing";
import * as alerts from "./pages/alerts";
import * as afford from "./pages/afford";
import * as personal from "./pages/personal";
import * as assistant from "./pages/assistant";
import * as offers from "./pages/offers";
import * as importPage from "./pages/import";
import * as city from "./pages/city";
import * as cityLife from "./pages/city-life";
import * as growth from "./pages/growth";
import * as banking from "./pages/banking";
import * as jinius from "./pages/jinius";
import * as pay from "./pages/pay";
import * as home from "./pages/home";
import * as landing from "./pages/landing";
import * as actions from "./pages/actions";
import * as inventory from "./pages/inventory";
import * as opportunities from "./pages/opportunities";
import * as loans from "./pages/loans";
import * as b2c from "./pages/b2c";
import * as funding from "./pages/funding";
import * as goalpath from "./pages/goalpath";
import * as picks from "./pages/picks";
import * as transactions from "./pages/transactions";
import * as value from "./pages/value";

export const en = {
  ...shell.en,
  ...cashflow.en,
  ...ledger.en,
  ...agents.en,
  ...brief.en,
  ...settings.en,
  ...reports.en,
  ...financing.en,
  ...alerts.en,
  ...afford.en,
  ...personal.en,
  ...assistant.en,
  ...offers.en,
  ...importPage.en,
  ...city.en,
  ...cityLife.en,
  ...growth.en,
  ...banking.en,
  ...jinius.en,
  ...pay.en,
  ...home.en,
  ...landing.en,
  ...actions.en,
  ...inventory.en,
  ...opportunities.en,
  ...loans.en,
  ...b2c.en,
  ...funding.en,
  ...goalpath.en,
  ...picks.en,
  ...transactions.en,
  ...value.en,
  "app.tagline": "Your AI finance team",
  "lang.switch": "Ελληνικά",
  "lang.switchLabel": "Switch language to Greek",
  "mode.sandbox": "Demo data",
  "mode.sandboxHint": "Showing sample data. Live bank calls are off.",
  "mode.live": "BoC sandbox",
  "mode.sandboxStory": "BoC sandbox · demo story",
  "mode.statement": "Your statement",

  "connect.title": "See your cash 90 days ahead",
  "connect.body":
    "Connect your Bank of Cyprus account and Jinius. Pyxis reads your transactions and invoices, spots a cash shortfall weeks early, and proposes how to close it. Like a compass, it shows the way; you decide, and nothing moves without your approval.",
  "connect.manage.title": "What do you want to manage? (optional)",
  "connect.manage.business": "My business",
  "connect.manage.businessNote": "Cash flow, invoices, suppliers",
  "connect.manage.personal": "My personal money",
  "connect.manage.personalNote": "Spending, saving, investing",
  "connect.manage.both": "Both",
  "connect.manage.bothNote": "Switch between them any time",
  "connect.bank": "Connect Bank of Cyprus",
  "connect.connecting": "Opening Bank of Cyprus…",
  "connect.consentNote": "Pyxis reads balances and transactions, and can only send a payment after you approve it. You can revoke access at any time.",
  "connect.failed": "Bank of Cyprus didn't respond. Try again, or switch on demo data.",

  "callback.working": "Finishing your Bank of Cyprus connection…",
  "callback.failed": "The connection wasn't completed: {reason}",
  "callback.missingCode": "Bank of Cyprus didn't return an approval code. Start the connection again.",
  "callback.back": "Back to Pyxis",

  "accounts.title": "Accounts",
  "accounts.available": "Available",
  "accounts.empty": "No accounts were shared with Pyxis.",
  "tx.title": "Recent transactions",
  "tx.empty": "No transactions in this period.",

  "audit.title": "Activity",
  "audit.subtitle": "Every action Pyxis or you take is recorded here.",
  "audit.empty": "No activity yet.",
  "audit.actor.user": "You",
  "audit.actor.system": "Pyxis",
  "audit.actor.assistant": "Pyxis assistant",
  "audit.actor.bank": "Bank of Cyprus",
  "audit.actor.customer": "Customer",
  "audit.actor.staff": "Staff",

  "settings.revoke": "Disconnect bank",
  "settings.revokeConfirm": "Disconnect Bank of Cyprus? Pyxis will stop reading your accounts.",

  "forecast.short": "You'll be {amount} short on {date}.",
  "forecast.ok": "Your cash stays above zero for the next 90 days.",
  "forecast.okLow": "The least you'll have is {amount}, on {date}.",
  "forecast.shortSub": "Unless something changes, your current account goes below zero on {date}. Pyxis has found ways to close most of the gap.",
  "forecast.closedSub": "The plan you approved keeps your account positive. Without it you would have been {amount} short.",
  "forecast.shortAfterPlan": "Your plan cut the gap from {before}. Bank of Cyprus can cover the rest.",
  "forecast.cashToday": "Cash today",
  "forecast.lowest": "Least cash you'll have",
  "forecast.atRisk": "Overdue from customers",
  "forecast.vatDue": "VAT due {date}",
  "forecast.balance": "Expected balance",
  "forecast.withoutPlan": "Without the plan",
  "forecast.shortfall": "Below zero",
  "forecast.lowestLabel": "{amount} on {date}",
  "forecast.chartLabel": "Your expected cash balance for the next 90 days",
  "forecast.showTable": "Show as table",
  "forecast.hideTable": "Hide table",
  "forecast.colDate": "Date",
  "forecast.colBalance": "Balance",
  "forecast.colWhat": "What happens",
  "forecast.howTitle": "How Pyxis works this out",
  "forecast.asOf": "What's coming, worked out on {date} from 6 months of transactions, open invoices, bills and the VAT calendar.",
  "plan.title": "Pyxis's plan",
  "plan.subtitle": "Pyxis suggests these moves. Nothing happens until you say yes.",
  "plan.thinking": "Your agents are reviewing invoices, bills and deadlines…",
  "plan.empty": "Nothing needs your attention right now.",
  "plan.approve": "Yes, do it",
  "plan.dismiss": "Not now",
  "plan.approveAll": "Approve all ({count})",
  "plan.working": "Working…",
  "plan.workingStep": "Working… {n} of {total}",
  "plan.sendingBatch": "Sending the batch to Bank of Cyprus…",
  "plan.impact": "+{amount} when money is tightest",
  "plan.noImpact": "Keeps you on track",
  "plan.preview": "Preview message",
  "plan.hidePreview": "Hide message",
  "plan.agent.collections": "Getting you paid",
  "plan.agent.payments": "Paying your bills",
  "plan.agent.compliance": "Tax and VAT",
  "plan.agent.financing": "Loans",
  "plan.agent.procurement": "Cheaper suppliers",
  "plan.status.executed": "Done",
  "plan.status.rejected": "Dismissed",
  "plan.status.failed": "Failed",
  "plan.result.outbox": "Reminder sent to {to} with a JCC pay link.",
  "plan.result.batch": "Batch {batch} submitted to Bank of Cyprus: {count} payments, {amount}. Status: {status}.",
  "plan.result.reschedule": "Payment scheduled for {date}.",
  "plan.result.vat": "{amount} reserved. Reminder set for {date}.",
  "plan.result.failed": "This didn't go through: {reason}",
  "plan.done": "Done",
  "plan.history": "Done and dismissed ({count})",
  "financing.eyebrow": "Bank of Cyprus",
  "financing.apply": "Apply in one tap",
  "financing.applying": "Applying…",
  "financing.terms": "{months} months at {apr}% APR, about {monthly} a month",
  "financing.approved": "Approved. {amount} will be paid into your account on {date}.",
  "financing.ref": "Application {ref}",
  "financing.demoNote": "Demo: the lending decision is simulated.",
  "signal.title": "Smart Nicosia signal",
  "signal.body": "City footfall data adjusts your expected sales.",
  "signal.item": "{name}, {dates}: {uplift} expected sales",
  "signal.sample": "Sample footfall data.",
  "connect.jinius": "Jinius",
  "connect.jiniusDemo": "Invoices and marketplace sales from demo data",
  "connect.statementRow": "No Open Banking access yet?",
  "connect.statementRowBody": "Upload your Bank of Cyprus statement (1bank export) and see your own numbers in a minute.",
  "connect.statement": "Upload statement",
  "connect.jiniusKey": "Connected with your Jinius API key",
  "connect.jiniusMissing": "Add your Jinius API key to import invoices",
  "connect.bankRow": "Bank of Cyprus",
  "connect.bankRowBody": "Balances, transactions and payments you approve, through Open Banking (PSD2)",
  "footer.reset": "Reset demo",
  "footer.resetConfirm": "Start the demo again from the beginning? This clears the plan and the activity log.",
  "footer.pitch": "Pitch deck",
  "footer.licence": "Open source under CC BY-SA 4.0",
  "settings.disconnected": "Bank of Cyprus disconnected.",
  "error.load": "Couldn't load this section: {reason}",
  "error.retry": "Try again",
  "list.showing": "Showing {shown} of {total}",
  "list.showMore": "Show {count} more",
  "list.showLess": "Show fewer",
  "list.pagination": "Pagination",
  "list.range": "{from}–{to} of {total}",
  "list.page": "Page {page}",
  "list.prev": "Previous page",
  "list.next": "Next page",
};

export type Messages = Record<keyof typeof en, string>;
