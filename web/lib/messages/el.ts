import type { Messages } from "./en";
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


export const el: Messages = {
  ...shell.el,
  ...cashflow.el,
  ...ledger.el,
  ...agents.el,
  ...brief.el,
  ...settings.el,
  ...reports.el,
  ...financing.el,
  ...alerts.el,
  ...afford.el,
  ...personal.el,
  ...assistant.el,
  ...offers.el,
  ...importPage.el,
  ...city.el,
  ...cityLife.el,
  ...growth.el,
  ...banking.el,
  ...jinius.el,
  ...pay.el,
  ...home.el,
  ...landing.el,
  ...actions.el,
  ...inventory.el,
  ...opportunities.el,
  ...loans.el,
  ...b2c.el,
  ...funding.el,
  ...goalpath.el,
  ...picks.el,
  ...transactions.el,
  ...value.el,
  "app.tagline": "Η οικονομική σας ομάδα με τεχνητή νοημοσύνη",
  "lang.switch": "English",
  "lang.switchLabel": "Αλλαγή γλώσσας στα Αγγλικά",
  "mode.sandbox": "Δεδομένα επίδειξης",
  "mode.sandboxHint": "Εμφανίζονται δείγματα δεδομένων. Οι κλήσεις προς την τράπεζα είναι ανενεργές.",
  "mode.live": "BoC sandbox",
  "mode.sandboxStory": "Sandbox BoC · ιστορία επίδειξης",
  "mode.statement": "Η κίνησή σας",

  "connect.title": "Δείτε τα ταμειακά σας 90 μέρες μπροστά",
  "connect.body":
    "Συνδέστε τον λογαριασμό σας στην Τράπεζα Κύπρου και το Jinius. Η Pyxis διαβάζει τις κινήσεις και τα τιμολόγιά σας, εντοπίζει έγκαιρα ένα ταμειακό κενό και προτείνει πώς να το καλύψετε. Σαν πυξίδα, δείχνει τον δρόμο· εσείς αποφασίζετε, και τίποτα δεν γίνεται χωρίς την έγκρισή σας.",
  "connect.manage.title": "Τι θέλετε να διαχειρίζεστε; (προαιρετικό)",
  "connect.manage.business": "Την επιχείρησή μου",
  "connect.manage.businessNote": "Ταμειακές ροές, τιμολόγια, προμηθευτές",
  "connect.manage.personal": "Τα προσωπικά μου χρήματα",
  "connect.manage.personalNote": "Έξοδα, αποταμίευση, επενδύσεις",
  "connect.manage.both": "Και τα δύο",
  "connect.manage.bothNote": "Εναλλαγή όποτε θέλετε",
  "connect.bank": "Σύνδεση με Τράπεζα Κύπρου",
  "connect.connecting": "Άνοιγμα Τράπεζας Κύπρου…",
  "connect.consentNote": "Η Pyxis διαβάζει υπόλοιπα και κινήσεις και στέλνει πληρωμή μόνο αφού την εγκρίνετε. Μπορείτε να ανακαλέσετε την πρόσβαση όποτε θέλετε.",
  "connect.failed": "Η Τράπεζα Κύπρου δεν απάντησε. Δοκιμάστε ξανά ή ενεργοποιήστε τα δεδομένα επίδειξης.",

  "callback.working": "Ολοκλήρωση σύνδεσης με την Τράπεζα Κύπρου…",
  "callback.failed": "Η σύνδεση δεν ολοκληρώθηκε: {reason}",
  "callback.missingCode": "Η Τράπεζα Κύπρου δεν επέστρεψε κωδικό έγκρισης. Ξεκινήστε ξανά τη σύνδεση.",
  "callback.back": "Επιστροφή στην Pyxis",

  "accounts.title": "Λογαριασμοί",
  "accounts.available": "Διαθέσιμο",
  "accounts.empty": "Δεν κοινοποιήθηκαν λογαριασμοί στην Pyxis.",
  "tx.title": "Πρόσφατες κινήσεις",
  "tx.empty": "Δεν υπάρχουν κινήσεις σε αυτή την περίοδο.",

  "audit.title": "Ιστορικό ενεργειών",
  "audit.subtitle": "Κάθε ενέργεια, δική σας ή της Pyxis, καταγράφεται εδώ.",
  "audit.empty": "Δεν υπάρχουν ενέργειες ακόμη.",
  "audit.actor.user": "Εσείς",
  "audit.actor.system": "Pyxis",
  "audit.actor.assistant": "Βοηθός Pyxis",
  "audit.actor.bank": "Τράπεζα Κύπρου",
  "audit.actor.customer": "Πελάτης",
  "audit.actor.staff": "Προσωπικό",

  "settings.revoke": "Αποσύνδεση τράπεζας",
  "settings.revokeConfirm": "Αποσύνδεση από την Τράπεζα Κύπρου; Η Pyxis θα σταματήσει να διαβάζει τους λογαριασμούς σας.",

  "forecast.short": "Θα σας λείψουν {amount} στις {date}.",
  "forecast.ok": "Τα ταμειακά σας μένουν θετικά τις επόμενες 90 μέρες.",
  "forecast.okLow": "Τα λιγότερα που θα έχετε είναι {amount}, στις {date}.",
  "forecast.shortSub": "Αν δεν αλλάξει κάτι, ο τρεχούμενος λογαριασμός σας θα πέσει κάτω από το μηδέν στις {date}. Η Pyxis βρήκε τρόπους να καλύψει το μεγαλύτερο μέρος του κενού.",
  "forecast.closedSub": "Το πλάνο που εγκρίνατε κρατά τον λογαριασμό σας θετικό. Χωρίς αυτό θα σας έλειπαν {amount}.",
  "forecast.shortAfterPlan": "Το πλάνο σας μείωσε το κενό από {before}. Η Τράπεζα Κύπρου μπορεί να καλύψει το υπόλοιπο.",
  "forecast.cashToday": "Ταμείο σήμερα",
  "forecast.lowest": "Τα λιγότερα μετρητά σας",
  "forecast.atRisk": "Σας χρωστάνε, καθυστερημένα",
  "forecast.vatDue": "ΦΠΑ έως {date}",
  "forecast.balance": "Αναμενόμενο υπόλοιπο",
  "forecast.withoutPlan": "Χωρίς το πλάνο",
  "forecast.shortfall": "Κάτω από το μηδέν",
  "forecast.lowestLabel": "{amount} στις {date}",
  "forecast.chartLabel": "Το αναμενόμενο υπόλοιπό σας για τις επόμενες 90 μέρες",
  "forecast.showTable": "Προβολή ως πίνακας",
  "forecast.hideTable": "Απόκρυψη πίνακα",
  "forecast.colDate": "Ημ/νία",
  "forecast.colBalance": "Υπόλοιπο",
  "forecast.colWhat": "Τι συμβαίνει",
  "forecast.howTitle": "Πώς το υπολογίζει η Pyxis",
  "forecast.asOf": "Τι έρχεται, υπολογισμένο στις {date} από 6 μήνες κινήσεων, ανοιχτά τιμολόγια, λογαριασμούς προμηθευτών και το ημερολόγιο ΦΠΑ.",
  "plan.title": "Το πλάνο της Pyxis",
  "plan.subtitle": "Η Pyxis προτείνει αυτές τις κινήσεις. Τίποτα δεν γίνεται αν δεν πείτε ναι.",
  "plan.thinking": "Οι βοηθοί σας εξετάζουν τιμολόγια, λογαριασμούς και προθεσμίες…",
  "plan.empty": "Δεν χρειάζεται κάτι από εσάς αυτή τη στιγμή.",
  "plan.approve": "Ναι, να γίνει",
  "plan.dismiss": "Όχι τώρα",
  "plan.approveAll": "Έγκριση όλων ({count})",
  "plan.working": "Σε εξέλιξη…",
  "plan.workingStep": "Σε εξέλιξη… {n} από {total}",
  "plan.sendingBatch": "Στέλνουμε τις πληρωμές στην Τράπεζα Κύπρου…",
  "plan.impact": "+{amount} όταν τα χρήματα είναι λιγότερα",
  "plan.noImpact": "Σας κρατά σε τάξη",
  "plan.preview": "Προεπισκόπηση μηνύματος",
  "plan.hidePreview": "Απόκρυψη μηνύματος",
  "plan.agent.collections": "Να πληρωθείτε",
  "plan.agent.payments": "Οι λογαριασμοί σας",
  "plan.agent.compliance": "Φόροι και ΦΠΑ",
  "plan.agent.financing": "Δάνεια",
  "plan.agent.procurement": "Φθηνότεροι προμηθευτές",
  "plan.status.executed": "Ολοκληρώθηκε",
  "plan.status.rejected": "Απορρίφθηκε",
  "plan.status.failed": "Απέτυχε",
  "plan.result.outbox": "Η υπενθύμιση στάλθηκε στο {to} με σύνδεσμο πληρωμής JCC.",
  "plan.result.batch": "Η δέσμη {batch} υποβλήθηκε στην Τράπεζα Κύπρου: {count} πληρωμές, {amount}. Κατάσταση: {status}.",
  "plan.result.reschedule": "Η πληρωμή προγραμματίστηκε για τις {date}.",
  "plan.result.vat": "Δεσμεύτηκαν {amount}. Υπενθύμιση στις {date}.",
  "plan.result.failed": "Δεν ολοκληρώθηκε: {reason}",
  "plan.done": "Ολοκληρώθηκε",
  "plan.history": "Ολοκληρωμένες και απορριφθείσες ({count})",
  "financing.eyebrow": "Τράπεζα Κύπρου",
  "financing.apply": "Αίτηση με ένα άγγιγμα",
  "financing.applying": "Υποβολή αίτησης…",
  "financing.terms": "{months} μήνες με {apr}% ετήσιο επιτόκιο, περίπου {monthly} τον μήνα",
  "financing.approved": "Εγκρίθηκε. Τα {amount} θα κατατεθούν στον λογαριασμό σας στις {date}.",
  "financing.ref": "Αίτηση {ref}",
  "financing.demoNote": "Επίδειξη: η απόφαση δανειοδότησης είναι προσομοίωση.",
  "signal.title": "Σήμα Έξυπνης Λευκωσίας",
  "signal.body": "Τα δεδομένα κίνησης πεζών της πόλης προσαρμόζουν τις αναμενόμενες πωλήσεις σας.",
  "signal.item": "{name}, {dates}: {uplift} αναμενόμενες πωλήσεις",
  "signal.sample": "Δείγμα δεδομένων κίνησης.",
  "connect.jinius": "Jinius",
  "connect.jiniusDemo": "Τιμολόγια και πωλήσεις marketplace από δεδομένα επίδειξης",
  "connect.statementRow": "Δεν έχετε ακόμα πρόσβαση Open Banking;",
  "connect.statementRowBody": "Ανεβάστε την κίνηση του λογαριασμού σας από το 1bank της Τράπεζας Κύπρου και δείτε τους δικούς σας αριθμούς σε ένα λεπτό.",
  "connect.statement": "Ανέβασμα κίνησης",
  "connect.jiniusKey": "Συνδεδεμένο με το κλειδί API του Jinius",
  "connect.jiniusMissing": "Προσθέστε το κλειδί API του Jinius για εισαγωγή τιμολογίων",
  "connect.bankRow": "Τράπεζα Κύπρου",
  "connect.bankRowBody": "Υπόλοιπα, κινήσεις και πληρωμές που εγκρίνετε, μέσω Open Banking (PSD2)",
  "footer.reset": "Επαναφορά επίδειξης",
  "footer.resetConfirm": "Να ξεκινήσει η επίδειξη από την αρχή; Θα διαγραφούν το πλάνο και το ιστορικό ενεργειών.",
  "footer.pitch": "Παρουσίαση",
  "footer.licence": "Ανοιχτός κώδικας με άδεια CC BY-SA 4.0",
  "settings.disconnected": "Η σύνδεση με την Τράπεζα Κύπρου ανακλήθηκε.",
  "error.load": "Δεν φορτώθηκε αυτή η ενότητα: {reason}",
  "error.retry": "Δοκιμάστε ξανά",
  "list.showing": "Εμφανίζονται {shown} από {total}",
  "list.showMore": "Εμφάνιση {count} ακόμη",
  "list.showLess": "Εμφάνιση λιγότερων",
  "list.pagination": "Σελιδοποίηση",
  "list.range": "{from}–{to} από {total}",
  "list.page": "Σελίδα {page}",
  "list.prev": "Προηγούμενη σελίδα",
  "list.next": "Επόμενη σελίδα",
};
