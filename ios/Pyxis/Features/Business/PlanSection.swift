// "Pyxis's plan": the agents' proposals with Approve / Approve all (web/components/plan-panel.tsx). CC BY-SA 4.0.
import SwiftUI

struct PlanSection: View {
    @Environment(AppModel.self) private var app
    let model: BusinessOverviewModel
    @State private var showHistory = false
    @State private var confirmIDs: [Int]?

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            SectionHeader(title: app.t("plan.title"), subtitle: app.t("plan.subtitle"))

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
                .accessibilityIdentifier("approveAll")
            }

            if let err = model.actionError {
                Text(app.t("plan.result.failed", err)).font(.subheadline).foregroundStyle(Color.shortfall)
            }

            if model.proposals == nil && model.loadError == nil {
                LoadingCard(text: app.t("plan.thinking"), height: 120)
            } else if model.pending.isEmpty && model.done.isEmpty {
                Text(app.t("plan.empty"))
                    .font(.subheadline)
                    .foregroundStyle(Color.mutedInk)
                    .pyxisCard()
            }

            ForEach(model.pending) { p in
                ProposalCard(proposal: p, busy: model.busy.contains(p.id)) {
                    if p.movesMoney { confirmIDs = [p.id] } else { run([p.id]) }
                } onReject: {
                    Task {
                        await model.reject(p.id, api: app.api)
                        app.dataChanged()
                    }
                }
            }

            if !model.done.isEmpty {
                if !model.pending.isEmpty {
                    Button(app.t("plan.history", String(model.done.count))) { withAnimation { showHistory.toggle() } }
                        .font(.subheadline.weight(.semibold))
                        .frame(minHeight: Metrics.minTap)
                }
                if showHistory || model.pending.isEmpty {
                    VStack(spacing: 8) {
                        ForEach(model.done) { DoneRow(proposal: $0) }
                    }
                }
            }
        }
        .alert(app.t("plan.confirmTitle"), isPresented: Binding(get: { confirmIDs != nil }, set: { if !$0 { confirmIDs = nil } })) {
            Button(app.t("plan.approve")) { if let ids = confirmIDs { run(ids) } }
                .accessibilityIdentifier("confirmApprove")
            Button(app.t("growth.card.cancel"), role: .cancel) {}
        } message: {
            Text(confirmMessage)
        }
    }

    private var confirmMessage: String {
        guard let ids = confirmIDs else { return "" }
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
    @State private var preview = false

    var body: some View {
        let p = proposal
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 8) {
                Text(app.t("plan.agent.\(p.agent)")).font(.subheadline.weight(.medium)).foregroundStyle(Color.mutedInk)
                if p.impactCents > 0 {
                    Pill(text: app.t("plan.impact", app.money(p.impactCents)))
                } else {
                    Pill(text: app.t("plan.noImpact"), fill: .limestoneDeep, foreground: .mutedInk)
                }
            }
            Text(app.t.pick(p.title, p.titleEl))
                .font(.headline)
                .foregroundStyle(Color.ink)
            Text(app.t.pick(p.rationale, p.rationaleEl))
                .font(.subheadline)
                .foregroundStyle(Color.mutedInk)

            if p.kind == "payments.batch", let payments = p.payload["payments"]?.array, !payments.isEmpty {
                VStack(spacing: 0) {
                    ForEach(Array(payments.enumerated()), id: \.offset) { i, x in
                        HStack(spacing: 10) {
                            Text(app.date(x["execution_date"]?.string ?? ""))
                                .font(.caption).foregroundStyle(Color.mutedInk).frame(width: 52, alignment: .leading)
                            Text(x["supplier"]?.string ?? "").font(.subheadline).foregroundStyle(Color.ink).lineLimit(2)
                            Spacer(minLength: 4)
                            Text(app.money(x["amount_cents"]?.int ?? 0, precise: true))
                                .font(.subheadline.weight(.medium)).monospacedDigit().foregroundStyle(Color.ink)
                        }
                        .padding(.horizontal, 10).padding(.vertical, 8)
                        .accessibilityElement(children: .combine)
                        if i < payments.count - 1 { Divider() }
                    }
                }
                .overlay(RoundedRectangle(cornerRadius: 10).strokeBorder(Color.hairline))
            }

            if let email = p.payload["email"], let subject = email["subject"]?.string {
                Button(preview ? app.t("plan.hidePreview") : app.t("plan.preview")) { withAnimation { preview.toggle() } }
                    .font(.subheadline.weight(.semibold))
                    .frame(minHeight: Metrics.minTap)
                if preview {
                    VStack(alignment: .leading, spacing: 8) {
                        Text(subject).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                        Text(email["body"]?.string ?? "").font(.subheadline).foregroundStyle(Color.ink)
                    }
                    .padding(12)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(Color.limestone, in: RoundedRectangle(cornerRadius: 10))
                }
            }

            HStack(spacing: 10) {
                Button(action: onApprove) {
                    HStack {
                        if busy { ProgressView().tint(.white) }
                        Text(busy ? app.t("plan.working") : app.t("plan.approve"))
                    }
                }
                .buttonStyle(PrimaryButtonStyle())
                .disabled(busy)
                .accessibilityIdentifier("approve.\(p.id)")
                Button(app.t("plan.dismiss"), action: onReject)
                    .buttonStyle(SecondaryButtonStyle())
                    .disabled(busy)
            }
        }
        .pyxisCard()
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
