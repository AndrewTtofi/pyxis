// Cash or loan? (GET /funding/compare) and Can I hire? (GET /funding/hire): one decision per screen.
// Pyxis's advice in plain words first, one main button ("Yes, make me a plan" -> POST /funding/accept,
// audited, creates a guided plan), the two options side by side (stacked on a phone), and the details
// (chart with a table alternative, what the kept cash can do) behind a disclosure. CC BY-SA 4.0.
import Charts
import SwiftUI

struct FundingView: View {
    @Environment(AppModel.self) private var app
    @State var hire: Bool = false

    var body: some View {
        Page(title: app.t("funding.title"), subtitle: app.t("funding.subtitle")) {
            Picker(app.t("funding.title"), selection: $hire) {
                Text(app.t("funding.tab.compare")).tag(false)
                Text(app.t("funding.tab.hire")).tag(true)
            }
            .pickerStyle(.segmented)
            .accessibilityIdentifier("fundingTabs")
            if hire {
                HirePlannerView()
            } else {
                Loaded({ try await $0.get("/funding/compare", as: FundingComparison.self) }) { c, _ in
                    FundingCompareContent(c: c)
                }
            }
        }
    }
}

private struct FundingCompareContent: View {
    @Environment(AppModel.self) private var app
    let c: FundingComparison
    @State private var plan: GuidedPlanOut?
    @State private var busy = false
    @State private var error: String?
    @State private var details = false
    @State private var confirming = false

    var body: some View {
        let loan = c.recommendation == "loan"
        VStack(alignment: .leading, spacing: 16) {
            VStack(alignment: .leading, spacing: 10) {
                Label(app.t("funding.pyxis"), systemImage: "sparkles")
                    .font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                Text(app.t.pick(c.headline, c.headlineEl))
                    .font(.title3.weight(.bold)).foregroundStyle(Color.ink)
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityIdentifier("fundingHeadline")
                Text(app.t.pick(c.reason, c.reasonEl)).font(.body).foregroundStyle(Color.ink)
                    .fixedSize(horizontal: false, vertical: true)
                if plan == nil {
                    if loan {
                        ButtonPair {
                            Button { confirming = true } label: {
                                if busy { ProgressView() } else { Text(app.t("funding.accept")).frame(maxWidth: .infinity) }
                            }
                            .buttonStyle(PrimaryButtonStyle())
                            .disabled(busy)
                            .accessibilityHint(app.t("decision.hint"))
                            .accessibilityIdentifier("fundingAccept")
                        } secondary: {
                            Button(app.t("decision.notNow")) {
                                if !app.businessPath.isEmpty { app.businessPath.removeLast() }
                            }
                            .buttonStyle(SecondaryButtonStyle())
                            .accessibilityIdentifier("fundingNotNow")
                        }
                    } else {
                        Button { app.navigate(href: c.purchase.key == "oven" ? "/inventory" : "/afford") } label: {
                            Text(app.t("funding.payCash")).frame(maxWidth: .infinity)
                        }
                        .buttonStyle(PrimaryButtonStyle())
                        .accessibilityIdentifier("fundingPayCash")
                    }
                }
                if let error { Text(error).font(.footnote).foregroundStyle(Color.shortfall) }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .pyxisCard(fill: loan ? .accentSoft : .carobSoft, stroke: loan ? .verdigris : .carob, lineWidth: 2)
            .accessibilityElement(children: .contain)
            .accessibilityIdentifier("fundingAdvice")
            .confirmDecision(isPresented: $confirming, message: app.t.pick(c.headline, c.headlineEl), yesID: "fundingAcceptYes") {
                Task { await accept() }
            }

            if let plan {
                Text(app.t("funding.planReady")).font(.headline).foregroundStyle(Color.verdigrisDeep)
                GuidedPlanView(plan: plan) { self.plan = $0 }
            }

            ViewThatFits(in: .horizontal) {
                HStack(alignment: .top, spacing: 12) { optionCards(loan: loan) }
                VStack(spacing: 12) { optionCards(loan: loan) }
            }

            DisclosureGroup(isExpanded: $details) {
                VStack(alignment: .leading, spacing: 14) {
                    Text("\(app.t("funding.for.you")): \(app.t.pick(c.forYou, c.forYouEl))").font(.body).foregroundStyle(Color.ink)
                        .fixedSize(horizontal: false, vertical: true)
                    Text("\(app.t("funding.for.bank")): \(app.t.pick(c.forBank, c.forBankEl))").font(.body).foregroundStyle(Color.ink)
                        .fixedSize(horizontal: false, vertical: true)
                    if loan && plan == nil {
                        Button { app.navigate(href: c.preApproveHref) } label: {
                            Text(app.t("funding.preapprove")).frame(maxWidth: .infinity)
                        }
                        .buttonStyle(SecondaryButtonStyle(tint: .verdigrisDeep))
                        .accessibilityIdentifier("fundingPreapprove")
                    }
                    FundingChart(points: c.path)
                    Text(app.t("funding.uses")).font(.headline).foregroundStyle(Color.ink)
                    ForEach(c.uses) { u in
                        VStack(alignment: .leading, spacing: 4) {
                            HStack(alignment: .firstTextBaseline) {
                                Text(app.t.pick(u.title, u.titleEl)).font(.body.weight(.semibold))
                                Spacer()
                                if u.valueCents > 0 { Text("+" + Fmt.money(u.valueCents, app.lang)).foregroundStyle(Color.verdigrisDeep) }
                            }
                            Text(app.t.pick(u.detail, u.detailEl)).font(.footnote)
                        }
                        .foregroundStyle(Color.ink)
                        .pyxisCard(padding: 12, stroke: u.best ? .verdigris : .hairline)
                    }
                    KeyValueRow(label: app.t.pick(c.loanTerms.product, c.loanTerms.productEl), value: Fmt.money(c.loanTerms.monthlyCents, app.lang))
                    Text(app.t.pick(c.disclaimer, c.disclaimerEl)).font(.caption).foregroundStyle(Color.mutedInk)
                }
                .padding(.top, 8)
            } label: {
                Text(app.t("funding.details")).font(.headline).foregroundStyle(Color.ink)
                    .frame(maxWidth: .infinity, minHeight: Metrics.minTap, alignment: .leading)
            }
            .accessibilityIdentifier("fundingDetails")
            .pyxisCard()
        }
    }

    @ViewBuilder private func optionCards(loan: Bool) -> some View {
        OptionCard(o: c.cash, c: c, picked: !loan, icon: "banknote")
        OptionCard(o: c.loan, c: c, picked: loan, icon: "building.columns")
    }

    private func accept() async {
        busy = true
        defer { busy = false }
        do {
            let out: FundingAccepted = try await app.api.post("/funding/accept", FundingAcceptBody(purchase: c.purchase.key))
            plan = out.plan
            app.dataChanged()
        } catch {
            self.error = (error as? APIError)?.message(app.lang) ?? error.localizedDescription
        }
    }
}

private struct OptionCard: View {
    @Environment(AppModel.self) private var app
    let o: FundingComparison.Option
    let c: FundingComparison
    let picked: Bool
    let icon: String

    var body: some View {
        let isLoan = o.id == "loan"
        VStack(alignment: .leading, spacing: 10) {
            Label(app.t.pick(o.title, o.titleEl), systemImage: icon)
                .font(.headline).foregroundStyle(Color.ink)
                .fixedSize(horizontal: false, vertical: true)
            if picked {
                Label(app.t("funding.pick"), systemImage: "checkmark")
                    .font(.footnote.weight(.semibold)).foregroundStyle(.white)
                    .padding(.horizontal, 10).padding(.vertical, 4)
                    .background(Color.verdigrisDeep, in: Capsule())
            }
            KeyValueRow(label: app.t("funding.lowest"), value: Fmt.money(o.lowestCents, app.lang),
                        valueColor: o.lowestCents < 0 ? .shortfall : .ink)
            KeyValueRow(label: app.t("funding.yearEnd"), value: Fmt.money(o.yearEndCents, app.lang))
            if isLoan {
                KeyValueRow(label: app.t("funding.monthly"), value: Fmt.money(c.loanTerms.monthlyCents, app.lang))
            }
            if c.hire?.paysForItself == true {
                KeyValueRow(label: app.t("funding.hireFrom"),
                            value: o.hireMonth.map { Fmt.monthLabel($0, app.lang) } ?? app.t("funding.hireNever"))
            }
            ForEach(app.lang == .el ? o.blocksEl : o.blocks, id: \.self) { b in
                Label(b, systemImage: "exclamationmark.circle")
                    .font(.subheadline).foregroundStyle(Color.ink)
                    .fixedSize(horizontal: false, vertical: true)
            }
            if isLoan {
                Text(c.netVsCashCents > 0
                     ? app.t("funding.net", Fmt.money(c.netVsCashCents, app.lang))
                     : app.t("funding.netCash", Fmt.money(-c.netVsCashCents, app.lang)))
                    .font(.subheadline.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .pyxisCard(stroke: picked ? .verdigris : .hairline, lineWidth: 2)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("fundingOption.\(o.id)")
    }
}

/// 12 months of cash with each option, plus the same numbers as a list (VoiceOver reads the list).
private struct FundingChart: View {
    @Environment(AppModel.self) private var app
    let points: [FundingComparison.Point]
    @State private var table = false

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(app.t("funding.chart.title")).font(.headline).foregroundStyle(Color.ink)
            Chart {
                ForEach(points) { p in
                    if let d = Fmt.day(p.date) {
                        LineMark(x: .value("Date", d), y: .value("€", Double(p.cashCents) / 100), series: .value("s", "cash"))
                            .foregroundStyle(Color.carob)
                        LineMark(x: .value("Date", d), y: .value("€", Double(p.loanCents) / 100), series: .value("s", "loan"))
                            .foregroundStyle(Color.verdigrisDeep)
                    }
                }
                RuleMark(y: .value("0", 0)).foregroundStyle(Color.shortfall.opacity(0.6))
            }
            .frame(height: 200)
            .accessibilityHidden(true)
            HStack(spacing: 16) {
                Label(app.t("funding.chart.cash"), systemImage: "line.diagonal").foregroundStyle(Color.carobDeep)
                Label(app.t("funding.chart.loan"), systemImage: "line.diagonal").foregroundStyle(Color.verdigrisDeep)
            }
            .font(.footnote)
            DisclosureGroup(app.t("funding.table"), isExpanded: $table) {
                ForEach(points) { p in
                    KeyValueRow(label: Fmt.date(p.date, app.lang),
                                value: "\(Fmt.money(p.cashCents, app.lang)) · \(Fmt.money(p.loanCents, app.lang))")
                }
            }
            .font(.subheadline)
        }
    }
}

/// Can I hire a baker? Cost with Cyprus employer contributions, what the hire brings, payback.
struct HirePlannerView: View {
    @Environment(AppModel.self) private var app
    @State private var withOven = true

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Picker(app.t("funding.tab.hire"), selection: $withOven) {
                Text(app.t("funding.hire.withOven")).tag(true)
                Text(app.t("funding.hire.withoutOven")).tag(false)
            }
            .pickerStyle(.segmented)
            Loaded({ [withOven] in try await $0.get("/funding/hire?with_oven=\(withOven)", as: HirePlan.self) }) { h, _ in
                content(h)
            }
            .id(withOven)
        }
    }

    @ViewBuilder private func content(_ h: HirePlan) -> some View {
        VStack(alignment: .leading, spacing: 14) {
            VStack(alignment: .leading, spacing: 8) {
                Label(app.t("funding.tab.hire"), systemImage: "person.badge.plus")
                    .font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                Text(app.t.pick(h.headline, h.headlineEl))
                    .font(.title3.weight(.bold)).foregroundStyle(Color.ink)
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityIdentifier("hireHeadline")
                Text(app.t.pick(h.detail, h.detailEl)).font(.body).foregroundStyle(Color.ink)
                    .fixedSize(horizontal: false, vertical: true)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .pyxisCard(fill: h.paysForItself && h.start != nil ? .accentSoft : .carobSoft,
                       stroke: h.paysForItself && h.start != nil ? .verdigris : .carob, lineWidth: 2)
            VStack(spacing: 10) {
                KeyValueRow(label: app.t("funding.hire.cost"), value: Fmt.money(h.cost.monthCents, app.lang))
                KeyValueRow(label: app.t("funding.hire.gain"), value: Fmt.money(h.gainMonthCents, app.lang), valueColor: .verdigrisDeep)
                KeyValueRow(label: app.t("funding.hire.needed"), value: Fmt.money(h.cashNeededCents, app.lang))
                KeyValueRow(label: app.t("funding.hire.payback"),
                            value: h.paybackMonths.map { app.t("funding.hire.paybackValue", String($0), Fmt.monthLabel(h.paybackMonth ?? "", app.lang)) } ?? app.t("funding.hire.never"))
            }
            .pyxisCard()
            if let p = h.product {
                VStack(alignment: .leading, spacing: 6) {
                    Text(app.t("funding.hire.product")).font(.headline)
                    Text(app.t.pick(p.why, p.whyEl)).font(.body)
                    Text("\(app.t.pick(p.product, p.productEl)) · \(Fmt.money(p.amountCents, app.lang))").font(.footnote).foregroundStyle(Color.mutedInk)
                }
                .foregroundStyle(Color.ink)
                .frame(maxWidth: .infinity, alignment: .leading)
                .pyxisCard()
            }
            Button { app.navigate(href: h.payrollHref) } label: { Text(app.t("funding.hire.openPayroll")).frame(maxWidth: .infinity) }
                .buttonStyle(SecondaryButtonStyle())
            if let invite = h.staffInviteHref {
                Button { app.navigate(href: invite) } label: { Text(app.t("funding.hire.invite")).frame(maxWidth: .infinity) }
                    .buttonStyle(SecondaryButtonStyle(tint: .verdigrisDeep))
                    .accessibilityIdentifier("hireInvite")
            }
            DisclosureGroup(app.t("funding.details")) {
                VStack(spacing: 8) {
                    KeyValueRow(label: app.t("funding.hire.salary"), value: Fmt.money(h.cost.salaryMonthCents, app.lang))
                    KeyValueRow(label: app.t("funding.hire.employer"), value: Fmt.money(h.cost.employerMonthCents, app.lang))
                    KeyValueRow(label: app.t("funding.hire.thirteenth"), value: Fmt.money(h.cost.thirteenthCents, app.lang))
                    KeyValueRow(label: app.t("funding.hire.year"), value: Fmt.money(h.cost.yearCents, app.lang))
                    KeyValueRow(label: app.t("funding.hire.yearNet"), value: Fmt.money(h.yearNetCents, app.lang))
                    Text(app.t("funding.hire.payroll", Fmt.money(h.payrollNowCents, app.lang), Fmt.money(h.payrollAfterCents, app.lang)))
                        .font(.subheadline).frame(maxWidth: .infinity, alignment: .leading)
                    Text(app.t.pick(h.disclaimer, h.disclaimerEl)).font(.caption).foregroundStyle(Color.mutedInk)
                }
                .padding(.top, 8)
            }
            .font(.headline)
            .foregroundStyle(Color.ink)
            .pyxisCard()
        }
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("hirePlanner")
    }
}

/// "Pyxis suggests: borrow and keep your cash. You could hire a baker in January." (Inventory's oven, …)
struct FundingNudgeRow: View {
    @Environment(AppModel.self) private var app
    var context = "inventory"
    @State private var n: FundingNudge?
    var body: some View {
        Group {
            if let n, n.show {
                NavigationLink(value: Route.funding) {
                    HStack(alignment: .top, spacing: 10) {
                        Image(systemName: "sparkles").foregroundStyle(Color.verdigrisDeep).accessibilityHidden(true)
                        Text(app.t.pick(n.text, n.textEl)).font(.body).foregroundStyle(Color.ink)
                            .fixedSize(horizontal: false, vertical: true)
                        Spacer(minLength: 0)
                        Image(systemName: "chevron.right").foregroundStyle(Color.mutedInk).accessibilityHidden(true)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .pyxisCard(padding: 14, fill: .accentSoft, stroke: .sea)
                }
                .buttonStyle(.plain)
                .accessibilityIdentifier("fundingNudge")
            }
        }
        .task(id: app.dataVersion) { n = try? await app.api.get("/funding/nudge?context=\(context)") }
    }
}
