// Guided plans (app/plans_guided): any plan as a numbered checklist, one step open at a time. Each step
// says what, who (you / Pyxis / Bank of Cyprus / Jinius) and by when, with one big button; the "how" and
// any text Pyxis wrote (a job ad to share) sit behind a disclosure. Ticking a step off is audited.
// CC BY-SA 4.0.
import SwiftUI

struct GuidedPlanView: View {
    @Environment(AppModel.self) private var app
    let plan: GuidedPlanOut
    var onChange: (GuidedPlanOut) -> Void = { _ in }
    @State private var busy: String?
    @State private var error: String?
    @State private var confirmDone: GuidedPlanOut.Step?

    var body: some View {
        // Done steps and the open step are shown; the later (locked) ones wait behind a disclosure.
        let later = plan.steps.filter { $0.status == "locked" }
        let shown = plan.steps.filter { $0.status != "locked" }
        VStack(alignment: .leading, spacing: 12) {
            Text(app.t.pick(plan.title, plan.titleEl)).font(.title3.weight(.bold)).foregroundStyle(Color.ink)
                .accessibilityAddTraits(.isHeader)
            Text(app.t("guided.progress", String(plan.done), String(plan.total))).font(.subheadline).foregroundStyle(Color.mutedInk)
            ProgressView(value: Double(plan.done), total: Double(max(plan.total, 1))).tint(Color.verdigrisDeep)
            ForEach(shown) { s in step(s) }
            if !later.isEmpty {
                DetailsDisclosure(title: app.t("guided.later", String(later.count)), identifier: "guidedLater") {
                    VStack(alignment: .leading, spacing: 8) { ForEach(later) { s in step(s) } }
                }
            }
            if let error { StatusNote(text: error, error: true) }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .pyxisCard()
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("guidedPlan")
        .confirmDecision(item: $confirmDone, yesID: "guidedDoneYes",
                         message: { "\(app.t("guided.markDone")): \(app.t.pick($0.title, $0.titleEl))" }) { s in
            Task { await complete(s) }
        }
    }

    @ViewBuilder private func step(_ s: GuidedPlanOut.Step) -> some View {
        let ready = s.status == "ready" && plan.status == "active"
        VStack(alignment: .leading, spacing: 8) {
            HStack(alignment: .top, spacing: 10) {
                Image(systemName: s.status == "done" ? "checkmark.circle.fill" : s.status == "locked" ? "lock.circle" : "\(min(s.n, 50)).circle.fill")
                    .font(.title2)
                    .foregroundStyle(s.status == "locked" ? Color.mutedInk : Color.verdigrisDeep)
                    .accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 3) {
                    Text("\(app.t("guided.step", String(s.n))) · \(app.t(s.status == "done" ? "guided.done" : ready ? "guided.next" : "guided.locked"))")
                        .font(.subheadline).foregroundStyle(Color.mutedInk)
                    Text(app.t.pick(s.title, s.titleEl)).font(.headline)
                        .foregroundStyle(s.status == "done" ? Color.mutedInk : Color.ink)
                        .strikethrough(s.status == "done")
                        .fixedSize(horizontal: false, vertical: true)
                    HStack(spacing: 10) {
                        Label(app.t.pick(s.whoLabel, s.whoLabelEl), systemImage: icon(s.who))
                        if let due = s.due { Text(app.t("guided.by", Fmt.date(due, app.lang))) }
                    }
                    .font(.footnote).foregroundStyle(Color.ink)
                }
            }
            if ready {
                Text(app.t.pick(s.how, s.howEl)).font(.body).foregroundStyle(Color.ink)
                    .fixedSize(horizontal: false, vertical: true)
                if let draft = app.lang == .el ? s.draftEl : s.draft {
                    DetailsDisclosure(title: app.t("guided.draft"), identifier: "guidedDraft.\(s.id)") {
                        VStack(alignment: .leading, spacing: 8) {
                            Text(draft).font(.body).foregroundStyle(Color.ink)
                            ShareLink(item: draft) { Label(app.t("guided.copy"), systemImage: "square.and.arrow.up") }
                                .buttonStyle(SecondaryButtonStyle(tint: .verdigrisDeep))
                        }
                    }
                }
                if let a = s.action, let href = a.href {
                    Button { app.navigate(href: href) } label: { Text(app.t.pick(a.label, a.labelEl)).frame(maxWidth: .infinity) }
                        .buttonStyle(PrimaryButtonStyle())
                        .accessibilityIdentifier("guidedAction.\(s.id)")
                }
                Button { confirmDone = s } label: {
                    Label(app.t("guided.markDone"), systemImage: "checkmark").frame(maxWidth: .infinity)
                }
                .buttonStyle(SecondaryButtonStyle())
                .disabled(busy != nil)
                .accessibilityHint(app.t("decision.hint"))
                .accessibilityIdentifier("guidedDone.\(s.id)")
            }
        }
        .padding(12)
        .background(ready ? Color.accentSoft : Color.clear, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("guidedStep.\(s.id)")
        .accessibilityValue(s.status)
    }

    private func icon(_ who: String) -> String {
        switch who {
        case "pyxis": "sparkles"
        case "boc": "building.columns"
        case "jinius": "storefront"
        default: "person"
        }
    }

    private func complete(_ s: GuidedPlanOut.Step) async {
        busy = s.id
        defer { busy = nil }
        do {
            let p: GuidedPlanOut = try await app.api.post("/plans/\(plan.id)/steps/\(s.id)/complete")
            onChange(p)
            app.dataChanged()
        } catch {
            self.error = (error as? APIError)?.message(app.lang) ?? error.localizedDescription
        }
    }
}

/// Every plan (GET /plans).
struct PlansView: View {
    @Environment(AppModel.self) private var app
    var body: some View {
        Page(title: app.t("guided.title"), subtitle: app.t("guided.subtitle")) {
            Loaded({ try await $0.get("/plans?workspace=business", as: GuidedPlanList.self) }) { list, reload in
                if list.plans.isEmpty {
                    Text(app.t("guided.none")).font(.body).foregroundStyle(Color.ink).pyxisCard()
                } else {
                    ForEach(list.plans) { p in GuidedPlanView(plan: p) { _ in Task { await reload() } } }
                }
            }
        }
    }
}

/// The business overview's top item while a plan runs: "Next step: accept your Bank of Cyprus offer".
struct GuidedNextStepRow: View {
    @Environment(AppModel.self) private var app
    @State private var next: GuidedNext.Next?
    var body: some View {
        Group {
            if let n = next {
                NavigationLink(value: Route.plans) {
                    HStack(spacing: 12) {
                        Image(systemName: "checklist").font(.title2).foregroundStyle(Color.verdigrisDeep).accessibilityHidden(true)
                        VStack(alignment: .leading, spacing: 2) {
                            Text("\(app.t.pick(n.title, n.titleEl)) · \(app.t("guided.progress", String(n.done), String(n.total)))")
                                .font(.caption).foregroundStyle(Color.mutedInk)
                            Text(app.t("guided.home.next", app.t.pick(n.step.title, n.step.titleEl)))
                                .font(.headline).foregroundStyle(Color.ink).fixedSize(horizontal: false, vertical: true)
                        }
                        Spacer(minLength: 0)
                        Image(systemName: "chevron.right").foregroundStyle(Color.mutedInk).accessibilityHidden(true)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .pyxisCard(stroke: .verdigris, lineWidth: 2)
                }
                .buttonStyle(.plain)
                .accessibilityIdentifier("guidedNextStep")
            }
        }
        .task(id: app.dataVersion) { next = (try? await app.api.get("/plans/next", as: GuidedNext.self))?.next }
    }
}
