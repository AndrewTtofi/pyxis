// Staff get Pyxis free (GET /staff, POST /staff/invitations): "Every small business brings its
// staff." One main button (invite), a consent step (a phone or email per person, nothing else),
// then each person's invitation (share sheet: WhatsApp, Viber, Mail…) and status. CC BY-SA 4.0.
import SwiftUI

struct StaffView: View {
    @Environment(AppModel.self) private var app
    var body: some View {
        Page(title: app.t("staff.title"), subtitle: app.t("staff.subtitle")) {
            Loaded({ try await $0.get("/staff", as: StaffOverview.self) }) { s, reload in
                StaffContent(s: s, reload: reload)
            }
        }
    }
}

private struct StaffContent: View {
    @Environment(AppModel.self) private var app
    let s: StaffOverview
    let reload: () async -> Void
    @State private var consent = false
    @State private var busy = false
    @State private var error: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            let left = s.people.filter { $0.status == "not_invited" }
            if !left.isEmpty { offer(left) }
            if s.counts.invited > 0 { list }
            // Smart Nicosia: busy city days that need one more pair of hands.
            CityPrepTips(kinds: ["staff"], title: app.t("cityLife.prep.staffTitle"), name: "staffCityTips")
            VStack(alignment: .leading, spacing: 8) {
                Text(app.t("staff.owner.title")).font(.headline).foregroundStyle(Color.ink)
                ForEach(Array((app.lang == .el ? s.ownerBenefit.linesEl : s.ownerBenefit.linesEn).enumerated()), id: \.offset) { _, line in
                    Label(line, systemImage: "checkmark.circle").font(.subheadline).foregroundStyle(Color.ink)
                }
                Text(app.t.pick(s.ownerBenefit.labelEn, s.ownerBenefit.labelEl)).font(.caption).foregroundStyle(Color.mutedInk)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .pyxisCard()
            GuideStepsView(title: app.t("staff.steps"), steps: s.steps)
            if let error { Text(error).font(.footnote).foregroundStyle(Color.shortfall) }
        }
        .sheet(isPresented: $consent) {
            ConsentSheet(s: s) { await reload() }.environment(app)
        }
    }

    private func offer(_ left: [StaffOverview.Person]) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            Label(s.counts.invited == 0 ? app.t.pick(s.offerEn, s.offerEl) : app.t("staff.invite.more"), systemImage: "person.badge.plus")
                .font(.title3.weight(.bold)).foregroundStyle(Color.ink)
            Text(app.t(s.payrollPaid ? "staff.offer.paid" : "staff.offer.unpaid")).font(.body).foregroundStyle(Color.ink)
            Text(app.t("staff.package.title")).font(.subheadline.weight(.semibold))
            PackageListView(pkg: s.package)
            Button { consent = true } label: { Text(app.t("staff.offer.yes")).frame(maxWidth: .infinity) }
                .buttonStyle(PrimaryButtonStyle())
                .accessibilityIdentifier("staffInviteYes")
        }
        .pyxisCard(fill: .accentSoft, stroke: .sea)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("staffOffer")
    }

    private var list: some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionHeader(title: app.t("staff.list.title"), subtitle: app.t("staff.count", String(s.counts.atBoc), String(s.counts.total)))
            ForEach(s.people) { p in
                VStack(alignment: .leading, spacing: 8) {
                    HStack {
                        Text(p.name).font(.body.weight(.semibold)).foregroundStyle(Color.ink)
                        Spacer()
                        Pill(text: app.t("staff.status.\(p.status)"),
                             fill: p.status == "account_opened" ? .verdigris : p.status == "not_invited" ? .limestoneDeep : .accentSoft,
                             foreground: p.status == "account_opened" ? .white : .ink)
                    }
                    if p.bank == "boc" {
                        Text(app.t(p.payrollSwitched ? "staff.bank.switched" : "staff.bank.boc")).font(.footnote).foregroundStyle(Color.mutedInk)
                    }
                    if p.status == "invited", let text = app.lang == .el ? p.textEl : p.textEn {
                        ShareLink(item: text, subject: Text(app.t("staff.subject", s.business))) {
                            Label(app.t("staff.send"), systemImage: "paperplane")
                        }
                        .buttonStyle(SecondaryButtonStyle(tint: .verdigrisDeep))
                        .accessibilityIdentifier("staffShare.\(p.id)")
                    }
                }
                .pyxisCard(padding: 14)
                .accessibilityElement(children: .contain)
                .accessibilityIdentifier("staff.\(p.id)")
            }
            if s.demo && s.counts.joined < s.counts.invited {
                Button {
                    Task {
                        busy = true
                        defer { busy = false }
                        do {
                            let _: StaffOverview = try await app.api.post("/staff/demo-joins")
                            app.dataChanged()
                        } catch { self.error = error.localizedDescription }
                    }
                } label: { Text(app.t("staff.demoJoins")).frame(maxWidth: .infinity) }
                    .buttonStyle(SecondaryButtonStyle())
                    .disabled(busy)
                    .accessibilityIdentifier("staffDemoJoins")
            }
        }
    }
}

private struct ConsentSheet: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dismiss) private var dismiss
    let s: StaffOverview
    let done: () async -> Void
    @State private var contacts: [String: String] = [:]
    @State private var busy = false
    @State private var error: String?

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    Text(app.t("staff.consent.help")).font(.body)
                    ForEach(s.people.filter { $0.status == "not_invited" }) { p in
                        TextField(app.t("staff.consent.contact", p.name), text: Binding(get: { contacts[p.id] ?? "" }, set: { contacts[p.id] = $0 }))
                            .textContentType(.telephoneNumber)
                            .keyboardType(.emailAddress)
                            .autocorrectionDisabled()
                            .textInputAutocapitalization(.never)
                            .frame(minHeight: Metrics.minTap)
                            .accessibilityIdentifier("staffContact.\(p.id)")
                    }
                }
                Section(app.t("staff.consent.shared")) {
                    ForEach(app.lang == .el ? s.sharedEl : s.sharedEn, id: \.self) { Text($0) }
                    Text(app.t.pick(s.notSharedEn, s.notSharedEl)).font(.footnote).foregroundStyle(Color.mutedInk)
                }
            }
            .safeAreaInset(edge: .bottom) {
                VStack(spacing: 6) {
                    if let error { Text(error).font(.footnote).foregroundStyle(Color.shortfall) }
                    Button { Task { await send() } } label: {
                        if busy { ProgressView().tint(.white) } else { Text(app.t("staff.consent.send")).frame(maxWidth: .infinity) }
                    }
                    .buttonStyle(PrimaryButtonStyle())
                    .disabled(busy)
                    .accessibilityIdentifier("staffInviteSend")
                }
                .padding(Metrics.gutter)
                .background(.bar)
            }
            .navigationTitle(app.t("staff.consent.title"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button(app.t("staff.offer.notNow")) { dismiss() } } }
        }
    }

    private func send() async {
        let people = contacts.compactMap { k, v in
            v.trimmingCharacters(in: .whitespaces).isEmpty ? nil : StaffInviteBody.Person(id: k, contact: v.trimmingCharacters(in: .whitespaces))
        }
        guard !people.isEmpty else { error = app.t("staff.consent.none"); return }
        busy = true
        defer { busy = false }
        do {
            let _: StaffOverview = try await app.api.post("/staff/invitations", StaffInviteBody(people: people, lang: app.lang.rawValue))
            app.dataChanged()
            await done()
            dismiss()
        } catch {
            self.error = (error as? APIError)?.message(app.lang) ?? error.localizedDescription
        }
    }
}

/// "Your 6 staff could bank with Bank of Cyprus for free. Invite them?" (business overview).
struct StaffNudge: View {
    @Environment(AppModel.self) private var app
    @State private var s: StaffOverview?
    var body: some View {
        Group {
            if let s, s.counts.invited < s.counts.total {
                NavigationLink(value: Route.staff) {
                    PyxisSuggestsRow(text: app.t("staff.nudge", String(s.counts.total)))
                }
                .buttonStyle(.plain)
                .accessibilityIdentifier("staffNudge")
            }
        }
        .task(id: app.dataVersion) { s = try? await app.api.get("/staff") }
    }
}
