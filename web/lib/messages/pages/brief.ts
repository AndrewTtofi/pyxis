// Messages for the /brief page. Keys are prefixed "brief." to avoid clashes.
// The brief's own text (subject, paragraphs, sections) is written server-side in EN or EL.
export const en = {
  "brief.title": "Weekly brief",
  "brief.subtitle": "The short note Tameio sends you every week, written from your latest numbers. Here is a preview.",
  "brief.weeks": "Choose a week",
  "brief.from": "From",
  "brief.fromName": "Tameio, your finance assistant",
  "brief.to": "To",
  "brief.date": "Date",
  "brief.subject": "Subject",
  "brief.sentOn": "Sent on {date}",
  "brief.arrivesOn": "Arrives {date} at {time}",
  "brief.sentNote": "This week's brief has gone out already. It is shown again here with today's numbers.",
  "brief.delivery.title": "How it arrives",
  "brief.delivery.off": "Switched off",
  "brief.delivery.demo":
    "This demo has no email provider, so the brief is shown here instead. Once email is connected, the same note lands in your inbox.",
  "brief.delivery.settings": "Change delivery in Settings",
  "brief.copy": "Copy as text",
  "brief.copied": "Copied to the clipboard",
  "brief.copyFailed": "Couldn't copy. Try again.",
  "brief.how.title": "How it's written",
  "brief.how.body":
    "Every line comes from your Bank of Cyprus account, your Jinius invoices and bills, and the same 90-day forecast you see on the overview. Nothing is guessed, and sections with nothing to say are left out.",
  "brief.empty": "Nothing to report for this week.",
  "brief.loading": "Writing your brief…",
};

export const el: Record<keyof typeof en, string> = {
  "brief.title": "Εβδομαδιαία ενημέρωση",
  "brief.subtitle": "Το σύντομο σημείωμα που σας στέλνει το Tameio κάθε εβδομάδα, με τα πιο πρόσφατα στοιχεία σας. Δείτε πώς θα είναι.",
  "brief.weeks": "Επιλέξτε εβδομάδα",
  "brief.from": "Από",
  "brief.fromName": "Tameio, ο οικονομικός σας βοηθός",
  "brief.to": "Προς",
  "brief.date": "Ημερομηνία",
  "brief.subject": "Θέμα",
  "brief.sentOn": "Στάλθηκε {date}",
  "brief.arrivesOn": "Φτάνει {date} στις {time}",
  "brief.sentNote": "Η ενημέρωση αυτής της εβδομάδας έχει ήδη σταλεί. Εδώ τη βλέπετε ξανά με τα σημερινά στοιχεία.",
  "brief.delivery.title": "Πώς σας έρχεται",
  "brief.delivery.off": "Απενεργοποιημένη",
  "brief.delivery.demo":
    "Η έκδοση επίδειξης δεν στέλνει email, γι' αυτό η ενημέρωση εμφανίζεται εδώ. Μόλις συνδεθεί το email, το ίδιο σημείωμα θα φτάνει στα εισερχόμενά σας.",
  "brief.delivery.settings": "Αλλαγή αποστολής στις Ρυθμίσεις",
  "brief.copy": "Αντιγραφή ως κείμενο",
  "brief.copied": "Αντιγράφηκε στο πρόχειρο",
  "brief.copyFailed": "Η αντιγραφή δεν έγινε. Δοκιμάστε ξανά.",
  "brief.how.title": "Πώς γράφεται",
  "brief.how.body":
    "Κάθε γραμμή βασίζεται στον λογαριασμό σας στην Τράπεζα Κύπρου, στα τιμολόγια και τους λογαριασμούς σας στο Jinius και στην ίδια πρόβλεψη 90 ημερών που βλέπετε στην επισκόπηση. Τίποτα δεν είναι εικασία και όσες ενότητες δεν έχουν κάτι να πουν παραλείπονται.",
  "brief.empty": "Δεν υπάρχει κάτι να αναφερθεί αυτή την εβδομάδα.",
  "brief.loading": "Γράφουμε την ενημέρωσή σας…",
};
