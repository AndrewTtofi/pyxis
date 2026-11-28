// Personal transactions, newest first, as a paged table with a category filter (GET /personal/transactions).
// `TransactionsList` is also the "All payments" tab of Spending. CC BY-SA 4.0.
import SwiftUI

struct TransactionsView: View {
    @Environment(AppModel.self) private var app
    @State private var category: String?

    var body: some View {
        Page(title: app.t("p.tx.title")) {
            TransactionsList(category: $category)
        }
    }
}

/// The filter and the paged rows. The category can be set from outside (Spending: tap a category bar).
struct TransactionsList: View {
    @Environment(AppModel.self) private var app
    @Binding var category: String?

    var body: some View {
        Loaded({ try await $0.get("/personal/transactions?limit=500", as: [PersonalTransaction].self) }) { all, _ in
            let cats = Array(Set(all.map(\.category))).sorted { label($0) < label($1) }
            let rows = all.filter { category == nil || $0.category == category }
            VStack(alignment: .leading, spacing: 12) {
                Picker(app.t("p.tx.category"), selection: $category) {
                    Text(app.t("cashflow.events.allCategories")).tag(String?.none)
                    ForEach(cats, id: \.self) { Text(label($0)).tag(String?.some($0)) }
                }
                .pickerStyle(.menu)
                .accessibilityIdentifier("txCategory")
                if rows.isEmpty {
                    Text(app.t("p.tx.empty")).font(.subheadline).foregroundStyle(Color.mutedInk).pyxisCard()
                } else {
                    PagedList(rows, name: "transactions") { tx in
                        HStack(alignment: .firstTextBaseline) {
                            VStack(alignment: .leading, spacing: 2) {
                                Text(tx.merchant).font(.subheadline.weight(.medium)).foregroundStyle(Color.ink)
                                Text("\(app.date(tx.date)) · \(label(tx.category))").font(.caption).foregroundStyle(Color.mutedInk)
                            }
                            Spacer(minLength: 8)
                            Text(app.money(tx.amountCents, sign: true, precise: true))
                                .font(.subheadline.weight(.semibold)).monospacedDigit()
                                .foregroundStyle(tx.amountCents > 0 ? Color.verdigrisDeep : Color.ink)
                        }
                        .padding(.horizontal, 14)
                        .padding(.vertical, 10)
                        .accessibilityElement(children: .combine)
                    }
                    .id(category ?? "all")
                }
            }
        }
    }

    private func label(_ c: String) -> String {
        let k = "import.cat.\(c)"
        let s = app.t(k)
        return s == k ? c.replacingOccurrences(of: "_", with: " ").capitalized : s
    }
}
