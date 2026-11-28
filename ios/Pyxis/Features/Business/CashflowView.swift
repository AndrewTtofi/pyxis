// Cash flow (web /cashflow): the headline and totals on top, then tabs like the web's
// (web/components/cashflow/cashflow-tabs.tsx): Plan (the bridge offer and Pyxis's steps), Grow (the growth plan,
// apply after "Do this now?"), Expected payments (every payment, 10 per page, week by week, and the what-ifs
// as "Test a scenario"), Activity (the audit log). GET /cashflow, POST/DELETE /cashflow/what-ifs. CC BY-SA 4.0.
import SwiftUI

struct CashflowView: View {
    @Environment(AppModel.self) private var app
    @State private var tab = "plan"
    @State private var scenarioOpen = false
    @State private var filter = "all"
    @State private var showForm = false
    @State private var status: String?
    @State private var statusError = false
    @State private var removing: Int?
    @State private var plan: BusinessOverviewModel = {
        let m = BusinessOverviewModel()
        m.ranAgents = true  // the overview starts the agents; this screen only reads the proposals
        return m
    }()

    var body: some View {
        Page(title: app.t("cashflow.title"), subtitle: app.t("cashflow.subtitle")) {
            Loaded({ try await $0.get("/cashflow", as: Cashflow.self) }) { cf, reload in
                VStack(alignment: .leading, spacing: 20) {
                    summary(cf)
                    PageTabs(label: app.t("cashflow.tabs.label"), items: [
                        TabItem(id: "plan", title: app.t("cashflow.tabs.plan"), count: plan.pending.count),
                        TabItem(id: "grow", title: app.t("cashflow.tabs.grow")),
                        TabItem(id: "payments", title: app.t("cashflow.tabs.payments")),
                        TabItem(id: "activity", title: app.t("cashflow.tabs.activity")),
                    ], selection: $tab, name: "cashflowTab")
                    switch tab {
                    case "grow": GrowPlanTab()
                    case "payments":
                        if let status { StatusNote(text: status, error: statusError) }
                        DetailsDisclosure(title: app.t("cashflow.whatif.disclosure"), identifier: "scenarioDisclosure",
                                          isOpen: $scenarioOpen) {
                            whatIfs(cf, reload: reload)
                        }
                        .pyxisCard(padding: 12)
                        events(cf)
                        DetailsDisclosure(title: app.t("cashflow.weeks.title"), identifier: "weeksDisclosure") {
                            weeks(cf)
                        }
                    case "activity":
                        SeeAllTransactionsLink(route: .allTransactions)
                        SectionHeader(title: app.t("audit.title"), subtitle: app.t("audit.subtitle"))
                        ActivityList(pageSize: 10)
                    default:
                        planTab(cf)
                    }
                }
                .sheet(isPresented: $showForm) {
                    WhatIfForm(data: cf) { message in
                        status = message
                        statusError = false
                        app.dataChanged()
                    }
                    .environment(app)
                    .environment(\.locale, app.lang.locale)
                }
            }
        }
        .task(id: app.dataVersion) { await plan.load(app.api) }
        .onAppear { takeTabRequest() }
        .onChange(of: app.tabRequest) { takeTabRequest() }
    }

    private func takeTabRequest() {
        if let t = app.tabRequest.removeValue(forKey: "cashflow") { tab = t }
        if app.tabRequest.removeValue(forKey: "cashflowScenario") != nil { scenarioOpen = true }
    }

    // MARK: Plan

    @ViewBuilder
    private func planTab(_ cf: Cashflow) -> some View {
        if let offer = plan.offer {
            FinancingOfferCard(offer: offer, busy: plan.busy.contains(offer.id)) {
                await plan.approve([offer.id], api: app.api)
                app.dataChanged()
            }
        }
        PlanSection(model: plan)
        let rows = cf.adjustments.filter { $0.source == "agent" }
        VStack(alignment: .leading, spacing: 8) {
            Text(app.t("cashflow.plan.title")).font(.headline).foregroundStyle(Color.ink)
            if rows.isEmpty {
                Text(app.t("cashflow.plan.empty")).font(.subheadline).foregroundStyle(Color.mutedInk)
            } else {
                ShowMoreList(rows, name: "planRows", spacing: 8) { a in
                    Text(describe(a)).font(.subheadline).foregroundStyle(Color.ink).pyxisCard(padding: 12)
                }
            }
        }
    }

    // MARK: Summary

    private func summary(_ cf: Cashflow) -> some View {
        let s = cf.summary
        let short = s.firstNegativeDate != nil
        return VStack(alignment: .leading, spacing: 10) {
            Text(short
                 ? app.t("cashflow.summary.short", app.date(s.firstNegativeDate ?? s.lowestDate, .dayMonth), app.money(abs(s.lowestBalanceCents)))
                 : app.t("cashflow.summary.ok", app.money(s.lowestBalanceCents), app.date(s.lowestDate, .dayMonth)))
                .font(.headline)
                .foregroundStyle(short ? Color.shortfall : Color.verdigrisDeep)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityIdentifier("cashflowHeadline")
            VStack(spacing: 8) {
                KeyValueRow(label: app.t("cashflow.summary.today"), value: app.money(s.openingBalanceCents))
                KeyValueRow(label: app.t("cashflow.summary.in"), value: app.money(s.totalInCents, sign: true), valueColor: .verdigrisDeep)
                KeyValueRow(label: app.t("cashflow.summary.out"), value: app.money(s.totalOutCents))
                KeyValueRow(label: app.t("cashflow.summary.lowest", app.date(s.lowestDate)), value: app.money(s.lowestBalanceCents),
                            valueColor: s.lowestBalanceCents < 0 ? .shortfall : .ink)
                KeyValueRow(label: app.t("cashflow.summary.closing", app.date(s.horizonEnd)), value: app.money(s.closingBalanceCents),
                            valueColor: s.closingBalanceCents < 0 ? .shortfall : .ink)
            }
            if s.whatIfCount > 0 {
                let delta = s.lowestBalanceCents - s.lowestWithoutWhatIfsCents
                Text(delta == 0 ? app.t("cashflow.summary.whatIfFlat")
                     : s.whatIfCount == 1 ? app.t("cashflow.summary.whatIfOne", app.money(delta, sign: true))
                     : app.t("cashflow.summary.whatIfMany", String(s.whatIfCount), app.money(delta, sign: true)))
                    .font(.subheadline).foregroundStyle(Color.ink)
            }
            if s.atRiskCents > 0 {
                Text(app.t("cashflow.summary.atRisk", app.money(s.atRiskCents)))
                    .font(.footnote).foregroundStyle(Color.warnText)
            }
        }
        .pyxisCard()
    }

    // MARK: What-ifs

    private func whatIfs(_ cf: Cashflow, reload: @escaping () async -> Void) -> some View {
        let mine = cf.adjustments.filter { $0.source == "user" }
        return VStack(alignment: .leading, spacing: 12) {
            Text(app.t("cashflow.whatif.subtitle")).font(.subheadline).foregroundStyle(Color.mutedInk)
                .fixedSize(horizontal: false, vertical: true)
            Button {
                status = nil
                showForm = true
            } label: {
                Label(app.t("cashflow.whatif.add"), systemImage: "plus").frame(maxWidth: .infinity)
            }
            .buttonStyle(PrimaryButtonStyle())
            .accessibilityIdentifier("addWhatIf")

            Text(app.t("cashflow.whatif.yours")).font(.headline).foregroundStyle(Color.ink)
            if mine.isEmpty {
                Text(app.t("cashflow.whatif.yoursEmpty")).font(.subheadline).foregroundStyle(Color.mutedInk)
            } else {
                ShowMoreList(mine, name: "whatIfs", spacing: 8) { a in
                    HStack(alignment: .center, spacing: 10) {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(describe(a)).font(.subheadline).foregroundStyle(Color.ink)
                            if !a.note.isEmpty { Text(a.note).font(.footnote).foregroundStyle(Color.mutedInk) }
                        }
                        Spacer(minLength: 8)
                        if a.removable {
                            Button(role: .destructive) {
                                Task { await remove(a, reload: reload) }
                            } label: {
                                if removing == a.id { ProgressView() } else { Text(app.t("cashflow.whatif.remove")) }
                            }
                            .buttonStyle(SecondaryButtonStyle(tint: .shortfall))
                            .disabled(removing != nil)
                            .accessibilityLabel(app.t("cashflow.whatif.removeLabel", describe(a)))
                            .accessibilityIdentifier("removeWhatIf")
                        }
                    }
                    .pyxisCard(padding: 12)
                    .accessibilityElement(children: .contain)
                    .accessibilityIdentifier("whatIfRow")
                }
            }

        }
    }

    private func describe(_ a: Cashflow.Adjustment) -> String {
        let date = a.onDate.map { app.date($0) } ?? ""
        let label = localiseRef(a.label)
        let amount = app.money(abs(a.amountCents))
        if a.source == "user" {
            switch a.kind {
            case "one_off": return app.t(a.amountCents > 0 ? "cashflow.whatif.desc.in" : "cashflow.whatif.desc.out", label, amount, date)
            case "bill_date": return app.t("cashflow.whatif.desc.bill_date", label, date)
            default: return app.t("cashflow.whatif.desc.collection", label, date)
            }
        }
        switch a.kind {
        case "collection": return app.t("cashflow.plan.desc.collection", label, date)
        case "bill_date": return app.t("cashflow.plan.desc.bill_date", label, date)
        case "bill_paid": return app.t("cashflow.plan.desc.bill_paid", label, date)
        case "vat_reserve": return app.t("cashflow.plan.desc.vat_reserve", amount, date)
        case "financing": return app.t("cashflow.plan.desc.financing", amount, date)
        default: return label
        }
    }

    private func remove(_ a: Cashflow.Adjustment, reload: @escaping () async -> Void) async {
        removing = a.id
        defer { removing = nil }
        do {
            let _: Ignored = try await app.api.delete("/cashflow/what-ifs/\(a.id)")
            status = app.t("cashflow.whatif.removed")
            statusError = false
            app.dataChanged()
        } catch {
            status = error.localizedDescription
            statusError = true
        }
    }

    // MARK: Events (paged table)

    private func events(_ cf: Cashflow) -> some View {
        let rows = cf.events.filter { filter == "all" || (filter == "in" ? $0.amountCents > 0 : $0.amountCents < 0) }
        let total = rows.reduce(0) { $0 + $1.amountCents }
        return VStack(alignment: .leading, spacing: 12) {
            SectionHeader(title: app.t("cashflow.events.title"), subtitle: app.t("cashflow.events.subtitle"))
            Picker(app.t("cashflow.events.show"), selection: $filter) {
                Text(app.t("cashflow.events.all")).tag("all")
                Text(app.t("cashflow.events.in")).tag("in")
                Text(app.t("cashflow.events.out")).tag("out")
            }
            .pickerStyle(.segmented)
            .accessibilityIdentifier("eventsFilter")
            Text(app.t("cashflow.events.count", String(rows.count), app.money(total, sign: true)))
                .font(.footnote).foregroundStyle(Color.mutedInk)
            if rows.isEmpty {
                Text(app.t("cashflow.events.empty")).font(.subheadline).foregroundStyle(Color.mutedInk)
            } else {
                PagedList(rows, name: "events") { e in eventRow(e) }
            }
        }
    }

    private func eventRow(_ e: Cashflow.Event) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(alignment: .firstTextBaseline) {
                Text(eventLabel(e)).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                Spacer(minLength: 8)
                Text(app.money(e.amountCents, sign: true))
                    .font(.subheadline.weight(.semibold)).monospacedDigit()
                    .foregroundStyle(e.amountCents > 0 ? Color.verdigrisDeep : Color.ink)
            }
            HStack(spacing: 6) {
                Text(e.endDate.map { app.t("cashflow.events.range", app.date(e.date), app.date($0)) } ?? app.date(e.date))
                Text(verbatim: "·")
                Text(categoryLabel(e.category))
            }
            .font(.footnote).foregroundStyle(Color.mutedInk)
            if let by = e.changedBy {
                Pill(text: app.t(by == "plan" ? "cashflow.events.changedPlan" : "cashflow.events.changedWhatIf"),
                     fill: by == "plan" ? .accentSoft : .carobSoft, foreground: by == "plan" ? .verdigrisDeep : .carobDeep)
            }
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 10)
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier("eventRow")
    }

    private static let generic: Set<String> = ["card_sales", "cash_deposit", "payroll", "payroll_13th", "rent", "social_insurance", "drawings"]

    /// The engine writes labels in English; generic ones are re-worded, names stay (web labels.ts).
    private func eventLabel(_ e: Cashflow.Event) -> String {
        if Self.generic.contains(e.category) { return app.t("cashflow.label.\(e.category)") }
        if e.category == "vat" {
            let period = e.label.range(of: #"\d{4}-Q\d"#, options: .regularExpression).map { String(e.label[$0]) } ?? ""
            return app.t("cashflow.label.vat", period)
        }
        if e.category == "financing" && e.origin == "plan" { return app.t("cashflow.label.financing") }
        if app.lang == .el {
            if e.label == "JCC terminal fees" { return app.t("cashflow.label.fees") }
            return localiseRef(e.label).replacingOccurrences(of: " (chased)", with: "")
        }
        return e.label
    }

    private func localiseRef(_ label: String) -> String {
        label.replacingOccurrences(of: ", invoice ", with: ", \(app.t("cashflow.label.invoice")) ")
    }

    private func categoryLabel(_ cat: String) -> String {
        let key = "cashflow.cat.\(cat)"
        let text = app.t(key)
        return text == key ? app.t("cashflow.cat.other") : text
    }

    // MARK: Week by week (paged)

    private func weeks(_ cf: Cashflow) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(app.t("cashflow.weeks.subtitle")).font(.subheadline).foregroundStyle(Color.mutedInk)
                .fixedSize(horizontal: false, vertical: true)
            PagedList(cf.weeks, pageSize: 5, name: "weeks") { w in
                VStack(alignment: .leading, spacing: 4) {
                    HStack {
                        Text(app.t("cashflow.weeks.range", app.date(w.start), app.date(w.end)))
                            .font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                        if w.short {
                            Pill(text: app.t("cashflow.weeks.short"), fill: .shortfallSoft, foreground: .shortfall)
                        }
                        Spacer()
                        Text(app.money(w.closingCents))
                            .font(.subheadline.weight(.semibold)).monospacedDigit()
                            .foregroundStyle(w.closingCents < 0 ? Color.shortfall : Color.ink)
                    }
                    HStack(spacing: 12) {
                        Text("\(app.t("cashflow.weeks.in")) \(app.money(w.inCents, sign: true))")
                        Text("\(app.t("cashflow.weeks.out")) \(app.money(w.outCents))")
                    }
                    .font(.footnote).monospacedDigit().foregroundStyle(Color.mutedInk)
                    if w.lowestCents < 0 && w.lowestCents < w.closingCents {
                        Text(app.t("cashflow.weeks.dips", app.money(w.lowestCents), app.date(w.lowestDate)))
                            .font(.footnote).foregroundStyle(Color.shortfall)
                    }
                }
                .padding(.horizontal, 14)
                .padding(.vertical, 10)
                .accessibilityElement(children: .combine)
            }
        }
    }
}

// MARK: Add a what-if

struct WhatIfForm: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dismiss) private var dismiss
    let data: Cashflow
    let onAdded: (String) -> Void

    @State private var kind = "one_off"
    @State private var invoiceId = ""
    @State private var billId = ""
    @State private var name = ""
    @State private var direction = -1
    @State private var amount = ""
    @State private var on = Date()
    @State private var note = ""
    @State private var sending = false
    @State private var error: String?

    private var range: ClosedRange<Date> {
        let start = Fmt.day(data.summary.today) ?? .now
        let end = Fmt.day(data.summary.horizonEnd) ?? start
        return start...max(start, end)
    }

    var body: some View {
        NavigationStack {
            Form {
                Section(app.t("cashflow.whatif.kindLabel")) {
                    Picker(app.t("cashflow.whatif.kindLabel"), selection: $kind) {
                        Text(app.t("cashflow.whatif.kind.one_off")).tag("one_off")
                        Text(app.t("cashflow.whatif.kind.collection")).tag("collection")
                        Text(app.t("cashflow.whatif.kind.bill_date")).tag("bill_date")
                    }
                    .pickerStyle(.inline)
                    .labelsHidden()
                    .accessibilityIdentifier("whatIfKind")
                }
                switch kind {
                case "collection": collectionFields
                case "bill_date": billFields
                default: oneOffFields
                }
                Section {
                    TextField(app.t("cashflow.whatif.notePlaceholder"), text: $note)
                        .accessibilityLabel(app.t("cashflow.whatif.note"))
                } header: { Text(app.t("cashflow.whatif.note")) }
                if let error {
                    Section { Text(error).foregroundStyle(Color.shortfall).accessibilityIdentifier("whatIfError") }
                }
            }
            .scrollContentBackground(.hidden)
            .background(Color.limestone.ignoresSafeArea())
            .navigationTitle(app.t("cashflow.whatif.title"))
            .navigationBarTitleDisplayMode(.inline)
            .inkNavigationBar()
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(app.t("import.cancel")) { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button {
                        Task { await submit() }
                    } label: {
                        if sending { ProgressView() } else { Text(app.t("cashflow.whatif.add")) }
                    }
                    .disabled(sending)
                    .accessibilityIdentifier("submitWhatIf")
                }
            }
            .onAppear {
                on = range.lowerBound
                invoiceId = data.invoices.first?.id ?? ""
                billId = data.bills.first?.id ?? ""
            }
        }
    }

    @ViewBuilder private var collectionFields: some View {
        if data.invoices.isEmpty {
            Section { Text(app.t("cashflow.whatif.nothingToMove")) }
        } else {
            Section {
                Picker(app.t("cashflow.whatif.invoice"), selection: $invoiceId) {
                    ForEach(data.invoices) { i in
                        Text(app.t("cashflow.whatif.invoiceOption", i.customer, i.number, app.money(i.amountCents))).tag(i.id)
                    }
                }
                .pickerStyle(.navigationLink)
                if let i = data.invoices.first(where: { $0.id == invoiceId }) {
                    Text(i.expectedDate.map { app.t("cashflow.whatif.invoiceExpected", app.date($0)) }
                         ?? (i.status == "overdue" ? app.t("cashflow.whatif.invoiceAtRisk") : app.t("cashflow.whatif.invoiceLater")))
                        .font(.footnote).foregroundStyle(Color.mutedInk)
                }
                DatePicker(app.t("cashflow.whatif.paidOn"), selection: $on, in: range, displayedComponents: .date)
            }
        }
    }

    @ViewBuilder private var billFields: some View {
        if data.bills.isEmpty {
            Section { Text(app.t("cashflow.whatif.nothingToMove")) }
        } else {
            Section {
                Picker(app.t("cashflow.whatif.bill"), selection: $billId) {
                    ForEach(data.bills) { b in
                        Text(app.t("cashflow.whatif.billOption", "\(b.supplier) (\(b.description))", app.money(b.amountCents))).tag(b.id)
                    }
                }
                .pickerStyle(.navigationLink)
                if let b = data.bills.first(where: { $0.id == billId }) {
                    Text(app.t("cashflow.whatif.billHint", app.date(b.dueDate), app.date(b.latestDate)))
                        .font(.footnote).foregroundStyle(Color.mutedInk)
                    if let latest = Fmt.day(b.latestDate), on > latest {
                        Text(app.t("cashflow.whatif.billLate", app.date(b.latestDate)))
                            .font(.footnote).foregroundStyle(Color.warnText)
                    }
                }
                DatePicker(app.t("cashflow.whatif.payOn"), selection: $on, in: range, displayedComponents: .date)
            }
        }
    }

    @ViewBuilder private var oneOffFields: some View {
        Section {
            TextField(app.t("cashflow.whatif.namePlaceholder"), text: $name)
                .accessibilityLabel(app.t("cashflow.whatif.name"))
                .accessibilityIdentifier("whatIfName")
            Picker(app.t("cashflow.whatif.direction"), selection: $direction) {
                Text(app.t("cashflow.whatif.out")).tag(-1)
                Text(app.t("cashflow.whatif.in")).tag(1)
            }
            .pickerStyle(.segmented)
            TextField(app.t("cashflow.whatif.amount"), text: $amount)
                .keyboardType(.decimalPad)
                .accessibilityLabel(app.t("cashflow.whatif.amount"))
                .accessibilityIdentifier("whatIfAmount")
            DatePicker(app.t("cashflow.whatif.on"), selection: $on, in: range, displayedComponents: .date)
        } header: { Text(app.t("cashflow.whatif.name")) }
    }

    private func submit() async {
        error = nil
        var body = WhatIfRequest(kind: kind, onDate: Fmt.iso(on), refId: nil, amountCents: 0, label: "",
                                 note: note.trimmingCharacters(in: .whitespaces))
        switch kind {
        case "collection":
            guard !invoiceId.isEmpty else { error = app.t("cashflow.whatif.errorPick"); return }
            body.refId = invoiceId
        case "bill_date":
            guard !billId.isEmpty else { error = app.t("cashflow.whatif.errorPick"); return }
            body.refId = billId
        default:
            let label = name.trimmingCharacters(in: .whitespaces)
            guard !label.isEmpty else { error = app.t("cashflow.whatif.errorName"); return }
            guard let cents = Fmt.parseEuros(amount) else { error = app.t("cashflow.whatif.errorAmount"); return }
            body.label = label
            body.amountCents = cents * direction
        }
        sending = true
        defer { sending = false }
        do {
            let _: Cashflow.Adjustment = try await app.api.post("/cashflow/what-ifs", body)
            onAdded(app.t("cashflow.whatif.added"))
            dismiss()
        } catch {
            self.error = error.localizedDescription
        }
    }
}
