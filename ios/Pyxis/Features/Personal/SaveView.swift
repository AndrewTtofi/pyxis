// Save: suggestions (approve / dismiss), safety net, goals, subscriptions (GET /personal/savings). CC BY-SA 4.0.
import SwiftUI

struct SaveView: View {
    @Environment(AppModel.self) private var app

    var body: some View {
        Page(title: app.t("p.save.title"), subtitle: app.t("p.save.subtitle")) {
            Loaded({ try await $0.get("/personal/savings", as: PersonalSavings.self) }) { s, reload in
                SaveContent(s: s, reload: reload)
            }
        }
    }
}

private struct SaveContent: View {
    @Environment(AppModel.self) private var app
    let s: PersonalSavings
    let reload: () async -> Void
    @State private var busy: String?
    @State private var confirming: PersonalSavings.Suggestion?
    @State private var error: String?
    @State private var addingGoal = false

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            safetyNet
            suggestions
            goals
            subscriptions
        }
        .alert(app.t("p.sugg.confirmTitle"), isPresented: Binding(get: { confirming != nil }, set: { if !$0 { confirming = nil } })) {
            Button(app.t("plan.approve")) { if let c = confirming { decide(c, approve: true) } }
            Button(app.t("growth.card.cancel"), role: .cancel) {}
        } message: {
            if let c = confirming { Text(app.t.pick(c.body, c.bodyEl)) }
        }
        .sheet(isPresented: $addingGoal) {
            NewGoalSheet { await reload() }
                .environment(app)
        }
    }

    private var safetyNet: some View {
        let ef = s.emergencyFund
        let progress = ef.targetCents > 0 ? min(Double(ef.currentCents) / Double(ef.targetCents), 1) : 1
        return VStack(alignment: .leading, spacing: 8) {
            Text(app.t("p.ef.title")).font(.headline).foregroundStyle(Color.ink)
            Text(app.t("p.ef.body", String(ef.targetMonths))).font(.subheadline).foregroundStyle(Color.mutedInk)
            ProgressView(value: progress).tint(.verdigris)
                .accessibilityLabel(app.t("p.ef.title"))
                .accessibilityValue(app.t("p.ef.covered", Fmt.number(ef.monthsCovered, app.lang, fraction: 1)))
            HStack {
                Text(app.t("p.ef.covered", Fmt.number(ef.monthsCovered, app.lang, fraction: 1)))
                    .font(.subheadline.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                Spacer()
                Text(app.t("p.ef.of", app.money(ef.currentCents), app.money(ef.targetCents)))
                    .font(.subheadline).monospacedDigit().foregroundStyle(Color.mutedInk)
            }
        }
        .pyxisCard()
    }

    private var suggestions: some View {
        VStack(alignment: .leading, spacing: 12) {
            SectionHeader(title: app.t("p.sugg.title"), subtitle: app.t("p.sugg.subtitle"))
            if let error { Text(error).font(.subheadline).foregroundStyle(Color.shortfall) }
            if s.suggestions.isEmpty {
                Text(app.t("p.sugg.empty")).font(.subheadline).foregroundStyle(Color.mutedInk).pyxisCard()
            }
            ShowMoreList(s.suggestions, name: "suggestions") { sg in
                VStack(alignment: .leading, spacing: 8) {
                    Text(app.t.pick(sg.title, sg.titleEl)).font(.headline).foregroundStyle(Color.ink)
                    Text(app.t.pick(sg.body, sg.bodyEl)).font(.subheadline).foregroundStyle(Color.mutedInk)
                    Text(app.t("p.sugg.perYear", app.money(sg.yearlySavingCents)))
                        .font(.subheadline.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                    switch sg.status {
                    case "approved":
                        Label(app.t("p.sugg.approved"), systemImage: "checkmark.circle.fill")
                            .font(.subheadline.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                    case "dismissed":
                        Text(app.t("p.sugg.dismissed")).font(.subheadline).foregroundStyle(Color.mutedInk)
                    default:
                        HStack(spacing: 10) {
                            Button {
                                if sg.movesMoney { confirming = sg } else { decide(sg, approve: true) }
                            } label: {
                                HStack {
                                    if busy == sg.id { ProgressView().tint(.white) }
                                    Text(app.t.pick(sg.actionLabel, sg.actionLabelEl))
                                }
                            }
                            .buttonStyle(PrimaryButtonStyle())
                            Button(app.t("p.sugg.dismiss")) { decide(sg, approve: false) }
                                .buttonStyle(SecondaryButtonStyle())
                        }
                        .disabled(busy != nil)
                    }
                }
                .pyxisCard()
            }
        }
    }

    private var goals: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(alignment: .firstTextBaseline) {
                SectionHeader(title: app.t("p.goals.title"), subtitle: app.t("p.goals.subtitle"))
                Button {
                    addingGoal = true
                } label: {
                    Label(app.t("p.goals.add"), systemImage: "plus")
                }
                .font(.subheadline.weight(.semibold))
                .frame(minHeight: Metrics.minTap)
                .fixedSize()
            }
            if s.goals.isEmpty {
                Text(app.t("p.goals.empty")).font(.subheadline).foregroundStyle(Color.mutedInk).pyxisCard()
            }
            ShowMoreList(s.goals, name: "goals") { g in
                VStack(alignment: .leading, spacing: 8) {
                    HStack {
                        Text(g.name).font(.headline).foregroundStyle(Color.ink)
                        Spacer()
                        Pill(text: g.onTrack ? app.t("p.goals.onTrack") : app.t("p.goals.behind"),
                             fill: g.onTrack ? .accentSoft : .carobSoft, foreground: g.onTrack ? .verdigrisDeep : .carobDeep)
                    }
                    ProgressView(value: g.targetCents > 0 ? min(Double(g.savedCents) / Double(g.targetCents), 1) : 0)
                        .tint(.verdigris)
                        .accessibilityHidden(true)
                    Text("\(app.t("p.goals.progress", app.money(g.savedCents), app.money(g.targetCents))) · \(app.t("p.goals.by", app.date(g.targetDate, .long)))")
                        .font(.subheadline).foregroundStyle(Color.mutedInk)
                    Text(app.t("p.goals.monthly", app.money(g.monthlyNeededCents)))
                        .font(.footnote).foregroundStyle(Color.ink)
                    GoalPathLink(goalId: g.id)
                }
                .pyxisCard()
                .accessibilityElement(children: .contain)
            }
        }
    }

    private var subscriptions: some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionHeader(title: app.t("p.subs.title"),
                          subtitle: app.t("p.subs.total", app.money(s.subscriptions.map(\.monthlyCents).reduce(0, +))))
            VStack(spacing: 0) {
                ForEach(Array(s.subscriptions.enumerated()), id: \.offset) { i, sub in
                    HStack {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(sub.merchant).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                            if let f = sub.flag {
                                Text(app.t("p.subs.flag.\(f)")).font(.caption).foregroundStyle(Color.carobDeep)
                            }
                        }
                        Spacer()
                        Text(app.t("p.subs.perMonth", app.money(sub.monthlyCents, precise: true)))
                            .font(.subheadline).monospacedDigit().foregroundStyle(Color.ink)
                    }
                    .padding(.horizontal, 14).padding(.vertical, 10)
                    .accessibilityElement(children: .combine)
                    if i < s.subscriptions.count - 1 { Divider().padding(.leading, 14) }
                }
            }
            .background(Color.white, in: RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous).strokeBorder(Color.hairline))
        }
    }

    private func decide(_ sg: PersonalSavings.Suggestion, approve: Bool) {
        Task {
            busy = sg.id
            error = nil
            do {
                let _: Ignored = try await app.api.post("/personal/suggestions/\(sg.id)/\(approve ? "approve" : "dismiss")")
            } catch {
                self.error = error.localizedDescription
            }
            busy = nil
            app.dataChanged()
        }
    }
}

private struct NewGoalSheet: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dismiss) private var dismiss
    let onDone: () async -> Void
    @State private var name = ""
    @State private var euros = ""
    @State private var date = Calendar.current.date(byAdding: .month, value: 6, to: .now) ?? .now
    @State private var saving = false
    @State private var error: String?

    var body: some View {
        NavigationStack {
            Form {
                TextField(app.t("p.goals.name"), text: $name)
                TextField(app.t("p.goals.target"), text: $euros).keyboardType(.numberPad)
                DatePicker(app.t("p.goals.date"), selection: $date, in: Date.now.addingTimeInterval(86_400)..., displayedComponents: .date)
                if let error { Text(error).foregroundStyle(Color.shortfall) }
            }
            .navigationTitle(app.t("p.goals.add"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button(app.t("p.goals.cancel")) { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button(app.t("p.goals.create")) { Task { await create() } }
                        .disabled(saving || name.trimmingCharacters(in: .whitespaces).isEmpty || (Int(euros) ?? 0) < 10)
                }
            }
        }
    }

    private func create() async {
        saving = true
        defer { saving = false }
        let f = DateFormatter()
        f.calendar = Calendar(identifier: .gregorian)
        f.locale = Locale(identifier: "en_US_POSIX")
        f.dateFormat = "yyyy-MM-dd"
        do {
            let _: Ignored = try await app.api.post("/personal/goals",
                GoalRequest(name: name.trimmingCharacters(in: .whitespaces), targetCents: (Int(euros) ?? 0) * 100, targetDate: f.string(from: date)))
            app.dataChanged()
            await onDone()
            dismiss()
        } catch {
            self.error = error.localizedDescription
        }
    }
}
