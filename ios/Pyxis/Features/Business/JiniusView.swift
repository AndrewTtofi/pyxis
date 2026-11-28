// "Through Jinius" (web /jinius, web/components/jinius/*): New customers (opportunities, first) · Invoices
// (sent / paid / not due / overdue, public-sector invoices with the 20-day promise) · Suppliers (invitations,
// then tenders and supplier counts behind "More details") · Your shop (the Marketplace draft and orders).
// Jinius has no public API yet: every part is labelled "mock" as on the web. CC BY-SA 4.0.
import SwiftUI

struct JiniusView: View {
    @Environment(AppModel.self) private var app
    @State private var tab = "opportunities"

    var body: some View {
        Page(title: app.t("jinius.page.title"), subtitle: app.t("jinius.page.subtitle")) {
            PageTabs(label: app.t("jinius.tabs"), items: [
                TabItem(id: "opportunities", title: app.t("jinius.tab.opportunities")),
                TabItem(id: "invoices", title: app.t("jinius.tab.invoices")),
                TabItem(id: "suppliers", title: app.t("jinius.tab.suppliers")),
                TabItem(id: "shop", title: app.t("jinius.tab.shop")),
            ], selection: $tab, name: "jiniusTab")
            switch tab {
            case "invoices": JiniusInvoicesTab()
            case "suppliers": JiniusSuppliersTab()
            case "shop": JiniusShopTab()
            default: OpportunitiesSection(shown: 3, showHeader: false)
            }
        }
        .onAppear { if let t = app.tabRequest.removeValue(forKey: "jinius") { tab = t } }
        .onChange(of: app.tabRequest) { if let t = app.tabRequest.removeValue(forKey: "jinius") { tab = t } }
    }
}

// MARK: Invoices

private struct JiniusInvoicesTab: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        Loaded({ try await $0.get("/jinius/activity", as: JiniusActivity.self) }) { a, _ in
            VStack(alignment: .leading, spacing: 18) {
                MockBadge()
                invoices(a.invoices)
                publicSector(a.publicSector)
            }
        }
    }

    private func count(_ n: Int) -> String { n == 1 ? app.t("jinius.inv.count1") : app.t("jinius.inv.count", String(n)) }

    private func invoices(_ i: JiniusActivity.Invoices) -> some View {
        let columns = Array(repeating: GridItem(.flexible(), spacing: 10, alignment: .top), count: typeSize.isAccessibilitySize ? 1 : 2)
        return VStack(alignment: .leading, spacing: 10) {
            Text(app.t("jinius.inv.title")).font(.title3.weight(.bold)).foregroundStyle(Color.ink).accessibilityAddTraits(.isHeader)
            LazyVGrid(columns: columns, spacing: 10) {
                tile(app.t("jinius.inv.sent"), app.money(i.sentCents), count(i.sent), id: "sent")
                tile(app.t("jinius.inv.paid"), app.money(i.paidCents), count(i.paid), id: "paid")
                tile(app.t("jinius.inv.open"), app.money(i.openCents), count(i.open), id: "open")
                tile(app.t("jinius.inv.overdue"), app.money(i.overdueCents), count(i.overdue), id: "overdue",
                     late: i.overdue > 0)
            }
        }
    }

    private func tile(_ label: String, _ value: String, _ sub: String, id: String, late: Bool = false) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            if late {
                // Status is never colour alone: the overdue tile carries the "Act now" symbol and word.
                StatusPill(text: label, tone: .bad)
            } else {
                Text(label).font(.subheadline).foregroundStyle(Color.mutedInk)
            }
            Text(value).font(.title2.weight(.bold)).monospacedDigit()
                .foregroundStyle(late ? Color.shortfall : Color.ink)
            Text(sub).font(.footnote).foregroundStyle(Color.mutedInk)
        }
        .frame(maxWidth: .infinity, minHeight: 96, alignment: .topLeading)
        .pyxisCard(padding: 12)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(label)
        .accessibilityValue("\(value), \(sub)")
        .accessibilityIdentifier("jiniusInv.\(id)")
    }

    private func publicSector(_ ps: JiniusActivity.PublicSector) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionHeader(title: app.t("jinius.public.title"), subtitle: app.t("jinius.public.subtitle", String(ps.payDays)))
            ForEach(ps.nudges) { n in
                Label(app.t("jinius.public.nudge", app.t.pick(n.title, n.titleEl)), systemImage: "sparkles")
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(Color.verdigrisDeep)
                    .pyxisCard(padding: 12, fill: .accentSoft, stroke: .clear)
            }
            if ps.invoices.isEmpty {
                Text(app.t("jinius.public.none")).font(.subheadline).foregroundStyle(Color.mutedInk).pyxisCard()
            } else {
                ShowMoreList(ps.invoices, step: 3, name: "publicInvoices", spacing: 8) { inv in
                    publicRow(inv, payDays: ps.payDays)
                }
            }
        }
    }

    private func publicRow(_ inv: JiniusActivity.PublicInvoice, payDays: Int) -> some View {
        let unpaid = inv.paidDate == nil
        let tone: StatusTone = unpaid ? .waiting : (inv.withinPromise == true ? .good : .warn)
        let state = inv.daysToPay.map { app.t("jinius.public.paidIn", String($0)) }
            ?? app.t("jinius.public.promise", app.date(inv.promiseDate, .dayMonth), String(payDays))
        return VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline) {
                Text("\(inv.customerName) · \(inv.number)").font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                    .fixedSize(horizontal: false, vertical: true)
                Spacer(minLength: 8)
                Text(app.money(inv.amountCents)).font(.subheadline.weight(.semibold)).monospacedDigit().foregroundStyle(Color.ink)
            }
            Text(app.t("jinius.public.issued", app.date(inv.issueDate), app.date(inv.dueDate)))
                .font(.footnote).foregroundStyle(Color.mutedInk)
            StatusPill(text: state, tone: tone)
        }
        .pyxisCard(padding: 12)
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier("publicInvoice")
    }
}

// MARK: Suppliers

private struct JiniusSuppliersTab: View {
    @Environment(AppModel.self) private var app
    @State private var confirming: JiniusSupplier?
    @State private var busy: String?
    @State private var error: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            Loaded({ try await $0.get("/jinius/suppliers", as: JiniusSuppliers.self) }) { data, reload in
                invites(data, reload: reload)
            }
            DetailsDisclosure(title: app.t("jinius.tab.suppliersMore"), identifier: "jiniusNumbers") {
                Loaded({ try await $0.get("/jinius/activity", as: JiniusActivity.self) }) { a, _ in
                    numbers(a)
                }
            }
        }
    }

    @ViewBuilder
    private func invites(_ data: JiniusSuppliers, reload: @escaping () async -> Void) -> some View {
        let off = data.items.filter { $0.status != "on_jinius" }
        VStack(alignment: .leading, spacing: 12) {
            SectionHeader(title: app.t("jinius.invite.title"), subtitle: app.t("jinius.invite.subtitle"))
            MockBadge()
            if off.isEmpty {
                Text(app.t("jinius.invite.none")).font(.body).foregroundStyle(Color.ink).pyxisCard()
            } else {
                ShowMoreList(off, step: 3, name: "invites") { s in card(s) }
            }
            if let error { StatusNote(text: app.t("jinius.failed", error), error: true) }
            if data.onJinius > 0 {
                Text(data.onJinius == 1 ? app.t("jinius.invite.onJinius1") : app.t("jinius.invite.onJinius", String(data.onJinius)))
                    .font(.footnote).foregroundStyle(Color.mutedInk)
            }
        }
        .confirmDecision(item: $confirming, yesID: "confirmInvite", message: { s in
            app.t("jinius.invite.confirm", s.name, s.email ?? "")
        }) { s in
            Task { await act(s, "invite", reload: reload) }
        }
    }

    private func card(_ s: JiniusSupplier) -> some View {
        let el = app.lang == .el
        let title = (el ? s.titleEl : s.title) ?? s.name
        let status: (String, StatusTone)? = switch s.status {
        case "invited": (app.t("jinius.invite.invited", s.invitedAt.map { app.date($0) } ?? ""), .good)
        case "dismissed": (app.t("jinius.invite.dismissed"), .info)
        default: nil
        }
        return DecisionCard(
            source: .jinius,
            title: title,
            benefit: app.t("jinius.invite.openBills", app.money(s.openCents)),
            status: status,
            primary: s.status == "invited" ? nil : app.t("jinius.invite.send"),
            primaryIcon: "paperplane",
            primaryID: "invite.\(s.supplierId)",
            primaryHint: app.t("decision.hint"),
            busy: busy == s.supplierId,
            disabled: busy != nil,
            notNowID: "inviteNotNow.\(s.supplierId)",
            onPrimary: { confirming = s },
            onNotNow: s.status == "proposed" ? ({ Task { await act(s, "dismiss", reload: {}) } } as () -> Void) : nil
        ) {
            DetailsDisclosure(title: app.t("jinius.invite.preview"), identifier: "invitePreview.\(s.supplierId)") {
                VStack(alignment: .leading, spacing: 6) {
                    if let r = el ? s.rationaleEl : s.rationale { Text(r).foregroundStyle(Color.ink) }
                    if let email = s.email { Text(app.t("jinius.invite.to", email)).foregroundStyle(Color.mutedInk) }
                    if let subject = el ? s.subjectEl : s.subject {
                        Text(app.t("jinius.invite.subject", subject)).fontWeight(.semibold).foregroundStyle(Color.ink)
                    }
                    if let m = el ? s.messageEl : s.message { Text(m).foregroundStyle(Color.ink) }
                }
                .font(.subheadline)
                .fixedSize(horizontal: false, vertical: true)
            }
        }
        .accessibilityIdentifier("inviteCard.\(s.supplierId)")
    }

    private func act(_ s: JiniusSupplier, _ what: String, reload: @escaping () async -> Void) async {
        busy = s.supplierId
        error = nil
        defer { busy = nil }
        do {
            let _: JSONValue = try await app.api.post("/jinius/suppliers/\(s.supplierId)/\(what)")
            app.dataChanged()
            await reload()
        } catch let e as APIError {
            error = e.message(app.lang)
        } catch {
            self.error = error.localizedDescription
        }
    }

    private func numbers(_ a: JiniusActivity) -> some View {
        VStack(alignment: .leading, spacing: 14) {
            VStack(alignment: .leading, spacing: 8) {
                Text(app.t("jinius.tenders.title")).font(.headline).foregroundStyle(Color.ink)
                KeyValueRow(label: app.t("jinius.tenders.requested"), value: String(a.tenders.requested))
                KeyValueRow(label: app.t("jinius.tenders.waiting"), value: String(a.tenders.waiting))
                KeyValueRow(label: app.t("jinius.tenders.repliesIn"), value: String(a.tenders.repliesIn))
                KeyValueRow(label: app.t("jinius.tenders.awarded"), value: String(a.tenders.awarded))
                if a.tenders.awardedYearCents > 0 {
                    Text(app.t("jinius.tenders.saving", app.money(a.tenders.awardedYearCents)))
                        .font(.subheadline).foregroundStyle(Color.verdigrisDeep)
                }
                NavigationLink(value: Route.offers) {
                    Label(app.t("jinius.tenders.open"), systemImage: "chevron.right")
                        .labelStyle(TrailingIconLabel())
                        .font(.body.weight(.semibold))
                        .foregroundStyle(Color.verdigrisDeep)
                        .frame(minHeight: Metrics.minTap)
                }
                .accessibilityIdentifier("jiniusOpenOffers")
            }
            .pyxisCard(padding: 12)
            VStack(alignment: .leading, spacing: 8) {
                Text(app.t("jinius.suppliers.title")).font(.headline).foregroundStyle(Color.ink)
                KeyValueRow(label: app.t("jinius.suppliers.on"), value: String(a.suppliers.onJinius))
                KeyValueRow(label: app.t("jinius.suppliers.invited"), value: String(a.suppliers.invited))
                KeyValueRow(label: app.t("jinius.suppliers.toInvite"), value: String(a.suppliers.toInvite))
            }
            .pyxisCard(padding: 12)
        }
    }
}

// MARK: Your shop (Jinius Marketplace)

private struct JiniusShopTab: View {
    @Environment(AppModel.self) private var app
    @State private var confirming = false
    @State private var busy = false
    @State private var error: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            Loaded({ try await $0.get("/jinius/activity", as: JiniusActivity.self) }) { a, _ in
                orders(a.marketplace)
            }
            Loaded({ try await $0.get("/jinius/shop", as: JiniusShop.self) }) { data, reload in
                shop(data, reload: reload)
            }
        }
    }

    private func orders(_ m: JiniusActivity.Marketplace) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(app.t("jinius.market.title")).font(.subheadline).foregroundStyle(Color.mutedInk)
            Text(app.money(m.ordersCents)).font(.title.weight(.bold)).monospacedDigit().foregroundStyle(Color.ink)
            Text(app.t("jinius.market.orders", String(m.orders), String(m.days))).font(.subheadline).foregroundStyle(Color.ink)
            Text(m.shopStatus != nil ? app.t("jinius.market.shopDraft", String(m.shopProducts)) : app.t("jinius.market.noShop"))
                .font(.footnote).foregroundStyle(Color.mutedInk)
        }
        .pyxisCard()
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier("marketplaceOrders")
    }

    @ViewBuilder
    private func shop(_ data: JiniusShop, reload: @escaping () async -> Void) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            SectionHeader(title: app.t("jinius.shop.title"), subtitle: app.t("jinius.shop.subtitle"))
            MockBadge()
            if let shop = data.shop {
                preview(shop)
            } else {
                DecisionCard(
                    source: .jinius,
                    title: app.t("jinius.shop.cta"),
                    benefit: app.t("jinius.shop.products", String(data.draft.products.count)),
                    primary: app.t("jinius.shop.create"),
                    primaryIcon: "storefront",
                    primaryID: "createShop",
                    primaryHint: app.t("decision.hint"),
                    busy: busy,
                    onPrimary: { confirming = true }
                ) {
                    DetailsDisclosure {
                        VStack(alignment: .leading, spacing: 6) {
                            Text(app.t("jinius.shop.ctaNote"))
                            ForEach(data.draft.products) { p in
                                KeyValueRow(label: app.t.pick(p.name, p.nameEl), value: app.money(p.priceCents, precise: true))
                            }
                        }
                        .font(.subheadline)
                        .foregroundStyle(Color.ink)
                        .fixedSize(horizontal: false, vertical: true)
                    }
                }
                .confirmDecision(isPresented: $confirming,
                                 message: app.t("jinius.shop.confirm", String(data.draft.products.count)),
                                 yesID: "confirmShop") {
                    Task { await create(reload: reload) }
                }
            }
            if let error { StatusNote(text: app.t("jinius.failed", error), error: true) }
        }
    }

    private func preview(_ shop: JiniusShop.Shop) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            VStack(alignment: .leading, spacing: 4) {
                Text(app.t("jinius.shop.label")).font(.caption.weight(.semibold)).foregroundStyle(.white.opacity(0.85))
                Text(app.t.pick(shop.name, shop.nameEl)).font(.title3.weight(.bold)).foregroundStyle(.white)
                Text(shop.city).font(.subheadline).foregroundStyle(.white.opacity(0.85))
                Label(app.t("jinius.shop.status.\(shop.status)"), systemImage: shop.status == "live" ? "checkmark.circle.fill" : "clock.fill")
                    .font(.footnote.weight(.semibold))
                    .foregroundStyle(.white)
                    .padding(.horizontal, 10).padding(.vertical, 4)
                    .background(.white.opacity(0.18), in: Capsule())
                    .accessibilityLabel(app.t("a11y.status", app.t("jinius.shop.status.\(shop.status)")))
                    .padding(.top, 4)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(14)
            .background(Color.ink)
            VStack(spacing: 0) {
                ShowMoreList(shop.products, step: 3, name: "shopProducts", spacing: 0) { p in
                    HStack(spacing: 12) {
                        Image(systemName: "bag").foregroundStyle(Color.copper).frame(width: 32, height: 32)
                            .background(Color.limestone, in: RoundedRectangle(cornerRadius: 8)).accessibilityHidden(true)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(app.t.pick(p.name, p.nameEl)).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                                .fixedSize(horizontal: false, vertical: true)
                            Text("\(app.money(p.priceCents, precise: true)) \(app.t("jinius.shop.per", app.t.pick(p.unit, p.unitEl)))")
                                .font(.footnote).monospacedDigit().foregroundStyle(Color.mutedInk)
                        }
                        Spacer(minLength: 0)
                    }
                    .padding(.vertical, 10)
                    .accessibilityElement(children: .combine)
                }
                .padding(.horizontal, 14)
                .padding(.vertical, 6)
            }
        }
        .background(Color.white)
        .clipShape(RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous).strokeBorder(Color.hairline))
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("shopPreview")
    }

    private func create(reload: @escaping () async -> Void) async {
        busy = true
        error = nil
        defer { busy = false }
        do {
            let _: JSONValue = try await app.api.post("/jinius/shop")
            app.dataChanged()
            await reload()
        } catch let e as APIError {
            error = e.message(app.lang)
        } catch {
            self.error = error.localizedDescription
        }
    }
}
