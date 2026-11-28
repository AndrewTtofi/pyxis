// Spending (web /personal/spending, web/components/personal/spending.tsx): "Where it went" (this month by category,
// each bar with a one-line Pyxis hint, then "Pyxis suggests for your spending": one decision card per category
// from GET /personal/tips) and "All payments" (the transactions, filtered by a tapped category). Approving a tip
// is POST /personal/tips/{id}/approve after "Do this now?"; "Not now" is .../dismiss; both audited by the API.
// CC BY-SA 4.0.
import SwiftUI

struct SpendingView: View {
    @Environment(AppModel.self) private var app
    @State private var tab = "where"
    @State private var category: String?

    var body: some View {
        Page(title: app.t("p.spending.title"), subtitle: app.t("p.spending.subtitle")) {
            PageTabs(label: app.t("p.tabs.label"), items: [
                TabItem(id: "where", title: app.t("p.spending.tab.where")),
                TabItem(id: "list", title: app.t("p.spending.tab.list")),
            ], selection: $tab, name: "spendingTab")
            if tab == "list" {
                SeeAllTransactionsLink(route: .personalAllTransactions)
                TransactionsList(category: $category)
            } else {
                Loaded({ api async throws -> (PersonalOverview, [SpendingTip]) in
                    async let o = api.get("/personal/overview", as: PersonalOverview.self)
                    async let tips = api.get("/personal/tips", as: [SpendingTip].self)
                    return try await (o, tips)
                }) { data, reload in
                    VStack(alignment: .leading, spacing: 24) {
                        CategoryBars(categories: data.0.categories, hints: SpendingTip.hints(data.1, app.t)) { key in
                            category = key
                            withAnimation { tab = "list" }
                        }
                        SpendingTips(tips: data.1, reload: reload)
                    }
                }
            }
        }
        .onAppear { if let t = app.tabRequest.removeValue(forKey: "spending") { tab = t } }
    }
}

/// This month by category, against the budget; a tap shows that category's payments.
struct CategoryBars: View {
    @Environment(AppModel.self) private var app
    let categories: [PersonalOverview.Category]
    var hints: [String: String] = [:]
    var onSelect: ((String) -> Void)?

    var body: some View {
        let largest = max(1, categories.map { abs($0.spentCents) }.max() ?? 1)
        VStack(alignment: .leading, spacing: 12) {
            SectionHeader(title: app.t("p.categories.title"), subtitle: app.t("p.categories.subtitle"))
            ShowMoreList(categories, step: 5, name: "categories", spacing: 10) { c in
                Button { onSelect?(c.key) } label: { bar(c, largest: largest) }
                    .buttonStyle(.plain)
                    .disabled(onSelect == nil)
                    .accessibilityIdentifier("category.\(c.key)")
            }
        }
    }

    private func bar(_ c: PersonalOverview.Category, largest: Int) -> some View {
        let spent = abs(c.spentCents)
        let over = c.budgetCents > 0 && spent > c.budgetCents
        let near = c.budgetCents > 0 && !over && Double(spent) > Double(c.budgetCents) * 0.85
        let last = abs(c.lastMonthCents)
        let change = last > 0 ? Int((Double(spent - last) / Double(last) * 100).rounded()) : 0
        let maxV = c.budgetCents > 0 ? c.budgetCents : largest
        let fill: Color = over ? .shortfall : near ? .carob : c.budgetCents > 0 ? .verdigris : .baselineGrey
        return VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline) {
                Text(app.t.pick(c.label, c.labelEl)).font(.body.weight(.medium)).foregroundStyle(Color.ink)
                Spacer(minLength: 8)
                Text(app.money(spent)).font(.body.weight(.semibold)).monospacedDigit().foregroundStyle(Color.ink)
            }
            GeometryReader { g in
                Capsule().fill(Color.limestoneDeep)
                    .overlay(alignment: .leading) {
                        Capsule().fill(fill).frame(width: g.size.width * min(1, CGFloat(spent) / CGFloat(max(maxV, 1))))
                    }
            }
            .frame(height: 8)
            .accessibilityHidden(true)
            FlowLayout(spacing: 12, lineSpacing: 2) {
                Text(over ? app.t("p.categories.over", app.money(spent - c.budgetCents))
                     : c.budgetCents > 0 ? app.t("p.categories.budget", app.money(spent), app.money(c.budgetCents))
                     : app.t("p.categories.noBudget"))
                    .foregroundStyle(over ? Color.shortfall : Color.mutedInk)
                    .fontWeight(over ? .medium : .regular)
                if change != 0 {
                    Text(app.t("p.categories.vsLast", "\(change > 0 ? "+" : "−")\(abs(change))%")).foregroundStyle(Color.mutedInk)
                }
            }
            .font(.footnote)
            if let hint = hints[c.key] {
                Text(app.t("tips.hint", hint))
                    .font(.subheadline.weight(.medium)).foregroundStyle(Color.verdigrisDeep)
                    .multilineTextAlignment(.leading)
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityIdentifier("hint.\(c.key)")
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.white, in: RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous).strokeBorder(Color.hairline))
        .contentShape(Rectangle())
        .accessibilityElement(children: .combine)
    }
}

/// "Pyxis suggests for your spending": one decision card per category, the biggest first, then "Show more".
struct SpendingTips: View {
    @Environment(AppModel.self) private var app
    let tips: [SpendingTip]
    let reload: () async -> Void

    var body: some View {
        let shown = SpendingTip.visible(tips)
        if !shown.isEmpty {
            VStack(alignment: .leading, spacing: 12) {
                SectionHeader(title: app.t("tips.title"), subtitle: app.t("tips.subtitle"))
                ShowMoreList(shown, step: 1, name: "tips") { tip in TipCard(tip: tip, reload: reload) }
            }
            .accessibilityElement(children: .contain)
            .accessibilityIdentifier("spendingTips")
        }
    }
}

private struct TipCard: View {
    @Environment(AppModel.self) private var app
    let tip: SpendingTip
    let reload: () async -> Void
    @State private var asking = false
    @State private var busy = false
    @State private var error: String?

    var body: some View {
        let title = app.t.pick(tip.title, tip.titleEl)
        let approved = tip.status == "approved"
        DecisionCard(
            source: DecisionSource(partner: tip.partner),
            sourceLabel: app.t("tips.partner.\(tip.partner)"),
            title: title,
            benefit: tip.figureCents > 0 ? app.t("tips.figure.\(tip.figure)", app.money(tip.figureCents)) : nil,
            status: approved ? (app.t.pick(tip.done ?? app.t("p.sugg.approved"), tip.doneEl), .good) : nil,
            primary: approved ? nil : app.t.pick(tip.action.label, tip.action.labelEl),
            primaryID: "tipPrimary.\(tip.id)",
            primaryHint: tip.action.type == "do" ? app.t("decision.hint") : nil,
            busy: busy,
            notNowID: "tipNotNow.\(tip.id)",
            titleID: "tipTitle.\(tip.id)",
            onPrimary: {
                if tip.action.type == "link", let href = tip.action.href { app.navigate(href: href) } else { asking = true }
            },
            onNotNow: approved ? nil : { Task { await decide("dismiss") } },
            extra: {
                Text(app.t.pick(tip.why, tip.whyEl))
                    .font(.body).foregroundStyle(Color.ink)
                    .fixedSize(horizontal: false, vertical: true)
                if let error { StatusNote(text: app.t("tips.failed", error), error: true) }
            },
            details: { EmptyView() }
        )
        .accessibilityIdentifier("tip.\(tip.id)")
        .confirmDecision(isPresented: $asking, message: app.t.pick(tip.action.confirm ?? "", tip.action.confirmEl), yesID: "confirmTip") {
            Task { await decide("approve") }
        }
    }

    private func decide(_ decision: String) async {
        busy = true
        error = nil
        defer { busy = false }
        do {
            let id = tip.id.addingPercentEncoding(withAllowedCharacters: .urlPathAllowed) ?? tip.id
            let _: SpendingTip = try await app.api.post("/personal/tips/\(id)/\(decision)")
            app.dataChanged()
        } catch let e as APIError {
            error = e.message(app.lang)
        } catch {
            self.error = error.localizedDescription
        }
        await reload()
    }
}
