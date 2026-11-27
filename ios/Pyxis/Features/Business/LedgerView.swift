// Invoices & bills (GET /ledger). CC BY-SA 4.0.
import SwiftUI

struct LedgerView: View {
    @Environment(AppModel.self) private var app
    @State private var side = 0

    var body: some View {
        Page(title: app.t("nav.ledger"), subtitle: app.t("ledger.subtitle")) {
            Loaded({ try await $0.get("/ledger", as: Ledger.self) }) { ledger, _ in
                VStack(alignment: .leading, spacing: 16) {
                    Picker(app.t("nav.ledger"), selection: $side) {
                        Text(app.t("ledger.invoices")).tag(0)
                        Text(app.t("ledger.bills")).tag(1)
                    }
                    .pickerStyle(.segmented)
                    if side == 0 { invoices(ledger) } else { bills(ledger) }
                }
            }
        }
    }

    private func invoices(_ l: Ledger) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            VStack(spacing: 8) {
                KeyValueRow(label: app.t("ledger.owed"), value: app.money(l.receivables.totalCents))
                KeyValueRow(label: app.t("ledger.overdue"), value: app.money(l.receivables.overdueCents),
                            valueColor: l.receivables.overdueCents > 0 ? .shortfall : .ink)
            }
            .pyxisCard()
            ShowMoreList(l.receivables.items, name: "invoices") { inv in
                VStack(alignment: .leading, spacing: 6) {
                    HStack(alignment: .firstTextBaseline) {
                        Text(inv.customerName).font(.headline).foregroundStyle(Color.ink)
                        Spacer()
                        Text(app.money(inv.amountCents)).font(.headline).monospacedDigit().foregroundStyle(Color.ink)
                    }
                    HStack(spacing: 8) {
                        Text(app.t("ledger.invoiceNo", inv.number)).font(.subheadline).foregroundStyle(Color.mutedInk)
                        Text(verbatim: "·").foregroundStyle(Color.mutedInk)
                        Text(app.t("ledger.due", app.date(inv.dueDate))).font(.subheadline).foregroundStyle(Color.mutedInk)
                    }
                    HStack(spacing: 6) {
                        stateBadge(inv.state, days: inv.daysOverdue)
                        if let sent = inv.reminderSentOn {
                            Pill(text: app.t("ledger.reminded", app.date(sent)))
                        }
                    }
                }
                .pyxisCard()
                .accessibilityElement(children: .combine)
            }
        }
    }

    private func bills(_ l: Ledger) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            VStack(spacing: 8) {
                KeyValueRow(label: app.t("ledger.toPay"), value: app.money(l.payables.totalCents))
                KeyValueRow(label: app.t("ledger.scheduled"), value: app.money(l.payables.scheduledCents))
            }
            .pyxisCard()
            ShowMoreList(l.payables.items, name: "bills") { bill in
                VStack(alignment: .leading, spacing: 6) {
                    HStack(alignment: .firstTextBaseline) {
                        Text(bill.supplierName).font(.headline).foregroundStyle(Color.ink)
                        Spacer()
                        Text(app.money(bill.amountCents)).font(.headline).monospacedDigit().foregroundStyle(Color.ink)
                    }
                    Text(bill.description).font(.subheadline).foregroundStyle(Color.mutedInk)
                    HStack(spacing: 6) {
                        Text(app.t("ledger.due", app.date(bill.dueDate))).font(.subheadline).foregroundStyle(Color.mutedInk)
                        if let pay = bill.payDate, pay != bill.dueDate {
                            Pill(text: app.t("ledger.payOn", app.date(pay)))
                        }
                        stateBadge(bill.state, days: 0)
                    }
                }
                .pyxisCard()
                .accessibilityElement(children: .combine)
            }
        }
    }

    @ViewBuilder
    private func stateBadge(_ state: String, days: Int) -> some View {
        switch state {
        case "overdue": Pill(text: app.t("ledger.daysLate", String(days)), fill: .shortfallSoft, foreground: .shortfall)
        case "paid": Pill(text: app.t("ledger.state.paid"))
        case "scheduled": Pill(text: app.t("ledger.state.scheduled"))
        case "moved": Pill(text: app.t("ledger.state.moved"))
        case "reminder_sent": EmptyView()
        case "due": Pill(text: app.t("ledger.state.due"), fill: .carobSoft, foreground: .carobDeep)
        default: Pill(text: app.t("ledger.state.open"), fill: .limestoneDeep, foreground: .mutedInk)
        }
    }
}
