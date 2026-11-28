// Big goals (GET /personal/goals/big): a home or a car. Set the price, see the deposit and the
// monthly saving, then one main button per card: save every month (BoC standing order) → check
// now → get pre-approved (smart loan, kind mortgage/car, into the BoC queue). CC BY-SA 4.0.
import SwiftUI

struct BigGoalsView: View {
    @Environment(AppModel.self) private var app
    var body: some View {
        Page(title: app.t("goals.title"), subtitle: app.t("goals.subtitle")) {
            Loaded({ try await $0.get("/personal/goals/big", as: BigGoals.self) }) { d, reload in
                BigGoalsContent(d: d, reload: reload)
            }
        }
    }
}

private struct BigGoalsContent: View {
    @Environment(AppModel.self) private var app
    let d: BigGoals
    let reload: () async -> Void
    @State private var picked: GoalTemplate?
    @State private var preapprove: BigGoal?

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            ForEach(d.goals) { g in GoalCardView(g: g, onPreapprove: { preapprove = g }, reload: reload) }
            let have = Set(d.goals.map(\.big.template))
            let free = d.big.filter { !have.contains($0.key) }
            if !free.isEmpty {
                SectionHeader(title: app.t("goals.pick"))
                ForEach(free) { x in
                    Button { picked = x } label: {
                        HStack(alignment: .top, spacing: 14) {
                            Image(systemName: x.key == "home" ? "house.fill" : "car.fill")
                                .font(.title2).foregroundStyle(Color.verdigrisDeep).frame(width: 44, height: 44)
                                .background(Color.accentSoft, in: RoundedRectangle(cornerRadius: 12))
                                .accessibilityHidden(true)
                            VStack(alignment: .leading, spacing: 4) {
                                Text(app.t.pick(x.nameEn, x.nameEl)).font(.title3.weight(.semibold)).foregroundStyle(Color.ink)
                                Text(app.t.pick(x.hintEn, x.hintEl)).font(.subheadline).foregroundStyle(Color.ink)
                                    .multilineTextAlignment(.leading)
                            }
                            Spacer(minLength: 0)
                        }
                        .pyxisCard()
                    }
                    .buttonStyle(.plain)
                    .accessibilityIdentifier("template.\(x.key)")
                }
            }
        }
        .sheet(item: $picked) { x in NewBigGoalSheet(tpl: x) { await reload() }.environment(app) }
        .sheet(item: $preapprove) { g in PreapprovalSheet(g: g) { await reload() }.environment(app) }
    }
}

private struct GoalCardView: View {
    @Environment(AppModel.self) private var app
    let g: BigGoal
    let onPreapprove: () -> Void
    let reload: () async -> Void
    @State private var busy = false
    @State private var open = false
    @State private var error: String?

    var body: some View {
        let r = g.readiness
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Label(app.t.pick(g.name, g.nameEl), systemImage: g.big.template == "home" ? "house.fill" : "car.fill")
                    .font(.title3.weight(.bold)).foregroundStyle(Color.ink)
                Spacer()
                Pill(text: app.t("goals.score", String(r.score)), fill: r.ready ? .verdigris : .accentSoft, foreground: r.ready ? .white : .verdigrisDeep)
            }
            ProgressView(value: Double(g.savedCents), total: Double(max(g.targetCents, 1)))
                .tint(r.fits ? Color.verdigris : Color.carob)
                .accessibilityLabel(app.t.pick(r.progressEn, r.progressEl))
            Text(app.t.pick(r.progressEn, r.progressEl)).font(.footnote).foregroundStyle(Color.mutedInk)
            Text(app.t.pick(r.sentenceEn, r.sentenceEl)).font(.title3).foregroundStyle(Color.ink)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityIdentifier("goalSentence")
            main(r)
            if let error { Text(error).font(.footnote).foregroundStyle(Color.shortfall) }
            GoalPathLink(goalId: g.id)
            DisclosureGroup(app.t("goals.details"), isExpanded: $open) {
                VStack(alignment: .leading, spacing: 8) {
                    Text(app.t("goals.loan", app.money(r.loan.amountCents), String(r.loan.termMonths / 12), app.money(r.loan.monthlyCents)))
                        .font(.subheadline)
                    ForEach(r.factors) { f in
                        VStack(alignment: .leading, spacing: 2) {
                            Text("\(app.t.pick(f.labelEn, f.labelEl)): \(app.t.pick(f.valueEn, f.valueEl))").font(.subheadline.weight(.semibold))
                            Text(app.t.pick(f.reasonEn, f.reasonEl)).font(.footnote).foregroundStyle(Color.mutedInk)
                        }
                    }
                    Text(app.t.pick(r.loan.labelEn, r.loan.labelEl)).font(.caption).foregroundStyle(Color.mutedInk)
                    GuideStepsView(title: app.t("goals.steps"), steps: r.steps)
                }
                .padding(.top, 6)
            }
            .tint(Color.verdigrisDeep)
        }
        .pyxisCard()
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("bigGoal.\(g.big.template)")
    }

    @ViewBuilder
    private func main(_ r: Readiness) -> some View {
        if g.standingOrder == nil {
            Button { Task { await act { let _: JSONValue = try await app.api.post("/personal/goals/\(g.id)/standing-order", StandingOrderBody(amountCents: g.big.monthlyCents)) } } } label: {
                Text(app.t("goals.save", app.money(g.big.monthlyCents))).frame(maxWidth: .infinity)
            }
            .buttonStyle(PrimaryButtonStyle()).disabled(busy)
            .accessibilityIdentifier("goalSave")
        } else if let a = r.application {
            Label(app.t("goals.applied", app.t.pick(a.statusEn, a.statusEl)), systemImage: "building.columns")
                .font(.body.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                .accessibilityIdentifier("goalApplied")
        } else {
            VStack(spacing: 8) {
                Button { onPreapprove() } label: {
                    Text(app.t(r.kind == "mortgage" ? "goals.preapprove.mortgage" : "goals.preapprove.car")).frame(maxWidth: .infinity)
                }
                .buttonStyle(r.ready ? AnyButtonStyle(PrimaryButtonStyle()) : AnyButtonStyle(SecondaryButtonStyle(tint: .verdigrisDeep)))
                .accessibilityIdentifier("goalPreapprove")
                if !r.ready {
                    Button { Task { await act { let _: JSONValue = try await app.api.post("/personal/goals/\(g.id)/check") } } } label: {
                        Text(app.t("goals.check")).frame(maxWidth: .infinity)
                    }
                    .buttonStyle(PrimaryButtonStyle()).disabled(busy)
                    .accessibilityIdentifier("goalCheck")
                }
            }
        }
    }

    private func act(_ work: () async throws -> Void) async {
        busy = true
        defer { busy = false }
        do {
            try await work()
            app.dataChanged()
            await reload()
        } catch {
            self.error = (error as? APIError)?.message(app.lang) ?? error.localizedDescription
        }
    }
}

/// Type-erased button style so one button can switch between primary and secondary.
struct AnyButtonStyle: ButtonStyle {
    private let make: (Configuration) -> AnyView
    init<S: ButtonStyle>(_ style: S) { make = { AnyView(style.makeBody(configuration: $0)) } }
    func makeBody(configuration: Configuration) -> some View { make(configuration) }
}

private struct NewBigGoalSheet: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dismiss) private var dismiss
    let tpl: GoalTemplate
    let done: () async -> Void
    @State private var price = ""
    @State private var place = ""
    @State private var busy = false
    @State private var error: String?

    var body: some View {
        let cents = (Int(price.filter(\.isNumber)) ?? 0) * 100
        let deposit = Int((Double(cents) * Double(tpl.depositPct) / 100 / 10_000).rounded(.up)) * 10_000
        NavigationStack {
            Form {
                Section {
                    TextField(app.t("goals.price"), text: $price).keyboardType(.numberPad)
                        .frame(minHeight: Metrics.minTap).accessibilityIdentifier("goalPrice")
                    if tpl.key == "home" {
                        TextField(app.t("goals.place"), text: $place).frame(minHeight: Metrics.minTap)
                    }
                } header: { Text(app.t("goals.price")) }
                if cents > 0 {
                    Section {
                        Text(app.t("goals.previewShort", app.money(deposit), app.money(tpl.example.monthlyCents)))
                            .font(.body.weight(.semibold))
                    }
                }
                Section {
                    Button { Task { await save(cents) } } label: {
                        if busy { ProgressView() } else { Text(app.t("goals.set")).frame(maxWidth: .infinity) }
                    }
                    .buttonStyle(PrimaryButtonStyle()).disabled(busy || cents < 100_000)
                    .accessibilityIdentifier("goalSet")
                    if let error { Text(error).font(.footnote).foregroundStyle(Color.shortfall) }
                }
            }
            .navigationTitle(app.t.pick(tpl.nameEn, tpl.nameEl))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button(app.t("goals.cancel")) { dismiss() } } }
            .onAppear {
                price = String(tpl.priceCents / 100)
                place = tpl.place
            }
        }
    }

    private func save(_ cents: Int) async {
        busy = true
        defer { busy = false }
        do {
            let _: JSONValue = try await app.api.post("/personal/goals/big", BigGoalBody(template: tpl.key, priceCents: cents, place: place))
            app.dataChanged()
            await done()
            dismiss()
        } catch {
            self.error = (error as? APIError)?.message(app.lang) ?? error.localizedDescription
        }
    }
}

/// Pre-approval for the mortgage or car loan: options, the grade in one sentence, consent, send.
private struct PreapprovalSheet: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dismiss) private var dismiss
    let g: BigGoal
    let done: () async -> Void
    @State private var q: KindQuote?
    @State private var chosen = ""
    @State private var sent: AppliedOut?
    @State private var busy = false
    @State private var error: String?

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    if let sent {
                        Label(app.t.pick(sent.statusEn, sent.statusEl), systemImage: "checkmark.seal.fill")
                            .font(.title3.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                            .accessibilityIdentifier("preapprovalSent")
                    } else if let q {
                        ForEach(q.options) { o in
                            Button { chosen = o.id } label: {
                                VStack(alignment: .leading, spacing: 4) {
                                    Text(app.t.pick(o.productEn, o.productEl)).font(.body.weight(.semibold)).foregroundStyle(Color.ink)
                                    Text(app.t.pick(o.summaryEn, o.summaryEl)).font(.subheadline).foregroundStyle(Color.ink)
                                        .multilineTextAlignment(.leading)
                                }
                                .frame(maxWidth: .infinity, alignment: .leading)
                                .pyxisCard(fill: o.id == chosen ? .accentSoft : .white, stroke: o.id == chosen ? .verdigris : .hairline)
                            }
                            .buttonStyle(.plain)
                            .accessibilityAddTraits(o.id == chosen ? .isSelected : [])
                        }
                        Text(app.t("checkout.shared")).font(.headline)
                        ForEach(app.lang == .el ? q.shared.el : q.shared.en, id: \.self) { Text("• \($0)").font(.subheadline) }
                        Button { Task { await send(q) } } label: {
                            if busy { ProgressView().tint(.white) } else { Text(app.t("goals.send")).frame(maxWidth: .infinity) }
                        }
                        .buttonStyle(PrimaryButtonStyle()).disabled(busy)
                        .accessibilityIdentifier("preapprovalSend")
                    } else {
                        LoadingCard(text: app.t("checkout.checking"))
                    }
                    if let error { Text(error).font(.footnote).foregroundStyle(Color.shortfall) }
                }
                .padding(Metrics.gutter)
            }
            .navigationTitle(app.t(g.readiness.kind == "mortgage" ? "goals.preapprove.mortgage" : "goals.preapprove.car"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button(app.t("goals.cancel")) { dismiss() } } }
            .task { await load() }
        }
    }

    private func load() async {
        let p = g.readiness.preapproval
        do {
            let out: KindQuote = try await app.api.post("/loans/quote", KindQuoteBody(purpose: app.t.pick(g.name, g.nameEl), amountCents: p.amountCents, kind: p.kind, goalId: p.goalId))
            q = out
            chosen = out.recommendedOptionId
        } catch { self.error = error.localizedDescription }
    }

    private func send(_ q: KindQuote) async {
        busy = true
        defer { busy = false }
        do {
            sent = try await app.api.post("/loans/applications", ApplyBody(quoteId: q.id, optionId: chosen, lang: app.lang.rawValue))
            app.dataChanged()
            await done()
        } catch {
            self.error = (error as? APIError)?.message(app.lang) ?? error.localizedDescription
        }
    }
}

/// Personal overview: "At this pace you're ready for a mortgage pre-approval in 14 months".
struct GoalNudge: View {
    @Environment(AppModel.self) private var app
    @State private var d: BigGoals?
    var body: some View {
        Group {
            if let d {
                NavigationLink(value: Route.bigGoals) {
                    if let g = d.goals.first {
                        PyxisSuggestsRow(text: app.t.pick(g.readiness.sentenceEn, g.readiness.sentenceEl))
                    } else if let h = d.big.first(where: { $0.key == "home" }) {
                        PyxisSuggestsRow(text: app.t("goals.nudge", app.money(h.example.monthlyCents), app.money(h.example.depositCents)))
                    }
                }
                .buttonStyle(.plain)
                .accessibilityIdentifier("goalNudge")
            }
        }
        .task(id: app.dataVersion) { d = try? await app.api.get("/personal/goals/big") }
    }
}
