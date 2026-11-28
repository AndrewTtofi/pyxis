// The Grow tab on Cash flow (web/components/financing/grow.tsx, `compact`): Pyxis's growth plan in one
// sentence, the three steps (each can be left out), the equipment loan in plain words (interest rate and
// total interest behind "More details"), and one button to apply, after "Do this now?". Applying records an
// application for a business banker; nothing is signed and no money moves. GET /financing/growth,
// GET /financing/growth/application, POST /financing/growth/apply. CC BY-SA 4.0.
import SwiftUI

struct GrowPlanTab: View {
    @Environment(AppModel.self) private var app
    @State private var include: [String: Bool] = ["oven": true, "marketplace": true, "suppliers": true]
    @State private var plan: GrowthPlan?
    @State private var application: GrowthApplication?
    @State private var loadError: String?
    @State private var confirming = false
    @State private var sending = false
    @State private var sendError: String?

    private static let levers = ["oven", "marketplace", "suppliers"]
    private static let ovenUpliftPct = 8
    private static let marketplaceMonthCents = 90_000

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            SectionHeader(title: app.t("financing.grow.title"))
            if let plan {
                headline(plan)
                levers(plan)
                loan(plan)
                apply()
                DetailsDisclosure(title: app.t("financing.grow.disclaimerTitle"), identifier: "growDisclaimer") {
                    Text(app.t.pick(plan.disclaimer, plan.disclaimerEl))
                        .font(.footnote).foregroundStyle(Color.mutedInk).fixedSize(horizontal: false, vertical: true)
                }
            } else if let loadError {
                LoadErrorView(message: loadError) { Task { await load() } }
            } else {
                LoadingCard(text: app.t("financing.grow.loading"), height: 200)
            }
        }
        .task(id: "\(include.filter(\.value).keys.sorted())-\(app.dataVersion)") {
            if plan != nil { try? await Task.sleep(for: .milliseconds(250)) }
            guard !Task.isCancelled else { return }
            await load()
        }
        .confirmDecision(isPresented: $confirming, message: app.t("financing.grow.confirm"), yesID: "confirmGrowApply",
                         yes: app.t("financing.grow.confirmYes")) {
            Task { await send() }
        }
    }

    private var chosen: [String] { Self.levers.filter { include[$0] ?? true } }

    private func load() async {
        let q = Self.levers.map { "include_\($0)=\(include[$0] ?? true)" }.joined(separator: "&")
        do {
            async let p: GrowthPlan = app.api.get(
                "/financing/growth?oven_uplift_pct=\(Self.ovenUpliftPct)&marketplace_month_cents=\(Self.marketplaceMonthCents)&\(q)")
            async let a: GrowthApplication? = try? app.api.get("/financing/growth/application", as: GrowthApplication?.self)
            plan = try await p
            application = await a ?? nil
            loadError = nil
        } catch is CancellationError {
        } catch {
            if plan == nil { loadError = error.localizedDescription }
        }
    }

    private func send() async {
        sending = true
        sendError = nil
        defer { sending = false }
        do {
            application = try await app.api.post(
                "/financing/growth/apply",
                GrowthApplyRequest(levers: chosen, ovenUpliftPct: Self.ovenUpliftPct, marketplaceMonthCents: Self.marketplaceMonthCents))
            app.dataChanged()  // the overview's "Now grow" and the 12-month chart follow
        } catch let e as APIError {
            sendError = e.message(app.lang)
        } catch {
            sendError = error.localizedDescription
        }
    }

    // MARK: Parts

    private func headline(_ plan: GrowthPlan) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(app.t.pick(plan.headline, plan.headlineEl))
                .font(.title3.weight(.bold))
                .foregroundStyle(.white)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityIdentifier("growHeadline")
            let s = plan.summary
            VStack(spacing: 6) {
                row(app.t("financing.grow.kpi.gain"), app.money(s.gainYearCents))
                row(app.t("financing.grow.kpi.repay"), s.repaymentsYearCents > 0 ? app.money(-s.repaymentsYearCents) : app.t("financing.grow.kpi.noLoan"))
                row(app.t("financing.grow.kpi.net"), app.money(s.netYearCents, sign: true))
                if let m = s.paybackMonths {
                    row(app.t("financing.grow.kpi.payback"), app.t("financing.grow.kpi.months", String(m)))
                }
            }
        }
        .padding(16)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.ink, in: RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous))
    }

    private func row(_ label: String, _ value: String) -> some View {
        HStack(alignment: .firstTextBaseline) {
            Text(label).foregroundStyle(.white.opacity(0.85))
            Spacer(minLength: 8)
            Text(value).fontWeight(.semibold).monospacedDigit().foregroundStyle(.white)
        }
        .font(.subheadline)
        .accessibilityElement(children: .combine)
    }

    private func levers(_ plan: GrowthPlan) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(app.t("financing.grow.levers")).font(.headline).foregroundStyle(Color.ink).accessibilityAddTraits(.isHeader)
            ForEach(plan.levers.filter { Self.levers.contains($0.id) }) { l in
                let on = include[l.id] ?? true
                VStack(alignment: .leading, spacing: 8) {
                    Text(app.t.pick(l.title, l.titleEl)).font(.headline).foregroundStyle(Color.ink)
                        .fixedSize(horizontal: false, vertical: true)
                    if l.gainYearCents > 0 {
                        Text(app.t("financing.grow.leverGain", app.money(l.gainYearCents)))
                            .font(.body.weight(.semibold)).foregroundStyle(on ? Color.verdigrisDeep : Color.mutedInk)
                    }
                    Toggle(isOn: Binding(get: { on }, set: { include[l.id] = $0 })) {
                        Text(app.t("financing.grow.include")).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                    }
                    .tint(.verdigrisDeep)
                    .frame(minHeight: Metrics.minTap)
                    .accessibilityIdentifier("growLever.\(l.id)")
                    DetailsDisclosure(identifier: "growLeverDetails.\(l.id)") {
                        VStack(alignment: .leading, spacing: 6) {
                            Text(app.t.pick(l.detail, l.detailEl))
                            Text(app.t.pick(l.product, l.productEl)).foregroundStyle(Color.carobDeep)
                        }
                        .font(.subheadline)
                        .foregroundStyle(Color.ink)
                        .fixedSize(horizontal: false, vertical: true)
                    }
                }
                .pyxisCard(padding: 14, stroke: on ? .verdigris : .hairline)
                .accessibilityElement(children: .contain)
            }
        }
    }

    private func loan(_ plan: GrowthPlan) -> some View {
        let l = plan.loan
        return VStack(alignment: .leading, spacing: 8) {
            Text(app.t("financing.grow.loan")).font(.headline).foregroundStyle(Color.ink)
            if l.amountCents > 0 {
                Text(app.t("financing.grow.loanPlain", app.money(l.amountCents), app.money(l.monthlyCents), String(l.termMonths)))
                    .font(.body).foregroundStyle(Color.ink).fixedSize(horizontal: false, vertical: true)
                    .accessibilityIdentifier("growLoan")
                DetailsDisclosure(identifier: "growLoanDetails") {
                    VStack(spacing: 6) {
                        KeyValueRow(label: app.t("financing.grow.loan.rate"), value: Fmt.number(l.apr * 100, app.lang, fraction: 1) + "%")
                        KeyValueRow(label: app.t("financing.grow.loan.interest"), value: app.money(l.totalInterestCents))
                        if let first = l.firstRepaymentDate {
                            KeyValueRow(label: app.t("financing.grow.loan.first"), value: app.date(first, .long))
                        }
                        Text(app.t.pick(l.product, l.productEl)).font(.footnote).foregroundStyle(Color.mutedInk)
                            .frame(maxWidth: .infinity, alignment: .leading)
                    }
                }
            } else {
                Text(app.t("financing.grow.loanNone")).font(.body).foregroundStyle(Color.ink)
            }
        }
        .pyxisCard()
    }

    @ViewBuilder
    private func apply() -> some View {
        VStack(alignment: .leading, spacing: 10) {
            if let a = application {
                StatusPill(text: app.t("financing.grow.sent"), tone: .good)
                    .accessibilityIdentifier("growSent")
                Text(app.t("financing.grow.sentRef", a.ref)).font(.subheadline).foregroundStyle(Color.ink)
                Text(app.t.pick(a.message, a.messageEl)).font(.subheadline).foregroundStyle(Color.mutedInk)
                    .fixedSize(horizontal: false, vertical: true)
            }
            Button {
                confirming = true
            } label: {
                HStack(spacing: 8) {
                    if sending { ProgressView().tint(.white) }
                    Text(sending ? app.t("financing.grow.sending")
                         : application == nil ? app.t("financing.grow.apply") : app.t("financing.grow.applyAgain"))
                }
                .frame(maxWidth: .infinity)
            }
            .buttonStyle(PrimaryButtonStyle())
            .disabled(sending || chosen.isEmpty)
            .accessibilityHint(app.t("decision.hint"))
            .accessibilityIdentifier("growApply")
            if let sendError { StatusNote(text: app.t("action.failed", sendError), error: true) }
        }
    }
}
