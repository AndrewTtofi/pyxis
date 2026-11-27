// Smart loans, customer side: cash first, the Bank of Cyprus options, the grade in one sentence,
// a short consent screen, the bank's answer and "Accept". Mirrors web/components/loans/loan-flow.tsx.
// Plain words and big buttons; APR and total interest sit behind "Details". CC BY-SA 4.0.
import SwiftUI

struct LoansView: View {
    @Environment(AppModel.self) private var app
    let workspace: String

    @State private var request: LoanRequest?
    @State private var appId: Int?
    @State private var applications: [LoanApplication] = []
    @State private var what = ""
    @State private var amount = ""
    @State private var formError: String?

    var body: some View {
        Page(title: app.t("loans.title"), subtitle: app.t(workspace == "personal" ? "loans.subtitle.personal" : "loans.subtitle.business")) {
            if let appId {
                ApplicationStatusCard(id: appId, workspace: workspace) { Task { await loadList() } }
                    .id(appId)
                anotherButton
            } else if let request, request.amountCents > 0 {
                QuoteFlow(workspace: workspace, request: request) { sent in
                    appId = sent.id
                    Task { await loadList() }
                }
                .id(request)
                anotherButton
            } else {
                form
            }
            applicationsList
        }
        .task {
            if let r = app.loanRequest {
                app.loanRequest = nil
                if let id = r.applicationId { appId = id } else if r.amountCents > 0 { request = r }
            }
            await loadList()
        }
    }

    private func loadList() async {
        if let list = try? await app.api.get("/loans/applications?workspace=\(workspace)", as: LoanApplications.self) {
            applications = list.applications
        }
    }

    private var anotherButton: some View {
        Button(app.t("loans.form.another")) {
            appId = nil
            request = nil
        }
        .buttonStyle(SecondaryButtonStyle())
        .accessibilityIdentifier("loansAnother")
    }

    private var form: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(app.t("loans.form.title")).font(.title3.weight(.bold)).foregroundStyle(Color.ink)
            TextField(app.t(workspace == "personal" ? "loans.form.whatPlaceholder.personal" : "loans.form.whatPlaceholder.business"), text: $what)
                .textFieldStyle(.roundedBorder)
                .accessibilityLabel(app.t("loans.form.what"))
                .accessibilityIdentifier("loanWhat")
            TextField(app.t("loans.form.amount"), text: $amount)
                .keyboardType(.decimalPad)
                .textFieldStyle(.roundedBorder)
                .accessibilityLabel(app.t("loans.form.amount"))
                .accessibilityIdentifier("loanAmount")
            if let formError { StatusNote(text: formError, error: true) }
            Button {
                let name = what.trimmingCharacters(in: .whitespaces)
                guard !name.isEmpty, let cents = Fmt.parseEuros(amount), cents > 0 else {
                    formError = app.t("loans.form.bad")
                    return
                }
                formError = nil
                request = LoanRequest(purpose: name, amountCents: cents)
            } label: {
                Text(app.t("loans.form.submit")).frame(maxWidth: .infinity)
            }
            .buttonStyle(PrimaryButtonStyle())
            .accessibilityIdentifier("loanCheck")
        }
        .pyxisCard()
    }

    @ViewBuilder private var applicationsList: some View {
        if !applications.isEmpty {
            VStack(alignment: .leading, spacing: 8) {
                Text(app.t("loans.list.title")).font(.headline).foregroundStyle(Color.ink).accessibilityAddTraits(.isHeader)
                ForEach(applications) { a in
                    Button {
                        request = nil
                        appId = a.id
                    } label: {
                        HStack(spacing: 10) {
                            GradeBadge(grade: a.riskGrade, size: 32)
                            VStack(alignment: .leading, spacing: 2) {
                                Text("\(a.purpose) · \(app.money(a.amountCents))").font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                                Text(app.t.pick(a.statusEn, a.statusEl)).font(.footnote).foregroundStyle(Color.mutedInk)
                                    .multilineTextAlignment(.leading)
                            }
                            Spacer(minLength: 0)
                            Image(systemName: "chevron.right").foregroundStyle(Color.mutedInk).accessibilityHidden(true)
                        }
                        .frame(minHeight: Metrics.minTap)
                    }
                    .buttonStyle(.plain)
                    .pyxisCard(padding: 12)
                }
            }
        }
    }
}

struct GradeBadge: View {
    @Environment(AppModel.self) private var app
    let grade: String
    var size: CGFloat = 60

    var body: some View {
        let (fill, text): (Color, Color) = switch grade {
        case "A": (.verdigrisDeep, .white)
        case "B": (.verdigris, .white)
        case "C": (.carob, .ink)
        case "D": (.shortfallSoft, .shortfall)
        default: (.shortfall, .white)
        }
        Text(grade)
            .font(.system(size: size * 0.48, weight: .bold, design: .rounded))
            .foregroundStyle(text)
            .frame(width: size, height: size)
            .background(fill, in: Circle())
            .accessibilityLabel(app.t("loans.grade", grade))
    }
}

// MARK: - Quote

private struct QuoteFlow: View {
    @Environment(AppModel.self) private var app
    let workspace: String
    let request: LoanRequest
    let onSent: (LoanApplication) -> Void

    @State private var quote: LoanQuote?
    @State private var chosen: String?
    @State private var error: String?
    @State private var spread = false
    @State private var keptCash = false
    @State private var showConsent = false
    @State private var sending = false

    var body: some View {
        Group {
            if let quote {
                content(quote)
            } else if let error {
                StatusNote(text: error, error: true)
            } else {
                ProgressView().frame(maxWidth: .infinity, minHeight: 200)
            }
        }
        .task { await load() }
        .sheet(isPresented: $showConsent) {
            if let quote { consent(quote) }
        }
    }

    private func load() async {
        do {
            let q: LoanQuote = try await app.api.post("/loans/quote", LoanQuoteRequest(
                workspace: workspace, purpose: request.purpose, amountCents: request.amountCents, merchant: request.merchant))
            quote = q
            chosen = q.recommendedOptionId
        } catch {
            self.error = (error as? APIError)?.message(app.lang) ?? error.localizedDescription
        }
    }

    @ViewBuilder private func content(_ q: LoanQuote) -> some View {
        let a = q.affordability
        let option = q.options.first { $0.id == chosen } ?? q.options[0]
        let showOptions = a.recommend != "cash" || spread

        VStack(alignment: .leading, spacing: 10) {
            step(1, app.t("loans.step.cash"))
            Text("\(q.purpose) · \(app.money(q.amountCents))").font(.subheadline).foregroundStyle(Color.mutedInk)
            Text(app.t.pick(a.headlineEn, a.headlineEl))
                .font(.title2.weight(.bold)).foregroundStyle(Color.ink)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityIdentifier("loanCashHeadline")
            Text(app.t.pick(a.detailEn, a.detailEl)).font(.body).foregroundStyle(Color.ink)
                .fixedSize(horizontal: false, vertical: true)
            if !a.freeFixes.isEmpty {
                Text(app.t("loans.fixes.title")).font(.headline).foregroundStyle(Color.ink).padding(.top, 4)
                ForEach(a.freeFixes) { f in
                    Button {
                        app.navigate(href: f.href)
                    } label: {
                        HStack {
                            Text(app.t.pick(f.titleEn, f.titleEl)).multilineTextAlignment(.leading)
                            Spacer(minLength: 8)
                            Image(systemName: "chevron.right").accessibilityHidden(true)
                        }
                        .font(.body).foregroundStyle(Color.ink)
                        .frame(minHeight: Metrics.minTap)
                    }
                    .buttonStyle(.plain)
                    .pyxisCard(padding: 10)
                }
            }
            if a.recommend == "cash" && !spread {
                Button(app.t("loans.cash.keep")) { keptCash = true }
                    .buttonStyle(PrimaryButtonStyle())
                    .disabled(keptCash)
                Button(app.t("loans.cash.spread")) { spread = true }
                    .buttonStyle(SecondaryButtonStyle())
                    .accessibilityIdentifier("loanSpread")
                if keptCash { StatusNote(text: app.t("loans.cash.kept")) }
            }
        }
        .pyxisCard(fill: a.cashVerdict == "yes" ? .accentSoft : a.cashVerdict == "tight" ? .carobSoft : .shortfallSoft, stroke: .clear)

        if showOptions {
            VStack(alignment: .leading, spacing: 10) {
                step(2, app.t("loans.step.options"))
                ForEach(q.options) { o in
                    optionCard(o, selected: o.id == option.id, recommended: o.id == q.recommendedOptionId)
                }
            }

            VStack(alignment: .leading, spacing: 12) {
                step(3, app.t("loans.step.risk"))
                RiskSummaryView(risk: option.risk, summary: app.t.pick(option.summaryEn, option.summaryEl))
                if option.risk.submittable {
                    Button {
                        showConsent = true
                    } label: {
                        Label(app.t("loans.send"), systemImage: "paperplane.fill").frame(maxWidth: .infinity)
                    }
                    .buttonStyle(PrimaryButtonStyle(fill: .ink))
                    .accessibilityIdentifier("loanSend")
                } else {
                    VStack(alignment: .leading, spacing: 6) {
                        Text(app.t("loans.e.title")).font(.headline).foregroundStyle(Color.ink)
                        Text(app.t("loans.e.body")).font(.body).foregroundStyle(Color.ink)
                        ForEach(Array((app.lang == .el ? option.risk.improveEl : option.risk.improveEn).enumerated()), id: \.offset) { _, x in
                            Label(x, systemImage: "circle.fill").labelStyle(BulletLabel()).font(.body).foregroundStyle(Color.ink)
                        }
                    }
                    .pyxisCard(fill: .shortfallSoft, stroke: .clear)
                }
            }
            .pyxisCard()
        }
    }

    private func step(_ n: Int, _ title: String) -> some View {
        HStack(spacing: 10) {
            Text("\(n)").font(.headline).foregroundStyle(Color.ink)
                .frame(width: 30, height: 30).background(Color.limestoneDeep, in: Circle())
                .accessibilityHidden(true)
            Text(title).font(.title3.weight(.bold)).foregroundStyle(Color.ink).accessibilityAddTraits(.isHeader)
        }
    }

    private func optionCard(_ o: LoanOption, selected: Bool, recommended: Bool) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Button {
                chosen = o.id
            } label: {
                HStack(alignment: .top, spacing: 12) {
                    GradeBadge(grade: o.risk.grade, size: 36)
                    VStack(alignment: .leading, spacing: 4) {
                        Text("\(app.t("loans.kind.\(o.kind)")) · \(app.t("loans.kind.term", String(o.termMonths)))")
                            .font(.headline).foregroundStyle(Color.ink).multilineTextAlignment(.leading)
                        if recommended { Pill(text: app.t("loans.option.recommended")) }
                        Text(app.t.pick(o.summaryEn, o.summaryEl)).font(.body).foregroundStyle(Color.ink)
                            .multilineTextAlignment(.leading).fixedSize(horizontal: false, vertical: true)
                    }
                    Spacer(minLength: 0)
                    Image(systemName: selected ? "checkmark.circle.fill" : "circle")
                        .font(.title2).foregroundStyle(selected ? Color.verdigrisDeep : Color.hairline)
                        .accessibilityHidden(true)
                }
            }
            .buttonStyle(.plain)
            .accessibilityAddTraits(selected ? [.isSelected] : [])
            .accessibilityIdentifier("loanOption.\(o.id)")
            DisclosureGroup(app.t("loans.option.details")) {
                VStack(spacing: 6) {
                    KeyValueRow(label: app.t("loans.option.product"), value: app.t.pick(o.productEn, o.productEl))
                    KeyValueRow(label: app.t("loans.option.apr"), value: aprText(o.apr))
                    KeyValueRow(label: app.t("loans.option.interest"), value: app.money(o.totalInterestCents))
                    KeyValueRow(label: app.t("loans.option.total"), value: app.money(o.totalRepayableCents))
                    KeyValueRow(label: app.t("loans.option.first"), value: app.date(o.firstPayment, .long))
                    if let low = o.lowestCents {
                        KeyValueRow(label: app.t("loans.option.lowest"), value: app.money(low), valueColor: low < 0 ? .shortfall : .ink)
                    }
                    if let free = o.freeMonthlyAfterCents {
                        KeyValueRow(label: app.t("loans.option.free"), value: app.money(free), valueColor: free < 0 ? .shortfall : .ink)
                    }
                }
                .padding(.top, 6)
            }
            .font(.subheadline.weight(.semibold))
            .tint(.verdigrisDeep)
        }
        .pyxisCard(stroke: selected ? .verdigris : .hairline, lineWidth: selected ? 2 : 1)
    }

    private func aprText(_ apr: Double) -> String {
        let s = String(format: "%.1f%%", apr * 100)
        return app.lang == .el ? s.replacingOccurrences(of: ".", with: ",") : s
    }

    private func consent(_ q: LoanQuote) -> some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    Text(app.t("loans.consent.title")).font(.title2.weight(.bold)).foregroundStyle(Color.ink)
                        .accessibilityAddTraits(.isHeader)
                    Text(app.t("loans.consent.body")).font(.body).foregroundStyle(Color.ink)
                    ForEach(app.lang == .el ? q.shared.el : q.shared.en, id: \.self) { x in
                        Label(x, systemImage: "checkmark").font(.body).foregroundStyle(Color.ink)
                    }
                    Text(app.t.pick(q.shared.notSharedEn, q.shared.notSharedEl))
                        .font(.body.weight(.medium)).foregroundStyle(Color.ink)
                        .padding(12).frame(maxWidth: .infinity, alignment: .leading)
                        .background(Color.limestoneDeep, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                    Button {
                        Task { await send(q) }
                    } label: {
                        HStack {
                            if sending { ProgressView().tint(.white) }
                            Text(sending ? app.t("loans.consent.sending") : app.t("loans.consent.yes"))
                        }
                        .frame(maxWidth: .infinity)
                    }
                    .buttonStyle(PrimaryButtonStyle(fill: .ink))
                    .disabled(sending)
                    .accessibilityIdentifier("loanConsentYes")
                    Button(app.t("loans.consent.no")) { showConsent = false }
                        .buttonStyle(SecondaryButtonStyle())
                        .frame(maxWidth: .infinity)
                    if let error { StatusNote(text: error, error: true) }
                }
                .padding(Metrics.gutter)
            }
            .background(Color.limestone)
        }
        .presentationDetents([.large])
    }

    private func send(_ q: LoanQuote) async {
        sending = true
        defer { sending = false }
        do {
            let a: LoanApplication = try await app.api.post("/loans/applications", LoanApplyRequest(
                workspace: workspace, quoteId: q.id, optionId: chosen ?? q.recommendedOptionId, consent: true, lang: app.lang.rawValue))
            showConsent = false
            app.dataChanged()
            onSent(a)
        } catch {
            self.error = (error as? APIError)?.message(app.lang) ?? error.localizedDescription
        }
    }
}

struct RiskSummaryView: View {
    @Environment(AppModel.self) private var app
    let risk: LoanRisk
    var summary: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .top, spacing: 14) {
                GradeBadge(grade: risk.grade)
                VStack(alignment: .leading, spacing: 4) {
                    Text(app.t.pick(risk.headlineEn, risk.headlineEl)).font(.headline).foregroundStyle(Color.ink)
                        .fixedSize(horizontal: false, vertical: true)
                        .accessibilityIdentifier("loanRiskHeadline")
                    if let summary { Text(summary).font(.body).foregroundStyle(Color.ink).fixedSize(horizontal: false, vertical: true) }
                    Text(app.t("loans.grade.scale")).font(.footnote).foregroundStyle(Color.mutedInk)
                }
            }
            DisclosureGroup(app.t("loans.grade.why")) {
                VStack(alignment: .leading, spacing: 10) {
                    ForEach(risk.factors) { f in
                        HStack(alignment: .firstTextBaseline, spacing: 8) {
                            Circle().fill(dot(f.status)).frame(width: 9, height: 9).accessibilityHidden(true)
                            VStack(alignment: .leading, spacing: 2) {
                                Text("\(app.t.pick(f.labelEn, f.labelEl)) (\(app.t("loans.status.\(f.status)")))").font(.subheadline.weight(.semibold))
                                Text(app.t.pick(f.reasonEn, f.reasonEl)).font(.subheadline)
                                    .fixedSize(horizontal: false, vertical: true)
                            }
                            .foregroundStyle(Color.ink)
                        }
                        .accessibilityElement(children: .combine)
                    }
                }
                .padding(.top, 6)
            }
            .font(.subheadline.weight(.semibold))
            .tint(.verdigrisDeep)
        }
    }

    private func dot(_ s: String) -> Color {
        switch s {
        case "good": .verdigris
        case "ok": .sea
        case "weak": .carob
        default: .shortfall
        }
    }
}

// MARK: - Application status

private struct ApplicationStatusCard: View {
    @Environment(AppModel.self) private var app
    let id: Int
    let workspace: String
    let onChange: () -> Void

    @State private var application: LoanApplication?
    @State private var error: String?
    @State private var confirmAccept = false
    @State private var accepting = false

    var body: some View {
        Group {
            if let a = application { card(a) } else if let error { StatusNote(text: error, error: true) } else { ProgressView().frame(maxWidth: .infinity, minHeight: 160) }
        }
        .task {
            // Poll while the bank decides (the demo bank answers within a few seconds).
            while !Task.isCancelled {
                await load()
                guard application?.waiting ?? true else { break }
                try? await Task.sleep(for: .seconds(2))
            }
        }
    }

    private func load() async {
        do {
            let before = application?.status
            application = try await app.api.get("/loans/applications/\(id)")
            if before != nil && before != application?.status { onChange() }
        } catch {
            self.error = (error as? APIError)?.message(app.lang) ?? error.localizedDescription
        }
    }

    private func card(_ a: LoanApplication) -> some View {
        let d = a.decision
        let head: String = a.waiting ? app.t("loans.app.sent")
            : a.status == "accepted" ? app.t("loans.app.accepted")
            : d?.decision == "preapproved" ? app.t("loans.app.yes")
            : d?.decision == "conditional" ? app.t("loans.app.conditional") : app.t("loans.app.no")
        return VStack(alignment: .leading, spacing: 10) {
            Text("\(app.t("loans.app.ref", a.ref)) · \(a.purpose) · \(app.money(a.amountCents))").font(.subheadline).foregroundStyle(Color.mutedInk)
            Text(head).font(.title2.weight(.bold)).foregroundStyle(Color.ink)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityIdentifier("loanStatusHeadline")
            if a.waiting {
                HStack(spacing: 8) {
                    ProgressView()
                    Text(app.t(a.status == "in_review" ? "loans.app.review" : "loans.app.waiting")).font(.body).foregroundStyle(Color.ink)
                }
            }
            if let d, d.decision != "declined" {
                Text(app.t("loans.app.offer", app.money(d.amountCents), app.money(d.monthlyCents), String(d.termMonths)))
                    .font(.title3.weight(.semibold)).foregroundStyle(Color.ink).monospacedDigit()
                if a.status != "accepted" { Text(app.t("loans.app.until", app.date(d.expiresAt, .long))).font(.body).foregroundStyle(Color.ink) }
            }
            if let d, !(app.lang == .el ? d.conditionsEl : d.conditions).isEmpty {
                Text(app.t("loans.app.conditions")).font(.headline).foregroundStyle(Color.ink)
                ForEach(app.lang == .el ? d.conditionsEl : d.conditions, id: \.self) { c in
                    Label(c, systemImage: "circle.fill").labelStyle(BulletLabel()).font(.body).foregroundStyle(Color.ink)
                }
            }
            if let d, d.decision == "declined", !d.reason.isEmpty {
                Text("\(app.t("loans.app.reason")): \(app.t.pick(d.reason, d.reasonEl))").font(.body).foregroundStyle(Color.ink)
            }
            if a.canAccept {
                Button {
                    confirmAccept = true
                } label: {
                    HStack {
                        if accepting { ProgressView().tint(.white) }
                        Text(accepting ? app.t("loans.app.accepting") : app.t("loans.app.accept"))
                    }
                    .frame(maxWidth: .infinity)
                }
                .buttonStyle(PrimaryButtonStyle(fill: .ink))
                .disabled(accepting)
                .accessibilityIdentifier("loanAccept")
                .confirmationDialog(acceptQuestion(d), isPresented: $confirmAccept, titleVisibility: .visible) {
                    Button(app.t("loans.app.acceptYes")) { Task { await accept() } }
                        .accessibilityIdentifier("loanAcceptYes")
                    Button(app.t("loans.consent.no"), role: .cancel) {}
                }
            }
            if a.status == "accepted" {
                Button(app.t(workspace == "personal" ? "loans.app.seePersonal" : "loans.app.seePlan")) {
                    app.navigate(href: workspace == "personal" ? "/personal" : "/cashflow")
                }
                .buttonStyle(PrimaryButtonStyle())
            }
            Link(destination: app.api.url("\(a.packUrl)?lang=\(app.lang.rawValue)")) {
                Label(app.t("loans.app.pack"), systemImage: "arrow.down.doc").frame(maxWidth: .infinity)
            }
            .buttonStyle(SecondaryButtonStyle())
            if let error { StatusNote(text: error, error: true) }
        }
        .pyxisCard(fill: a.waiting ? .white : d?.decision == "declined" ? .shortfallSoft : .accentSoft, stroke: a.waiting ? .hairline : .clear)
    }

    private func acceptQuestion(_ d: LoanDecision?) -> String {
        guard let d else { return app.t("loans.app.accept") }
        return app.t("loans.app.acceptConfirm", app.money(d.amountCents), app.money(d.monthlyCents))
    }

    private func accept() async {
        accepting = true
        defer { accepting = false }
        do {
            application = try await app.api.post("/loans/applications/\(id)/accept")
            app.dataChanged()
            onChange()
        } catch {
            self.error = (error as? APIError)?.message(app.lang) ?? error.localizedDescription
        }
    }
}
