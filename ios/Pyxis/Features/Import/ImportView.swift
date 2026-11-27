// Upload a Bank of Cyprus 1bank statement (CSV or OFX): pick the side, choose the file, check the preview,
// import (POST /import/preview, /import/commit; GET /import/status; DELETE /import). Only 1bank exports
// can be imported from the app. Mirrors web/components/import/*. CC BY-SA 4.0.
import SwiftUI
import UniformTypeIdentifiers

private struct PickedFile {
    var name: String
    var data: Data
    var mime: String
}

struct ImportView: View {
    @Environment(AppModel.self) private var app
    @State private var workspace = "business"
    @State private var showPicker = false
    @State private var file: PickedFile?
    @State private var preview: ImportPreview?
    @State private var reading = false
    @State private var committing = false
    @State private var error: String?
    @State private var done: String?
    @State private var kind = "current"
    @State private var accountName = ""
    @State private var balance = ""
    @State private var confirmDelete: String?
    @State private var statusVersion = 0

    private static let types: [UTType] = [.commaSeparatedText, .plainText, UTType(filenameExtension: "ofx") ?? .data,
                                          UTType(filenameExtension: "qfx") ?? .data]

    var body: some View {
        Page(title: app.t("import.title"), subtitle: app.t("import.subtitle")) {
            if let done { StatusNote(text: done) }
            if let preview { previewPanel(preview) } else { start }
            if let error { StatusNote(text: error, error: true) }
            statusPanel
            Text(app.t("import.privacy.body")).font(.footnote).foregroundStyle(Color.mutedInk)
        }
        .fileImporter(isPresented: $showPicker, allowedContentTypes: Self.types) { result in
            switch result {
            case .success(let url): Task { await read(url) }
            case .failure(let e): error = e.localizedDescription
            }
        }
        .alert(app.t("import.delete"), isPresented: Binding(get: { confirmDelete != nil }, set: { if !$0 { confirmDelete = nil } })) {
            Button(app.t("import.delete"), role: .destructive) {
                if let ws = confirmDelete { Task { await remove(ws) } }
            }
            Button(app.t("import.cancel"), role: .cancel) {}
        } message: {
            Text(app.t("import.deleteConfirm", app.t("import.side.\(confirmDelete ?? "business")")))
        }
    }

    // MARK: Step 1: side + file

    private var start: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text(app.t("import.side.legend")).font(.headline).foregroundStyle(Color.ink)
            Picker(app.t("import.side.legend"), selection: $workspace) {
                Text(app.t("import.side.business")).tag("business")
                Text(app.t("import.side.personal")).tag("personal")
            }
            .pickerStyle(.segmented)
            .accessibilityIdentifier("importSide")
            Text(app.t(workspace == "business" ? "import.side.businessNote" : "import.side.personalNote"))
                .font(.footnote).foregroundStyle(Color.mutedInk)

            VStack(alignment: .leading, spacing: 6) {
                Text(app.t("import.how.title")).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                ForEach(1...3, id: \.self) { i in
                    Text(verbatim: "\(i). \(app.t("import.how.\(i)"))").font(.footnote).foregroundStyle(Color.ink)
                }
            }

            Button {
                error = nil
                showPicker = true
            } label: {
                HStack {
                    if reading { ProgressView().tint(.white) }
                    Label(reading ? app.t("import.drop.reading", file?.name ?? "") : app.t("import.drop.choose"),
                          systemImage: "doc.badge.plus")
                }
                .frame(maxWidth: .infinity)
            }
            .buttonStyle(PrimaryButtonStyle())
            .disabled(reading)
            .accessibilityIdentifier("chooseStatement")
            Text(app.t("import.drop.hint")).font(.footnote).foregroundStyle(Color.mutedInk)

            Button {
                Task { await useSample() }
            } label: {
                Label(app.t("ios.import.sample"), systemImage: "doc.text").frame(maxWidth: .infinity)
            }
            .buttonStyle(SecondaryButtonStyle(tint: .verdigrisDeep))
            .disabled(reading)
            .accessibilityIdentifier("useSampleStatement")
        }
        .pyxisCard()
    }

    private func read(_ url: URL) async {
        let scoped = url.startAccessingSecurityScopedResource()
        defer { if scoped { url.stopAccessingSecurityScopedResource() } }
        do {
            let data = try Data(contentsOf: url)
            let ext = url.pathExtension.lowercased()
            await runPreview(PickedFile(name: url.lastPathComponent, data: data,
                                        mime: ext == "ofx" || ext == "qfx" ? "application/x-ofx" : "text/csv"))
        } catch {
            self.error = error.localizedDescription
        }
    }

    private func useSample() async {
        guard let url = Bundle.main.url(forResource: "boc-cafe-en", withExtension: "csv"),
              let data = try? Data(contentsOf: url) else { return }
        await runPreview(PickedFile(name: "boc-cafe-en.csv", data: data, mime: "text/csv"))
    }

    private func runPreview(_ f: PickedFile) async {
        file = f
        reading = true
        error = nil
        done = nil
        defer { reading = false }
        do {
            let p: ImportPreview = try await app.api.upload("/import/preview", fileName: f.name, fileData: f.data, mimeType: f.mime,
                                                            fields: [("workspace", workspace)])
            kind = p.account.kind
            accountName = ""
            balance = ""
            preview = p
        } catch let e as APIError {
            error = "\(app.t("import.error.title")): \(e.message(app.lang))"
        } catch {
            self.error = error.localizedDescription
        }
    }

    // MARK: Step 2: preview + import

    private func previewPanel(_ p: ImportPreview) -> some View {
        VStack(alignment: .leading, spacing: 14) {
            VStack(alignment: .leading, spacing: 4) {
                Text(app.t("import.preview.title")).font(.headline).foregroundStyle(Color.ink)
                Text("\(p.fileName) · \(app.t("import.preview.summary", Fmt.number(Double(p.rowCount), app.lang), app.date(p.dateFrom, .long), app.date(p.dateTo, .long)))")
                    .font(.subheadline).foregroundStyle(Color.mutedInk)
                    .accessibilityIdentifier("previewSummary")
            }
            if !p.warnings.isEmpty {
                VStack(alignment: .leading, spacing: 4) {
                    Label(app.t("import.warn.title"), systemImage: "exclamationmark.triangle.fill").font(.subheadline.weight(.semibold))
                    ForEach(p.warnings, id: \.code) { w in Text(app.lang == .el ? w.el : w.en).font(.footnote) }
                }
                .foregroundStyle(Color.ink)
                .pyxisCard(padding: 12, fill: .copperSoft, stroke: .copper.opacity(0.4))
            }
            HStack(spacing: 14) {
                KeyValueRow(label: app.t("import.preview.format"), value: p.format.uppercased())
                KeyValueRow(label: app.t("import.preview.dateFormat"), value: p.dateFormat)
            }

            VStack(alignment: .leading, spacing: 8) {
                Text(app.t("import.preview.first", "5")).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                ShowMoreList(items: Array(p.rows.indices), id: \.self, name: "previewRows", spacing: 0) { i in
                    let r = p.rows[i]
                    VStack(alignment: .leading, spacing: 2) {
                        HStack(alignment: .firstTextBaseline) {
                            Text(r.counterparty.isEmpty ? r.description : r.counterparty)
                                .font(.subheadline.weight(.medium)).foregroundStyle(Color.ink).lineLimit(1)
                            Spacer(minLength: 8)
                            Text(app.money(r.amountCents, sign: true, precise: true)).font(.subheadline.weight(.semibold)).monospacedDigit()
                                .foregroundStyle(r.amountCents > 0 ? Color.verdigrisDeep : Color.ink)
                        }
                        Text("\(app.date(r.date)) · \(catLabel(r.category))").font(.caption).foregroundStyle(Color.mutedInk)
                    }
                    .padding(.vertical, 6)
                    .accessibilityElement(children: .combine)
                }
            }

            VStack(alignment: .leading, spacing: 8) {
                Text(app.t("import.account.title")).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                TextField(app.t.pick(p.account.name, p.account.nameEl), text: $accountName)
                    .textFieldStyle(.roundedBorder)
                    .accessibilityLabel(app.t("import.account.name"))
                Picker(app.t("import.account.kind"), selection: $kind) {
                    ForEach(["current", "savings", "card"], id: \.self) { Text(app.t("import.account.kind.\($0)")).tag($0) }
                }
                .pickerStyle(.segmented)
                if p.account.balanceFrom == "sum" {
                    TextField(app.t("import.account.balance"), text: $balance)
                        .keyboardType(.numbersAndPunctuation)
                        .textFieldStyle(.roundedBorder)
                    Text(app.t("import.account.balanceHint")).font(.footnote).foregroundStyle(Color.mutedInk)
                } else {
                    Text(app.t("import.account.balanceFromFile", app.money(p.account.balanceCents, precise: true)))
                        .font(.footnote).foregroundStyle(Color.mutedInk)
                }
            }

            if !p.looksLikeBoc {
                Text(app.t("ios.import.onlyBoc")).font(.subheadline).foregroundStyle(Color.shortfall)
            }
            HStack(spacing: 10) {
                Button(app.t("import.cancel")) {
                    preview = nil
                    file = nil
                }
                .buttonStyle(SecondaryButtonStyle())
                .accessibilityIdentifier("cancelImport")
                Button {
                    Task { await commit(p) }
                } label: {
                    HStack {
                        if committing { ProgressView().tint(.white) }
                        Text(committing ? app.t("import.confirming") : app.t("import.confirm", Fmt.number(Double(p.rowCount), app.lang)))
                    }
                    .frame(maxWidth: .infinity)
                }
                .buttonStyle(PrimaryButtonStyle())
                .disabled(committing || !p.looksLikeBoc)
                .accessibilityIdentifier("commitImport")
            }
        }
        .pyxisCard()
    }

    private func catLabel(_ c: String) -> String {
        let k = "import.cat.\(c)"
        let s = app.t(k)
        return s == k ? c : s
    }

    private func commit(_ p: ImportPreview) async {
        guard let f = file else { return }
        var fields: [(String, String)] = [("workspace", p.workspace), ("account_kind", kind)]
        let name = accountName.trimmingCharacters(in: .whitespaces)
        if !name.isEmpty { fields.append(("account_name", name)) }
        if p.account.balanceFrom == "sum", !balance.trimmingCharacters(in: .whitespaces).isEmpty {
            let negative = balance.trimmingCharacters(in: .whitespaces).hasPrefix("-")
            guard let cents = Fmt.parseEuros(balance) else { error = app.t("import.account.badBalance"); return }
            fields.append(("balance_cents", String(negative ? -cents : cents)))
        }
        committing = true
        error = nil
        defer { committing = false }
        do {
            let _: ImportCommitted = try await app.api.upload("/import/commit", fileName: f.name, fileData: f.data, mimeType: f.mime,
                                                              fields: fields)
            preview = nil
            file = nil
            done = app.t("import.done")
            statusVersion += 1
            await app.bootstrap()
            app.dataChanged()
        } catch let e as APIError {
            error = e.message(app.lang)
        } catch {
            self.error = error.localizedDescription
        }
    }

    // MARK: What's imported now

    private var statusPanel: some View {
        Loaded({ try await $0.get("/import/status", as: ImportStatus.self) }) { s, _ in
            VStack(alignment: .leading, spacing: 10) {
                Text(app.t("import.status.title")).font(.headline).foregroundStyle(Color.ink)
                statusRow("business", s.business)
                Divider()
                statusRow("personal", s.personal)
            }
            .pyxisCard()
        }
        .id(statusVersion)
    }

    private func statusRow(_ ws: String, _ w: ImportStatus.Workspace) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Text(app.t("import.side.\(ws)")).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                Spacer()
                Pill(text: app.t(w.source == "import" ? "import.status.import" : w.source == "boc" ? "import.status.bank" : "import.status.demo"),
                     fill: w.source == "import" ? .accentSoft : .limestoneDeep,
                     foreground: w.source == "import" ? .verdigrisDeep : .mutedInk)
            }
            if w.source == "import", let from = w.dateFrom, let to = w.dateTo {
                Text(app.t("import.status.rows", Fmt.number(Double(w.rows), app.lang), app.date(from), app.date(to)))
                    .font(.footnote).foregroundStyle(Color.mutedInk)
                Button(app.t("import.delete"), role: .destructive) { confirmDelete = ws }
                    .buttonStyle(SecondaryButtonStyle(tint: .shortfall))
                    .accessibilityIdentifier("deleteImport.\(ws)")
            }
        }
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("importStatus.\(ws)")
    }

    private func remove(_ ws: String) async {
        do {
            let _: Ignored = try await app.api.delete("/import?workspace=\(ws)")
            done = app.t("import.deleted")
            statusVersion += 1
            await app.bootstrap()
            app.dataChanged()
        } catch {
            self.error = error.localizedDescription
        }
    }
}
