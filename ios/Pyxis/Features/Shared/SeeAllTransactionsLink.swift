// "See all transactions": the way into All transactions from Cash flow → Activity and Spending → All payments.
// CC BY-SA 4.0.
import SwiftUI

struct SeeAllTransactionsLink: View {
    @Environment(AppModel.self) private var app
    let route: Route

    var body: some View {
        NavigationLink(value: route) {
            HStack(spacing: 12) {
                Image(systemName: "list.bullet.rectangle").font(.title3).foregroundStyle(Color.verdigrisDeep).accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 2) {
                    Text(app.t("allTx.seeAll")).font(.body.weight(.semibold)).foregroundStyle(Color.ink)
                    Text(app.t("allTx.seeAllHint")).font(.footnote).foregroundStyle(Color.mutedInk)
                }
                .multilineTextAlignment(.leading)
                .fixedSize(horizontal: false, vertical: true)
                Spacer(minLength: 8)
                Image(systemName: "chevron.right").font(.footnote.weight(.semibold)).foregroundStyle(Color.mutedInk)
                    .accessibilityHidden(true)
            }
            .frame(minHeight: Metrics.minTap)
            .pyxisCard(padding: 14)
        }
        .buttonStyle(.plain)
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier("seeAllTransactions")
    }
}
