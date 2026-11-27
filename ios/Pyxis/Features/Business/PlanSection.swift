// "Pyxis's plan": the agents' proposals with Approve / Approve all (web/components/plan-panel.tsx). CC BY-SA 4.0.
import SwiftUI

struct PlanSection: View {
    @Environment(AppModel.self) private var app
    let model: BusinessOverviewModel
    @State private var confirmIDs: [Int]?

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            if model.pending.count > 1 {
                Button {
                    confirmIDs = model.pending.map(\.id)
                } label: {
                    HStack {
                        if !model.busy.isEmpty { ProgressView().tint(.white) }
                        Text(model.busy.isEmpty ? app.t("plan.approveAll", String(model.pending.count)) : app.t("plan.working"))
                    }
                    .frame(maxWidth: .infinity)
                }
                .buttonStyle(PrimaryButtonStyle())
                .disabled(!model.busy.isEmpty)
                .accessibilityHint(app.t("decision.hint"))
                .accessibilityIdentifier("approveAll")
            }

            if let err = model.actionError {
                StatusNote(text: app.t("plan.result.failed", err), error: true)
            }

            if model.proposals == nil && model.loadError == nil {
                LoadingCard(text: app.t("plan.thinking"), height: 120)
            } else if model.pending.isEmpty && model.done.isEmpty {
                Text(app.t("plan.empty"))
                    .font(.body)
                    .foregroundStyle(Color.ink)
                    .pyxisCard()
            }

            ShowMoreList(model.pending, step: 3, name: "plan") { p in
                ProposalCard(proposal: p, busy: model.busy.contains(p.id)) {
                    confirmIDs = [p.id]
                } onReject: {
                    Task {
                        await model.reject(p.id, api: app.api)
                        app.dataChanged()
                    }
                }
            }

            if !model.done.isEmpty {
                DetailsDisclosure(title: app.t("plan.history", String(model.done.count)), identifier: "planHistory") {
                    ShowMoreList(model.done, step: 5, name: "planDone", spacing: 8) { DoneRow(proposal: $0) }
                }
            }
        }
        .confirmDecision(item: $confirmIDs, yesID: "confirmApprove", message: confirmMessage) { ids in run(ids) }
    }

    private func confirmMessage(_ ids: [Int]) -> String {
        let items = model.pending.filter { ids.contains($0.id) }
        if items.count == 1, let p = items.first { return app.t("plan.confirmOne", app.t.pick(p.title, p.titleEl)) }
        let moving = items.filter(\.movesMoney).count
        return moving > 0 ? app.t("plan.confirmAllMoney", String(items.count)) : app.t("plan.confirmAll", String(items.count))
    }

    private func run(_ ids: [Int]) {
        Task {
            await model.approve(ids, api: app.api)
            app.dataChanged()
        }
    }
}

private struct ProposalCard: View {
    @Environment(AppModel.self) private var app
    let proposal: Proposal
    let busy: Bool
    let onApprove: () -> Void
    let onReject: () -> Void

    var body: some View {
        let p = proposal
        DecisionCard(
            source: .pyxis,
            sourceLabel: app.t("plan.agent.\(p.agent)"),
            title: app.t.pick(p.title, p.titleEl),
            benefit: p.impactCents > 0 ? app.t("plan.impact", app.money(p.impactCents)) : app.t("plan.noImpact"),
            primary: app.t("plan.approve"),
            primaryID: "approve.\(p.id)",
            primaryHint: app.t("decision.hint"),
            busy: busy,
            notNowID: "dismiss.\(p.id)",
            onPrimary: onApprove,
            onNotNow: onReject
        ) {
            DetailsDisclosure(identifier: "proposalDetails.\(p.id)") {
                VStack(alignment: .leading, spacing: 10) {
                    Text(app.t.pick(p.rationale, p.rationaleEl))
                        .font(.body)
                        .foregroundStyle(Color.ink)
                        .fixedSize(horizontal: false, vertical: true)
                    if p.kind == "payments.batch", let payments = p.payload["payments"]?.array, !payments.isEmpty {
                        VStack(spacing: 0) {
                            ForEach(Array(payments.enumerated()), id: \.offset) { i, x in
                                KeyValueRow(label: "\(app.date(x["execution_date"]?.string ?? "")) · \(x["supplier"]?.string ?? "")",
                                            value: app.money(x["amount_cents"]?.int ?? 0, precise: true))
                                    .padding(.horizontal, 10).padding(.vertical, 8)
                                if i < payments.count - 1 { Divider() }
                            }
                        }
                        .overlay(RoundedRectangle(cornerRadius: 10).strokeBorder(Color.hairline))
                    }
                    if let email = p.payload["email"], let subject = email["subject"]?.string {
                        VStack(alignment: .leading, spacing: 8) {
                            Text(subject).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                            Text(email["body"]?.string ?? "").font(.subheadline).foregroundStyle(Color.ink)
                        }
                        .padding(12)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .background(Color.limestone, in: RoundedRectangle(cornerRadius: 10))
                    }
                }
            }
        }
    }
}

private struct DoneRow: View {
    @Environment(AppModel.self) private var app
    let proposal: Proposal

    var body: some View {
        let p = proposal
        let tone: Color = p.status == "executed" ? .verdigrisDeep : p.status == "failed" ? .shortfall : .mutedInk
        HStack(alignment: .top, spacing: 10) {
            Image(systemName: p.status == "executed" ? "checkmark.circle.fill" : p.status == "failed" ? "exclamationmark.circle.fill" : "minus.circle")
                .foregroundStyle(tone)
                .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 2) {
                Text("\(app.t.pick(p.title, p.titleEl)) (\(app.t("plan.status.\(p.status)")))")
                    .font(.subheadline.weight(.medium))
                    .foregroundStyle(Color.ink)
                if let d = detail(p), !d.isEmpty {
                    Text(d).font(.footnote).foregroundStyle(Color.mutedInk)
                }
            }
            Spacer(minLength: 0)
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.white, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
        .accessibilityElement(children: .combine)
    }

    private func detail(_ p: Proposal) -> String? {
        let r = p.result
        if p.status == "failed" { return app.t("plan.result.failed", r.string("error") ?? "") }
        guard p.status == "executed" else { return nil }
        switch p.kind {
        case "collections.reminder": return app.t("plan.result.outbox", r.string("to") ?? "")
        case "payments.batch":
            return app.t("plan.result.batch", r.string("batch_id") ?? "", r.string("payment_count") ?? "",
                         app.money(r.int("total_cents") ?? 0, precise: true), r.string("raw_status") ?? r.string("bank_status") ?? "")
        case "payments.reschedule": return app.t("plan.result.reschedule", app.date(r.string("scheduled_for") ?? ""))
        case "compliance.vat_reserve":
            return app.t("plan.result.vat", app.money(r.int("reserved_cents") ?? 0), app.date(r.string("reminder_on") ?? ""))
        default: return nil
        }
    }
}
