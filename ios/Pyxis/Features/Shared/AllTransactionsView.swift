// All transactions, business and personal (GET /transactions, docs/transactions-api.md; web
// web/components/transactions/all-transactions.tsx): type chips with counts, search, sort, "More filters" (category,
// account, dates, in / out, only the ones I changed), the totals for what you see, one page at a time, and a tap on a
// row to change its category (just this one or "Always for <name>"), with Undo and "Back to Pyxis's choice". Every
// change is audited by the API. The CSV export goes to the share sheet. CC BY-SA 4.0.
import SwiftUI

struct AllTransactionsView: View {
    @Environment(AppModel.self) private var app
    let workspace: String
    @State private var filters = TxFilters()
    @State private var search = ""
    @State private var page = 1
    @State private var data: TxPage?
    @State private var failed: String?
    @State private var loading = false
    @State private var editing: TxItem?
    @State private var moreOpen = false
    @State private var notice: Notice?
    @State private var csvURL: URL?
    @State private var exporting = false

    private let pageSize = 10
    private var personal: Bool { workspace == "personal" }

    struct Notice: Equatable {
        let text: String
        var undo: TxUndo?
    }

    var body: some View {
        Page(title: app.t("allTx.title"), subtitle: app.t(personal ? "allTx.subtitle.personal" : "allTx.subtitle")) {
            if let data {
                chips(data)
                searchField
                controls(data)
                if let notice { noticeView(notice) }
                totals(data.summary)
                list(data)
                exportButton
            } else if let failed {
                LoadErrorView(message: failed) { Task { await load() } }
            } else {
                LoadingCard(text: app.t("p.loading"), height: 240)
            }
        }
        .task(id: "\(filters.query(workspace: workspace, page: page, pageSize: pageSize))-\(app.dataVersion)") { await load() }
        .task(id: search) {
            // The search waits for a short pause in typing.
            try? await Task.sleep(for: .milliseconds(350))
            guard !Task.isCancelled, search.trimmingCharacters(in: .whitespaces) != filters.q else { return }
            update { $0.q = search.trimmingCharacters(in: .whitespaces) }
        }
        .sheet(item: $editing) { tx in
            if let data {
                CategoryEditor(workspace: workspace, tx: tx, categories: data.categories) { change, text, undo in
                    editing = nil
                    notice = Notice(text: text, undo: undo)
                    replace(change.item)
                    app.dataChanged()
                }
                .environment(app)
                .environment(\.locale, app.lang.locale)
            }
        }
        .sheet(isPresented: $moreOpen) {
            if let data {
                MoreFiltersSheet(filters: filters, categories: data.categories, accounts: data.accounts, personal: personal) { f in
                    moreOpen = false
                    update { $0 = f }
                }
                .environment(app)
                .environment(\.locale, app.lang.locale)
            }
        }
        .sheet(item: Binding(get: { csvURL.map(SharedFile.init) }, set: { if $0 == nil { csvURL = nil } })) { file in
            ShareSheet(items: [file.url])
        }
    }

    // MARK: Filters

    private func update(_ change: (inout TxFilters) -> Void) {
        var f = filters
        change(&f)
        guard f != filters else { return }
        filters = f
        page = 1
        notice = nil
    }

    private func label(_ k: TxKind) -> String { app.t.pick(k.label, k.labelEl) }
    private func label(_ g: TxSummary.Group) -> String { app.t.pick(g.label, g.labelEl) }

    private func chips(_ d: TxPage) -> some View {
        let shown = d.summary.byType.filter { $0.count > 0 || $0.key == filters.type }
        return ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                chip(nil, app.t("allTx.type.all"), count: nil)
                ForEach(shown) { g in chip(g.key, label(g), count: g.count) }
            }
            .padding(.vertical, 2)
        }
        .accessibilityElement(children: .contain)
        .accessibilityLabel(app.t("allTx.types"))
        .accessibilityIdentifier("txTypes")
    }

    private func chip(_ key: String?, _ title: String, count: Int?) -> some View {
        let on = filters.type == key
        return Button { update { $0.type = key } } label: {
            HStack(spacing: 6) {
                Text(title)
                if let count {
                    Text(Fmt.number(Double(count), app.lang)).monospacedDigit()
                        .font(.caption.weight(.bold))
                        .padding(.horizontal, 6).padding(.vertical, 1)
                        .background(on ? Color.white : Color.limestoneDeep, in: Capsule())
                        .foregroundStyle(Color.ink)
                }
            }
            .font(.subheadline.weight(.semibold))
            .padding(.horizontal, 14).frame(minHeight: Metrics.minTap)
            .foregroundStyle(on ? Color.white : Color.ink)
            .background(on ? Color.ink : Color.white, in: Capsule())
            .overlay(Capsule().strokeBorder(on ? Color.ink : Color.hairline))
            .contentShape(Capsule())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(title)
        .accessibilityValue(count.map { app.t("tabs.count", String($0)) } ?? "")
        .accessibilityAddTraits(on ? .isSelected : [])
        .accessibilityIdentifier("txType.\(key ?? "all")")
    }

    private var searchField: some View {
        HStack(spacing: 8) {
            Image(systemName: "magnifyingglass").foregroundStyle(Color.mutedInk).accessibilityHidden(true)
            TextField(app.t("allTx.searchPlaceholder"), text: $search)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
                .submitLabel(.search)
                .onSubmit { update { $0.q = search.trimmingCharacters(in: .whitespaces) } }
                .accessibilityLabel(app.t("allTx.search"))
                .accessibilityIdentifier("txSearch")
            if !search.isEmpty {
                Button { search = "" } label: {
                    Image(systemName: "xmark.circle.fill").foregroundStyle(Color.mutedInk)
                        .frame(width: Metrics.minTap, height: Metrics.minTap)
                }
                .accessibilityLabel(app.t("allTx.clearSearch"))
            }
        }
        .padding(.horizontal, 12)
        .frame(minHeight: Metrics.minTap)
        .background(Color.white, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 12, style: .continuous).strokeBorder(Color.hairline))
    }

    private func controls(_ d: TxPage) -> some View {
        let current = "\(filters.sort)-\(filters.order)"
        let sortMenu = Menu {
            Picker(app.t("allTx.sort"), selection: Binding(get: { current }, set: { v in
                let parts = v.split(separator: "-").map(String.init)
                if parts.count == 2 { update { $0.sort = parts[0]; $0.order = parts[1] } }
            })) {
                ForEach(TxFilters.sorts.indices, id: \.self) { i in let s = TxFilters.sorts[i]
                    Text(app.t("allTx.sort.\(s.sort)-\(s.order)")).tag("\(s.sort)-\(s.order)")
                }
            }
        } label: {
            Label(app.t("allTx.sort.\(current)"), systemImage: "arrow.up.arrow.down")
                .font(.subheadline.weight(.semibold))
                .frame(maxWidth: .infinity, minHeight: Metrics.minTap)
        }
        .buttonStyle(SecondaryButtonStyle())
        .accessibilityLabel(app.t("allTx.sort"))
        .accessibilityValue(app.t("allTx.sort.\(current)"))
        .accessibilityIdentifier("txSort")
        let more = Button { moreOpen = true } label: {
            Label(filters.moreCount > 0 ? app.t("allTx.moreActive", String(filters.moreCount)) : app.t("allTx.more"),
                  systemImage: "line.3.horizontal.decrease.circle")
                .font(.subheadline.weight(.semibold))
                .frame(maxWidth: .infinity, minHeight: Metrics.minTap)
        }
        .buttonStyle(SecondaryButtonStyle(tint: filters.moreCount > 0 ? .verdigrisDeep : .ink))
        .accessibilityIdentifier("txMore")
        return ButtonPair { sortMenu } secondary: { more }
    }

    private func totals(_ s: TxSummary) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(app.t("allTx.sum.label")).font(.footnote.weight(.semibold)).foregroundStyle(Color.mutedInk)
            ViewThatFits(in: .horizontal) {
                HStack(spacing: 1) { stat("allTx.sum.in", s.inCents, .verdigrisDeep); stat("allTx.sum.out", s.outCents, .ink); stat("allTx.sum.net", s.netCents, s.netCents < 0 ? .shortfall : .verdigrisDeep) }
                VStack(spacing: 1) { stat("allTx.sum.in", s.inCents, .verdigrisDeep); stat("allTx.sum.out", s.outCents, .ink); stat("allTx.sum.net", s.netCents, s.netCents < 0 ? .shortfall : .verdigrisDeep) }
            }
            .background(Color.hairline)
            .clipShape(RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous).strokeBorder(Color.hairline))
            Text(s.count == 1 ? app.t("allTx.sum.count1") : app.t("allTx.sum.count", Fmt.number(Double(s.count), app.lang)))
                .font(.footnote).foregroundStyle(Color.mutedInk)
                .accessibilityIdentifier("txCount")
        }
    }

    private func stat(_ key: String, _ cents: Int, _ color: Color) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(app.t(key)).font(.caption).foregroundStyle(Color.mutedInk)
            Text(app.money(cents, sign: key == "allTx.sum.net")).font(.headline).monospacedDigit().foregroundStyle(color)
                .fixedSize(horizontal: false, vertical: true)
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.white)
        .accessibilityElement(children: .combine)
    }

    // MARK: List

    @ViewBuilder
    private func list(_ d: TxPage) -> some View {
        if d.items.isEmpty {
            VStack(alignment: .leading, spacing: 8) {
                Text(app.t("allTx.empty")).font(.body).foregroundStyle(Color.mutedInk)
                if filters != TxFilters() {
                    Button(app.t("allTx.clear")) { search = ""; update { $0 = TxFilters() } }
                        .buttonStyle(SecondaryButtonStyle())
                        .accessibilityIdentifier("txClear")
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .pyxisCard()
        } else {
            VStack(spacing: 0) {
                ForEach(Array(d.items.enumerated()), id: \.element.id) { i, tx in
                    if i > 0 { Divider().padding(.leading, 14) }
                    row(tx)
                }
                pager(d)
            }
            .background(Color.white, in: RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous).strokeBorder(Color.hairline))
            .opacity(loading ? 0.6 : 1)
            .accessibilityElement(children: .contain)
            .accessibilityIdentifier("txList")
        }
    }

    private func row(_ tx: TxItem) -> some View {
        let category = app.t.pick(tx.categoryLabel, tx.categoryLabelEl)
        return Button { editing = tx } label: {
            HStack(alignment: .firstTextBaseline, spacing: 10) {
                VStack(alignment: .leading, spacing: 3) {
                    Text(tx.counterparty).font(.body.weight(.medium)).foregroundStyle(Color.ink)
                        .multilineTextAlignment(.leading).fixedSize(horizontal: false, vertical: true)
                    FlowLayout(spacing: 8, lineSpacing: 2) {
                        Text(app.date(tx.date))
                        Label(category, systemImage: "tag").labelStyle(TintedIconLabel()).foregroundStyle(Color.ink)
                        if let changed = changedText(tx) {
                            Label(changed, systemImage: "person.crop.circle.badge.checkmark")
                                .foregroundStyle(Color.verdigrisDeep)
                                .accessibilityIdentifier("txChanged.\(tx.id)")
                        }
                    }
                    .font(.footnote).foregroundStyle(Color.mutedInk)
                }
                Spacer(minLength: 8)
                Text(app.money(tx.amountCents, sign: true, precise: true))
                    .font(.body.weight(.semibold)).monospacedDigit()
                    .foregroundStyle(tx.amountCents > 0 ? Color.verdigrisDeep : Color.ink)
            }
            .padding(.horizontal, 14).padding(.vertical, 10)
            .frame(minHeight: Metrics.minTap)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityElement(children: .combine)
        .accessibilityHint(app.t("allTx.changeFor", tx.counterparty, category))
        .accessibilityIdentifier("txRow.\(tx.id)")
    }

    private func changedText(_ tx: TxItem) -> String? {
        switch tx.changed {
        case "transaction": app.t("allTx.changedByYou")
        case "counterparty": app.t("allTx.changedRule", tx.counterparty)
        default: nil
        }
    }

    private func pager(_ d: TxPage) -> some View {
        Group {
            if d.pageCount > 1 {
                Divider()
                HStack(spacing: 8) {
                    Button { page = max(1, d.page - 1) } label: {
                        Image(systemName: "chevron.left").frame(width: Metrics.minTap, height: Metrics.minTap)
                    }
                    .disabled(d.page <= 1 || loading)
                    .accessibilityLabel(app.t("list.prev"))
                    .accessibilityIdentifier("txPager.prev")
                    Spacer()
                    let from = (d.page - 1) * d.pageSize + 1
                    Text(app.t("list.range", String(from), String(min(d.total, from + d.items.count - 1)), String(d.total)))
                        .font(.footnote.weight(.medium)).monospacedDigit().foregroundStyle(Color.mutedInk)
                        .accessibilityIdentifier("txPager.range")
                    Spacer()
                    Button { page = min(d.pageCount, d.page + 1) } label: {
                        Image(systemName: "chevron.right").frame(width: Metrics.minTap, height: Metrics.minTap)
                    }
                    .disabled(d.page >= d.pageCount || loading)
                    .accessibilityLabel(app.t("list.next"))
                    .accessibilityIdentifier("txPager.next")
                }
                .font(.body.weight(.semibold))
                .foregroundStyle(Color.verdigrisDeep)
                .padding(.horizontal, 6)
            }
        }
    }

    // MARK: Notice + Undo

    private func noticeView(_ n: Notice) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 10) {
            Label(n.text, systemImage: "checkmark.circle.fill")
                .font(.subheadline).foregroundStyle(Color.verdigrisDeep)
                .frame(maxWidth: .infinity, alignment: .leading)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityIdentifier("txNotice")
            if let undo = n.undo {
                Button(app.t("allTx.undo")) { Task { await runUndo(undo) } }
                    .buttonStyle(SecondaryButtonStyle(tint: .verdigrisDeep))
                    .accessibilityIdentifier("txUndo")
            }
        }
        .pyxisCard(padding: 12, fill: .accentSoft, stroke: .clear)
    }

    private func runUndo(_ u: TxUndo) async {
        do {
            let item = try await u.run(app.api, workspace: workspace)
            replace(item)
            notice = Notice(text: app.t("allTx.undone"))
            app.dataChanged()
        } catch {
            notice = Notice(text: app.t("allTx.failed"))
        }
    }

    // MARK: Export

    private var exportButton: some View {
        Button { Task { await export() } } label: {
            HStack(spacing: 8) {
                if exporting { ProgressView() } else { Image(systemName: "square.and.arrow.up").accessibilityHidden(true) }
                Text(app.t("allTx.csv"))
            }
            .frame(maxWidth: .infinity)
        }
        .buttonStyle(SecondaryButtonStyle(tint: .verdigrisDeep))
        .disabled(exporting)
        .accessibilityIdentifier("txExport")
    }

    private func export() async {
        exporting = true
        defer { exporting = false }
        do {
            let data = try await app.api.raw("GET", "/transactions/export.csv?\(filters.query(workspace: workspace))", accept: "text/csv")
            let url = FileManager.default.temporaryDirectory.appendingPathComponent("pyxis-\(workspace)-transactions.csv")
            try data.write(to: url, options: .atomic)
            csvURL = url
        } catch {
            notice = Notice(text: app.t("allTx.failed"))
        }
    }

    // MARK: Loading

    private func load() async {
        loading = true
        defer { loading = false }
        do {
            let d = try await app.api.get("/transactions?\(filters.query(workspace: workspace, page: page, pageSize: pageSize))", as: TxPage.self)
            data = d
            failed = nil
        } catch is CancellationError {
        } catch {
            if data == nil { failed = (error as? APIError)?.message(app.lang) ?? error.localizedDescription }
        }
    }

    /// Show a changed row at once (the list reloads after the data change anyway).
    private func replace(_ item: TxItem) {
        guard let d = data, let i = d.items.firstIndex(where: { $0.id == item.id }) else { return }
        var items = d.items
        items[i] = item
        data = TxPage(items: items, page: d.page, pageSize: d.pageSize, total: d.total, pageCount: d.pageCount, summary: d.summary,
                      types: d.types, categories: d.categories, accounts: d.accounts, dateFrom: d.dateFrom, dateTo: d.dateTo)
    }
}

/// How to undo a category change (docs/transactions-api.md "Undo"): back to Pyxis's choice when there was none,
/// otherwise put the previous category back (as a rule if it was one).
nonisolated struct TxUndo: Equatable, Sendable {
    let id: String
    let previousCategory: String
    let previousChanged: String?
    /// The change made a rule over a one-off choice: drop it first.
    let resetFirst: Bool

    init(id: String, previous: TxChange.Previous, nowChanged: String?) {
        self.id = id
        previousCategory = previous.category
        previousChanged = previous.changed
        resetFirst = previous.changed == "transaction" && nowChanged == "counterparty"
    }

    static func path(_ id: String) -> String {
        "/transactions/\(id.addingPercentEncoding(withAllowedCharacters: .alphanumerics.union(CharacterSet(charactersIn: "-._~"))) ?? id)/category"
    }

    func run(_ api: APIClient, workspace: String) async throws -> TxItem {
        if previousChanged == nil || resetFirst {
            let out: TxChange = try await api.delete("\(Self.path(id))?workspace=\(workspace)&rule=true")
            if previousChanged == nil { return out.item }
        }
        let out: TxChange = try await api.put(Self.path(id), TxCategoryBody(workspace: workspace, category: previousCategory,
                                                                            always: previousChanged == "counterparty"))
        return out.item
    }
}

/// Tap a row: pick a category, "Always for <name>", Save; or back to Pyxis's choice.
private struct CategoryEditor: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dismiss) private var dismiss
    let workspace: String
    let tx: TxItem
    let categories: [TxKind]
    let done: (TxChange, String, TxUndo?) -> Void
    @State private var category: String
    @State private var always: Bool
    @State private var busy = false
    @State private var error: String?

    init(workspace: String, tx: TxItem, categories: [TxKind], done: @escaping (TxChange, String, TxUndo?) -> Void) {
        self.workspace = workspace
        self.tx = tx
        self.categories = categories
        self.done = done
        _category = State(initialValue: tx.category)
        _always = State(initialValue: tx.changed == "counterparty")
    }

    private func label(_ key: String) -> String {
        categories.first { $0.key == key }.map { app.t.pick($0.label, $0.labelEl) } ?? key
    }

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    VStack(alignment: .leading, spacing: 4) {
                        Text(tx.counterparty).font(.headline)
                        Text("\(app.date(tx.date, .long)) · \(app.money(tx.amountCents, sign: true, precise: true))")
                            .font(.subheadline).monospacedDigit().foregroundStyle(Color.mutedInk)
                        if tx.description != tx.counterparty {
                            Text(tx.description).font(.footnote).foregroundStyle(Color.mutedInk)
                        }
                    }
                    .accessibilityElement(children: .combine)
                }
                Section {
                    Picker(app.t("allTx.edit.select"), selection: $category) {
                        ForEach(categories) { c in Text(app.t.pick(c.label, c.labelEl)).tag(c.key) }
                    }
                    .pickerStyle(.navigationLink)
                    .accessibilityIdentifier("txEditCategory")
                    Toggle(isOn: $always) {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(app.t("allTx.edit.always", tx.counterparty))
                            Text(app.t("allTx.edit.alwaysHint", tx.counterparty)).font(.footnote).foregroundStyle(Color.mutedInk)
                        }
                    }
                    .tint(.verdigrisDeep)
                    .accessibilityIdentifier("txEditAlways")
                } footer: {
                    Text(app.t("allTx.edit.note"))
                }
                Section {
                    Button { Task { await save() } } label: {
                        HStack { if busy { ProgressView().tint(.white) }; Text(app.t("allTx.edit.save")) }.frame(maxWidth: .infinity)
                    }
                    .buttonStyle(PrimaryButtonStyle())
                    .disabled(busy || (category == tx.category && always == (tx.changed == "counterparty")))
                    .listRowInsets(EdgeInsets())
                    .accessibilityIdentifier("txEditSave")
                    if tx.changed != nil {
                        Button(app.t("allTx.edit.reset", label(tx.autoCategory))) { Task { await reset() } }
                            .frame(maxWidth: .infinity, minHeight: Metrics.minTap)
                            .disabled(busy)
                            .accessibilityIdentifier("txEditReset")
                    }
                    if let error { Text(error).font(.footnote).foregroundStyle(Color.shortfall) }
                }
                .listRowBackground(Color.clear)
            }
            .navigationTitle(app.t("allTx.edit.title", tx.counterparty))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button(app.t("allTx.edit.cancel")) { dismiss() } } }
        }
    }

    private func save() async {
        busy = true
        error = nil
        defer { busy = false }
        do {
            let out: TxChange = try await app.api.put(TxUndo.path(tx.id), TxCategoryBody(workspace: workspace, category: category, always: always))
            done(out, app.t("allTx.done", tx.counterparty, app.t.pick(out.item.categoryLabel, out.item.categoryLabelEl)),
                 TxUndo(id: tx.id, previous: out.previous, nowChanged: out.item.changed))
        } catch {
            self.error = app.t("allTx.failed")
        }
    }

    private func reset() async {
        busy = true
        error = nil
        defer { busy = false }
        do {
            let out: TxChange = try await app.api.delete("\(TxUndo.path(tx.id))?workspace=\(workspace)&rule=true")
            done(out, app.t("allTx.doneReset", tx.counterparty, app.t.pick(out.item.categoryLabel, out.item.categoryLabelEl)),
                 TxUndo(id: tx.id, previous: out.previous, nowChanged: out.item.changed))
        } catch {
            self.error = app.t("allTx.failed")
        }
    }
}

/// Category, account, dates, in / out, only the ones I changed. Applied together with "Show".
private struct MoreFiltersSheet: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dismiss) private var dismiss
    @State var filters: TxFilters
    let categories: [TxKind]
    let accounts: [TxAccount]
    let personal: Bool
    let apply: (TxFilters) -> Void

    var body: some View {
        NavigationStack {
            Form {
                Picker(app.t("allTx.category"), selection: $filters.category) {
                    Text(app.t("allTx.category.all")).tag(String?.none)
                    ForEach(categories) { c in Text(app.t.pick(c.label, c.labelEl)).tag(String?.some(c.key)) }
                }
                .accessibilityIdentifier("txFilterCategory")
                if !personal && accounts.count > 1 {
                    Picker(app.t("allTx.account"), selection: $filters.account) {
                        Text(app.t("allTx.account.all")).tag(String?.none)
                        ForEach(accounts) { a in Text(a.name).tag(String?.some(a.id)) }
                    }
                }
                Picker(app.t("allTx.direction"), selection: $filters.direction) {
                    Text(app.t("allTx.direction.all")).tag(String?.none)
                    Text(app.t("allTx.direction.in")).tag(String?.some("in"))
                    Text(app.t("allTx.direction.out")).tag(String?.some("out"))
                }
                .accessibilityIdentifier("txFilterDirection")
                Section {
                    optionalDate(app.t("allTx.from"), $filters.from)
                    optionalDate(app.t("allTx.to"), $filters.to)
                }
                Toggle(app.t("allTx.onlyChanged"), isOn: $filters.onlyChanged)
                    .tint(.verdigrisDeep)
                    .accessibilityIdentifier("txFilterChanged")
                Section {
                    Button(app.t("allTx.apply")) { apply(filters) }
                        .buttonStyle(PrimaryButtonStyle())
                        .frame(maxWidth: .infinity)
                        .listRowInsets(EdgeInsets())
                        .accessibilityIdentifier("txFilterApply")
                    if filters.moreCount > 0 {
                        Button(app.t("allTx.clear")) {
                            filters.category = nil; filters.account = nil; filters.from = nil; filters.to = nil
                            filters.direction = nil; filters.onlyChanged = false
                        }
                        .frame(maxWidth: .infinity, minHeight: Metrics.minTap)
                    }
                }
                .listRowBackground(Color.clear)
            }
            .navigationTitle(app.t("allTx.more"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button(app.t("allTx.edit.cancel")) { dismiss() } } }
        }
    }

    /// A date that can be left empty ("Any").
    private func optionalDate(_ title: String, _ value: Binding<Date?>) -> some View {
        HStack {
            if let d = value.wrappedValue {
                DatePicker(title, selection: Binding(get: { d }, set: { value.wrappedValue = $0 }), displayedComponents: .date)
                Button { value.wrappedValue = nil } label: {
                    Image(systemName: "xmark.circle.fill").foregroundStyle(Color.mutedInk).frame(width: Metrics.minTap, height: Metrics.minTap)
                }
                .buttonStyle(.plain)
                .accessibilityLabel(app.t("allTx.clearDate", title))
            } else {
                Text(title)
                Spacer()
                Button(app.t("allTx.anyDate")) { value.wrappedValue = Calendar.current.date(byAdding: .month, value: -1, to: .now) }
                    .frame(minHeight: Metrics.minTap)
            }
        }
    }
}
