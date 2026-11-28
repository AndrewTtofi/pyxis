// The path to a goal (GET /personal/goals/{id}/path, web/components/goals/goal-path.tsx): how much and by when,
// whether it fits, the date with and without the path, then numbered steps with who helps (Bank of Cyprus,
// Pyxis, Jinius). The next step is open with its one main button; the others are one line each and open on tap.
// Anything that moves money or contacts someone asks "Do this now?" first, and the API audits it. CC BY-SA 4.0.
import SwiftUI

struct GoalPathView: View {
    @Environment(AppModel.self) private var app

    var body: some View {
        Page(title: app.t("path.nav"), subtitle: app.t("path.subtitle")) {
            if let id = app.goalPathId {
                Loaded({ try await $0.get("/personal/goals/\(id)/path", as: GoalPath.self) }) { p, reload in
                    GoalPathContent(p: p, reload: reload)
                }
                .id(id)
            } else {
                VStack(alignment: .leading, spacing: 10) {
                    Text(app.t("path.missing")).font(.body).foregroundStyle(Color.ink)
                    NavigationLink(app.t("path.pick"), value: Route.bigGoals)
                        .font(.body.weight(.semibold))
                        .frame(minHeight: Metrics.minTap)
                }
                .pyxisCard()
            }
        }
    }
}

/// "See your step-by-step path": the link under every goal (Save's savings goals, the home and car goals).
struct GoalPathLink: View {
    @Environment(AppModel.self) private var app
    let goalId: Int

    var body: some View {
        Button { app.openGoalPath(goalId) } label: {
            Label(app.t("path.cta"), systemImage: "point.topleft.down.to.point.bottomright.curvepath")
                .font(.subheadline.weight(.semibold))
                .foregroundStyle(Color.verdigrisDeep)
                .frame(maxWidth: .infinity, minHeight: Metrics.minTap, alignment: .leading)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityIdentifier("pathLink.\(goalId)")
    }
}

private struct GoalPathContent: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dynamicTypeSize) private var typeSize
    let p: GoalPath
    let reload: () async -> Void

    var body: some View {
        let name = app.t.pick(p.name, p.nameEl)
        VStack(alignment: .leading, spacing: 20) {
            VStack(alignment: .leading, spacing: 12) {
                Text(app.t("path.title", name))
                    .font(.title3.weight(.bold)).foregroundStyle(Color.ink)
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityAddTraits(.isHeader)
                    .accessibilityIdentifier("pathTitle")
                ProgressView(value: Double(min(p.savedCents, p.targetCents)), total: Double(max(p.targetCents, 1)))
                    .tint(p.affordableWithPath ? Color.verdigris : Color.carob)
                    .accessibilityLabel(name)
                    .accessibilityValue(app.t("path.saved", app.money(p.savedCents), app.money(p.targetCents)))
                ViewThatFits(in: .horizontal) {
                    HStack {
                        Text(app.t("path.saved", app.money(p.savedCents), app.money(p.targetCents)))
                        Spacer(minLength: 8)
                        Text(app.t("path.steps", String(p.done), String(p.total))).accessibilityIdentifier("pathProgress")
                    }
                    VStack(alignment: .leading, spacing: 2) {
                        Text(app.t("path.saved", app.money(p.savedCents), app.money(p.targetCents)))
                        Text(app.t("path.steps", String(p.done), String(p.total)))
                    }
                }
                .font(.subheadline).monospacedDigit().foregroundStyle(Color.mutedInk)
                Text(app.t.pick(p.headlineEn, p.headlineEl))
                    .font(.body).foregroundStyle(Color.ink)
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityIdentifier("pathHeadline")
                dates
                if p.kind == "simple" {
                    Text(app.t("path.byDate", app.date(p.targetDate, .monthYear)))
                        .font(.subheadline).foregroundStyle(Color.mutedInk)
                }
                VStack(alignment: .leading, spacing: 6) {
                    StatusPill(text: app.t(p.fit == "ok" ? "path.fits" : p.fit == "soon" ? "path.tight" : "path.noFit"),
                               tone: p.fit == "ok" ? .good : p.fit == "soon" ? .warn : .bad)
                    Text(app.t.pick(p.affordableEn, p.affordableEl))
                        .font(.body).foregroundStyle(Color.ink)
                        .fixedSize(horizontal: false, vertical: true)
                        .accessibilityIdentifier("pathAfford")
                }
            }
            .pyxisCard()
            .accessibilityElement(children: .contain)

            VStack(alignment: .leading, spacing: 10) {
                SectionHeader(title: app.t("path.list"))
                ForEach(p.steps) { s in PathStepCard(s: s, reload: reload) }
            }

            Text(app.t.pick(p.indicativeEn, p.indicativeEl))
                .font(.footnote).foregroundStyle(Color.mutedInk)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    /// "Without these steps" / "With these steps", side by side; stacked at large text.
    @ViewBuilder
    private var dates: some View {
        let sooner = p.reach.monthsSooner
        let without = DateTile(icon: "calendar.badge.clock", label: app.t("path.without"), iso: p.reach.without, strong: false, id: "pathWithout")
        let with = DateTile(icon: "calendar.badge.checkmark", label: app.t("path.with"), iso: p.reach.with,
                            note: sooner > 0 ? (sooner == 1 ? app.t("path.sooner1") : app.t("path.sooner", String(sooner))) : nil,
                            strong: true, id: "pathWith")
        if typeSize.isAccessibilitySize {
            VStack(spacing: 10) { without; with }
        } else {
            HStack(alignment: .top, spacing: 10) { without; with }
        }
    }
}

private struct DateTile: View {
    @Environment(AppModel.self) private var app
    let icon: String
    let label: String
    let iso: String?
    var note: String?
    let strong: Bool
    let id: String

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Label(label, systemImage: icon)
                .font(.footnote.weight(.medium)).foregroundStyle(Color.ink.opacity(0.8))
                .fixedSize(horizontal: false, vertical: true)
            Text(iso.map { app.date($0, .monthYear) } ?? app.t("path.never"))
                .font(strong ? .title3.weight(.bold) : .headline).monospacedDigit().foregroundStyle(Color.ink)
                .fixedSize(horizontal: false, vertical: true)
            if let note {
                Text(note).font(.footnote.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(12)
        .background(strong ? Color.accentSoft : Color.limestone, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier(id)
    }
}

/// One step: a header row that opens and closes, then how, who helps, the cuts and one main button.
private struct PathStepCard: View {
    @Environment(AppModel.self) private var app
    let s: PathStep
    let reload: () async -> Void
    /// nil until tapped: the next step is open by itself (also after the one before it is done).
    @State private var toggled: Bool?
    @State private var asking = false
    @State private var busy = false
    @State private var showJinius = false
    @State private var listing: MarketListing?
    @State private var error: String?

    private var open: Bool { toggled ?? (s.status == "next") }
    private var done: Bool { s.status == "done" }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            header
            if open { content.padding([.horizontal, .bottom], 14) }
        }
        .background(Color.white, in: RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous)
            .strokeBorder(s.status == "next" ? Color.verdigris : Color.hairline, lineWidth: s.status == "next" ? 2 : 1))
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("pathStep.\(s.id)")
        .confirmDecision(isPresented: $asking, message: confirmMessage, yesID: "confirmPath") {
            Task { await run() }
        }
    }

    private var statusWord: String {
        done ? app.t("path.done") : s.status == "next" ? app.t("path.next") : s.optional ? app.t("path.optional") : app.t("path.later")
    }

    private var whoIcon: String {
        switch s.who {
        case "boc": "building.columns"
        case "jinius": "storefront"
        case "you": "person"
        default: "sparkles"
        }
    }

    private var header: some View {
        Button {
            withAnimation(.easeInOut(duration: 0.2)) { toggled = !open }
        } label: {
            HStack(alignment: .center, spacing: 12) {
                ZStack {
                    Circle().fill(done ? Color.verdigrisDeep : s.status == "next" ? Color.ink : Color.limestoneDeep)
                    if done {
                        Image(systemName: "checkmark").font(.body.weight(.bold)).foregroundStyle(.white)
                    } else {
                        Text(String(s.n)).font(.body.weight(.semibold)).foregroundStyle(s.status == "next" ? .white : Color.ink)
                    }
                }
                .frame(width: 36, height: 36)
                .accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 3) {
                    FlowLayout(spacing: 10, lineSpacing: 2) {
                        Text("\(app.t("path.step", String(s.n))) · \(statusWord)")
                        Label(app.t.pick(s.whoLabel, s.whoLabelEl), systemImage: whoIcon)
                            .fontWeight(.medium).foregroundStyle(Color.ink.opacity(0.8))
                        if s.partner == "jinius" && s.who != "jinius" {
                            Label(app.t("path.source.jinius"), systemImage: "storefront")
                                .fontWeight(.medium).foregroundStyle(Color.ink.opacity(0.8))
                        }
                    }
                    .font(.footnote).foregroundStyle(Color.mutedInk)
                    Text(app.t.pick(s.title, s.titleEl))
                        .font(.body.weight(.semibold))
                        .foregroundStyle(done ? Color.mutedInk : Color.ink)
                        .multilineTextAlignment(.leading)
                        .fixedSize(horizontal: false, vertical: true)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                Image(systemName: "chevron.down")
                    .font(.footnote.weight(.semibold)).foregroundStyle(Color.mutedInk)
                    .rotationEffect(.degrees(open ? 180 : 0))
                    .accessibilityHidden(true)
            }
            .padding(14)
            .frame(minHeight: 56)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(app.t("path.step", String(s.n))), \(statusWord). \(app.t.pick(s.whoLabel, s.whoLabelEl)): \(app.t.pick(s.title, s.titleEl))")
        .accessibilityValue(app.t(open ? "path.a11y.open" : "path.a11y.closed"))
        .accessibilityHint(app.t("path.open", String(s.n)))
        .accessibilityIdentifier("pathStepHeader.\(s.id)")
    }

    @ViewBuilder
    private var content: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(app.t.pick(s.how, s.howEl))
                .font(.body).foregroundStyle(Color.ink)
                .fixedSize(horizontal: false, vertical: true)
            VStack(alignment: .leading, spacing: 3) {
                Text(app.t("path.who")).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                Text(app.t.pick(s.brings, s.bringsEl)).font(.subheadline).foregroundStyle(Color.ink.opacity(0.85))
                    .fixedSize(horizontal: false, vertical: true)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(12)
            .background(Color.limestone, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
            .accessibilityElement(children: .combine)
            if let cuts = s.cuts, !cuts.isEmpty { CutsList(cuts: cuts) }
            if let a = s.action, !done { mainButton(a) }
            if showJinius {
                if let listing {
                    MarketListingCard(x: listing)
                } else {
                    LoadingCard(text: app.t("market.loading"), height: 100)
                }
            }
            if let error { StatusNote(text: app.t("action.failed", error), error: true) }
        }
    }

    @ViewBuilder
    private func mainButton(_ a: PathAction) -> some View {
        let label = app.t.pick(a.label, a.labelEl)
        switch a.kind {
        case "link":
            Button { if let href = a.href { app.navigate(href: href) } } label: {
                Text(label).frame(maxWidth: .infinity)
            }
            .buttonStyle(PrimaryButtonStyle())
            .accessibilityIdentifier("pathAction.\(s.id)")
        case "jinius":
            Button {
                showJinius.toggle()
                if showJinius && listing == nil { Task { await loadListing(a) } }
            } label: {
                Label(showJinius ? app.t("path.jinius.close") : label, systemImage: "storefront").frame(maxWidth: .infinity)
            }
            .buttonStyle(PrimaryButtonStyle())
            .accessibilityIdentifier("pathAction.\(s.id)")
        default:
            Button { asking = true } label: {
                HStack(spacing: 8) {
                    if busy { ProgressView().tint(.white) }
                    Text(busy ? app.t("plan.working") : label)
                }
                .frame(maxWidth: .infinity)
            }
            .buttonStyle(PrimaryButtonStyle())
            .disabled(busy)
            .accessibilityHint(app.t("decision.hint"))
            .accessibilityIdentifier("pathAction.\(s.id)")
        }
    }

    /// The confirm sentence, then the cuts it makes (as on the web dialog).
    private var confirmMessage: String {
        guard let a = s.action else { return "" }
        var text = app.t.pick(a.confirm ?? "", a.confirmEl)
        let open = (s.cuts ?? []).filter { $0.status == "open" }
        if !open.isEmpty {
            text += "\n\n" + open.map { "\(app.t.pick($0.title, $0.titleEl)): \(app.money($0.monthlyCents, precise: true))" }
                .joined(separator: "\n")
        }
        return text
    }

    private func run() async {
        guard let a = s.action, a.kind == "post", let path = a.path else { return }
        busy = true
        error = nil
        defer { busy = false }
        do {
            _ = try await app.api.call(method: "POST", path: path, body: a.body ?? .object([:]))
            app.dataChanged()
            await reload()
        } catch let e as APIError {
            error = e.message(app.lang)
        } catch {
            self.error = error.localizedDescription
        }
    }

    /// The Jinius listing for this step (web: MarketplaceOffers query, max 1), the API's pick first.
    private func loadListing(_ a: PathAction) async {
        guard let q = a.query else { return }
        let found = try? await app.api.get(MarketListingCard<EmptyView>.searchPath(q), as: MarketplaceSearch.self)
        listing = found?.items.first { $0.id == a.listingId } ?? found?.items.first
        if listing == nil { error = app.t("market.none") }
    }
}

/// The cuts behind "free up €Y a month": three shown, the rest one tap away (no long lists).
private struct CutsList: View {
    @Environment(AppModel.self) private var app
    let cuts: [PathCut]

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(app.t("path.cuts")).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
            ShowMoreList(cuts, step: 3, name: "pathCuts", spacing: 0) { c in
                VStack(spacing: 0) {
                    HStack(alignment: .firstTextBaseline, spacing: 10) {
                        Pill(text: app.t(c.source == "jinius" ? "path.source.jinius" : "path.source.pyxis"))
                        Text(app.t.pick(c.title, c.titleEl))
                            .font(.subheadline)
                            .foregroundStyle(c.status == "taken" ? Color.mutedInk : Color.ink)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .fixedSize(horizontal: false, vertical: true)
                        if c.status == "taken" {
                            Label(app.t("path.cut.taken"), systemImage: "checkmark")
                                .font(.subheadline.weight(.semibold)).foregroundStyle(Color.verdigrisDeep)
                        } else {
                            Text(app.t("path.cut.month", app.money(c.monthlyCents, precise: true)))
                                .font(.subheadline.weight(.semibold)).monospacedDigit().foregroundStyle(Color.ink)
                                .multilineTextAlignment(.trailing)
                        }
                    }
                    .padding(.vertical, 8)
                    .accessibilityElement(children: .combine)
                    Divider()
                }
            }
        }
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("pathCuts")
    }
}
