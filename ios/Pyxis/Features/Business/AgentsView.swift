// Agents: the five agents, what each watches and may do, everything they suggested ("show more"), and the
// reminders the Collections agent wrote (GET /agents/summary, /agents/history, /agents/messages;
// POST /agents/run). Mirrors web/components/agents/*. CC BY-SA 4.0.
import SwiftUI

private struct AgentsData: Sendable {
    var summary: AgentsSummary
    var history: [HistoryProposal]
    var messages: [AgentMessage]
}

struct AgentsView: View {
    @Environment(AppModel.self) private var app
    @State private var agentFilter: String?
    @State private var running = false
    @State private var runNote: String?

    var body: some View {
        Page(title: app.t("agents.title"), subtitle: app.t("agents.subtitle")) {
            Loaded({ api in
                async let s: AgentsSummary = api.get("/agents/summary")
                async let h: [HistoryProposal] = api.get("/agents/history")
                async let m: [AgentMessage] = api.get("/agents/messages")
                return try await AgentsData(summary: s, history: h, messages: m)
            }) { data, _ in
                VStack(alignment: .leading, spacing: 22) {
                    stats(data.summary)
                    runButton
                    team(data.summary)
                    history(data.history)
                    messages(data.messages)
                }
            }
        }
    }

    // MARK: Stats + run

    private func stats(_ s: AgentsSummary) -> some View {
        let done = s.totals.executed
        let waiting = s.totals.proposed
        return VStack(spacing: 8) {
            KeyValueRow(label: app.t("agents.stat.added"),
                        value: done > 0 ? app.money(s.addedCents, sign: true) : app.money(0),
                        valueColor: done > 0 ? .verdigrisDeep : .ink)
            KeyValueRow(label: app.t("agents.stat.waiting"),
                        value: waiting == 0 ? app.t("agents.stat.waitingNone")
                            : waiting == 1 ? app.t("agents.stat.waitingValue.one")
                            : app.t("agents.stat.waitingValue.many", String(waiting)))
            KeyValueRow(label: app.t("agents.stat.last"),
                        value: s.lastActivityAt.map { Fmt.dateTime($0, app.lang) } ?? app.t("agents.stat.never"))
        }
        .pyxisCard()
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("agentsStats")
    }

    private var runButton: some View {
        VStack(alignment: .leading, spacing: 8) {
            Button {
                Task { await run() }
            } label: {
                HStack {
                    if running { ProgressView().tint(.white) }
                    Text(running ? app.t("agents.running") : app.t("agents.run"))
                }
                .frame(maxWidth: .infinity)
            }
            .buttonStyle(PrimaryButtonStyle())
            .disabled(running)
            .accessibilityIdentifier("runAgents")
            if let runNote { StatusNote(text: runNote) }
        }
    }

    private func run() async {
        running = true
        defer { running = false }
        do {
            let before = try await app.api.get("/proposals", as: [Proposal].self).filter(\.isOpen).count
            let after = try await app.api.post("/agents/run", as: [Proposal].self).filter(\.isOpen).count
            let new = max(0, after - before)
            runNote = new == 0 ? app.t("agents.run.none") : new == 1 ? app.t("agents.run.one") : app.t("agents.run.many", String(new))
            app.dataChanged()
        } catch {
            runNote = app.t("agents.actionError", error.localizedDescription)
        }
    }

    // MARK: The five agents

    private func team(_ s: AgentsSummary) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            SectionHeader(title: app.t("agents.team.title"), subtitle: app.t("agents.team.subtitle"))
            ForEach(s.agents) { a in AgentCard(a: a) { agentFilter = a.agent } }
        }
    }

    // MARK: History ("show more")

    private func history(_ all: [HistoryProposal]) -> some View {
        let rows = all.filter { agentFilter == nil || $0.agent == agentFilter }
        return VStack(alignment: .leading, spacing: 12) {
            SectionHeader(title: app.t("agents.history.title"), subtitle: app.t("agents.history.subtitle"))
            Picker(app.t("agents.filter.agent"), selection: $agentFilter) {
                Text(app.t("agents.filter.allAgents")).tag(String?.none)
                ForEach(["collections", "payments", "compliance", "financing", "procurement"], id: \.self) {
                    Text(app.t("plan.agent.\($0)")).tag(String?.some($0))
                }
            }
            .pickerStyle(.menu)
            .accessibilityIdentifier("agentFilter")
            if rows.isEmpty {
                Text(app.t(all.isEmpty ? "agents.history.empty" : "agents.history.emptyFiltered"))
                    .font(.subheadline).foregroundStyle(Color.mutedInk).pyxisCard()
            } else {
                ShowMoreList(rows, name: "history", spacing: 10) { p in HistoryRow(p: p) }
                    .id(agentFilter ?? "all")
            }
        }
    }

    // MARK: Reminders ("show more")

    private func messages(_ all: [AgentMessage]) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            SectionHeader(title: app.t("agents.messages.title"), subtitle: app.t("agents.messages.subtitle"))
            if all.isEmpty {
                Text(app.t("agents.messages.empty")).font(.subheadline).foregroundStyle(Color.mutedInk).pyxisCard()
            } else {
                ShowMoreList(all, name: "messages", spacing: 10) { m in MessageCard(m: m) }
                if all.contains(where: { $0.delivery == "outbox" }) {
                    Text(app.t("agents.messages.outboxNote")).font(.footnote).foregroundStyle(Color.mutedInk)
                }
            }
        }
    }
}

private struct AgentCard: View {
    @Environment(AppModel.self) private var app
    let a: AgentSummary
    let onHistory: () -> Void
    @State private var open = false

    var body: some View {
        let name = app.t("plan.agent.\(a.agent)")
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .top, spacing: 12) {
                Text(verbatim: String(name.prefix(1)))
                    .font(.headline)
                    .foregroundStyle(Color.verdigrisDeep)
                    .frame(width: 40, height: 40)
                    .background(Color.accentSoft, in: Circle())
                    .accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 2) {
                    Text(name).font(.headline).foregroundStyle(Color.ink)
                    Text(app.t("agents.role.\(a.agent)")).font(.subheadline).foregroundStyle(Color.mutedInk)
                }
            }
            HStack(spacing: 6) {
                Pill(text: "\(app.t("agents.count.executed")) \(a.counts.executed)")
                Pill(text: "\(app.t("agents.count.proposed")) \(a.counts.proposed)",
                     fill: a.counts.proposed > 0 ? .carobSoft : .limestoneDeep,
                     foreground: a.counts.proposed > 0 ? .carobDeep : .mutedInk)
                if a.counts.rejected > 0 {
                    Pill(text: "\(app.t("agents.count.rejected")) \(a.counts.rejected)", fill: .limestoneDeep, foreground: .mutedInk)
                }
            }
            Text(a.addedCents > 0 ? app.t("agents.card.added", app.money(a.addedCents)) : app.t("agents.card.addedNone"))
                .font(.footnote).foregroundStyle(a.addedCents > 0 ? Color.verdigrisDeep : Color.mutedInk)
            Text(a.lastActivityAt.map { app.t("agents.card.last", Fmt.dateTime($0, app.lang)) } ?? app.t("agents.card.idle"))
                .font(.footnote).foregroundStyle(Color.mutedInk)
            DisclosureGroup(isExpanded: $open) {
                VStack(alignment: .leading, spacing: 6) {
                    scope("agents.watchesLabel", "agents.watches.\(a.agent)")
                    scope("agents.canLabel", "agents.can.\(a.agent)")
                    scope("agents.neverLabel", "agents.never.\(a.agent)")
                }
                .padding(.top, 6)
            } label: {
                Text(app.t("agents.card.scope")).font(.subheadline.weight(.semibold))
            }
            .tint(.verdigrisDeep)
            Button(app.t("agents.card.history"), action: onHistory)
                .font(.subheadline.weight(.semibold))
                .frame(minHeight: Metrics.minTap)
        }
        .pyxisCard()
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("agent.\(a.agent)")
    }

    private func scope(_ label: String, _ text: String) -> some View {
        Text("\(Text(app.t(label)).fontWeight(.semibold)) \(app.t(text))")
            .font(.footnote)
            .foregroundStyle(Color.ink)
            .fixedSize(horizontal: false, vertical: true)
    }
}

private struct HistoryRow: View {
    @Environment(AppModel.self) private var app
    let p: HistoryProposal

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 6) {
                Pill(text: app.t("plan.agent.\(p.agent)"), fill: .limestoneDeep, foreground: .mutedInk)
                statusPill
                Spacer()
                if p.impactCents != 0 {
                    Text(app.money(p.impactCents, sign: true)).font(.subheadline.weight(.semibold)).monospacedDigit()
                        .foregroundStyle(Color.verdigrisDeep)
                }
            }
            Text(app.t.pick(p.title, p.titleEl)).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
            Text(app.t.pick(p.rationale, p.rationaleEl)).font(.footnote).foregroundStyle(Color.mutedInk).lineLimit(3)
            Text(timeLine).font(.caption).foregroundStyle(Color.mutedInk)
        }
        .pyxisCard(padding: 12)
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier("historyRow")
    }

    private var statusPill: some View {
        switch p.status {
        case "executed": Pill(text: app.t("agents.status.executed"))
        case "proposed": Pill(text: app.t("agents.status.proposed"), fill: .carobSoft, foreground: .carobDeep)
        case "failed": Pill(text: app.t("agents.status.failed"), fill: .shortfallSoft, foreground: .shortfall)
        case "approved": Pill(text: app.t("agents.status.approved"))
        default: Pill(text: app.t("agents.status.rejected"), fill: .limestoneDeep, foreground: .mutedInk)
        }
    }

    private var timeLine: String {
        if let t = p.executedAt { return app.t("agents.time.executed", Fmt.dateTime(t, app.lang)) }
        if let t = p.decidedAt {
            return app.t(p.status == "rejected" ? "agents.time.rejected" : "agents.time.approved", Fmt.dateTime(t, app.lang))
        }
        return app.t("agents.time.created", Fmt.dateTime(p.createdAt, app.lang))
    }
}

private struct MessageCard: View {
    @Environment(AppModel.self) private var app
    let m: AgentMessage
    @State private var open = false

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Text(app.t("agents.messages.label", m.customer)).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                Spacer()
                Pill(text: app.t("agents.messages.lang.\(m.language == "el" ? "el" : "en")"), fill: .limestoneDeep, foreground: .mutedInk)
            }
            Text(app.t("agents.messages.meta", m.invoiceNumber, app.money(m.amountCents), String(m.daysOverdue)))
                .font(.footnote).foregroundStyle(Color.mutedInk)
            Pill(text: app.t("agents.messages.delivery.\(m.delivery)"),
                 fill: m.delivery == "draft" ? .carobSoft : .accentSoft,
                 foreground: m.delivery == "draft" ? .carobDeep : .verdigrisDeep)
            if let to = m.to {
                Text("\(app.t("agents.messages.to")): \(to)").font(.footnote).foregroundStyle(Color.ink)
            }
            Text("\(app.t("agents.messages.subject")): \(m.subject)").font(.footnote.weight(.semibold)).foregroundStyle(Color.ink)
            Text(m.body).font(.footnote).foregroundStyle(Color.ink).lineLimit(open ? nil : 3)
            Button(open ? app.t("agents.messages.less") : app.t("agents.messages.more")) { withAnimation { open.toggle() } }
                .font(.footnote.weight(.semibold))
                .frame(minHeight: Metrics.minTap)
        }
        .pyxisCard(padding: 12)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("messageCard")
    }
}
