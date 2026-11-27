// Settings: language, account type, API base URL, Reset demo, disconnect, licence. CC BY-SA 4.0.
import SwiftUI

struct SettingsView: View {
    @Environment(AppModel.self) private var app
    @State private var urlDraft = ""
    @State private var savingType = false
    @State private var typeError: String?
    @State private var confirmReset = false
    @State private var confirmDisconnect = false
    @State private var resetting = false
    @State private var status: String?
    @State private var bufferDraft = ""
    @State private var bufferSaving = false
    @State private var bufferNote: String?
    @State private var bufferError = false

    var body: some View {
        @Bindable var app = app
        Form {
            Section(app.t("settings.language")) {
                Picker(app.t("settings.language"), selection: $app.lang) {
                    Text(verbatim: "English").tag(Lang.en)
                    Text(verbatim: "Ελληνικά").tag(Lang.el)
                }
                .pickerStyle(.segmented)
                .accessibilityIdentifier("languagePicker")
            }

            if app.profile != nil {
                Section {
                    Picker(app.t("connect.manage.titleShort"), selection: Binding(
                        get: { app.accountType },
                        set: { newValue in Task { await setType(newValue) } })) {
                        ForEach(AccountType.allCases, id: \.self) { t in
                            Text(app.t("connect.manage.\(t.rawValue)")).tag(t)
                        }
                    }
                    .pickerStyle(.inline)
                    .labelsHidden()
                    .disabled(savingType)
                    if let typeError { Text(typeError).foregroundStyle(Color.shortfall) }
                } header: {
                    Text(app.t("connect.manage.titleShort"))
                } footer: {
                    Text(app.t("settings.accountTypeNote"))
                }
            }

            if app.profile != nil && app.accountType.hasBusiness {
                Section {
                    HStack {
                        Text(verbatim: "€").foregroundStyle(Color.mutedInk)
                        TextField("2000", text: $bufferDraft)
                            .keyboardType(.numberPad)
                            .accessibilityLabel(app.t("prefs.field.buffer"))
                            .accessibilityIdentifier("bufferField")
                        Button {
                            Task { await saveBuffer() }
                        } label: {
                            if bufferSaving { ProgressView() } else { Text(app.t("ios.save")) }
                        }
                        .disabled(bufferSaving || bufferDraft == bufferText)
                        .accessibilityIdentifier("saveBuffer")
                    }
                    if let bufferNote {
                        Text(bufferNote).font(.footnote).foregroundStyle(bufferError ? Color.shortfall : Color.verdigrisDeep)
                    }
                } header: {
                    Text(app.t("prefs.field.buffer"))
                } footer: {
                    Text(app.t("prefs.field.bufferHint"))
                }
            }

            Section {
                NavigationLink {
                    ImportView()
                } label: {
                    Label(app.t("prefs.statement.cta"), systemImage: "square.and.arrow.down")
                }
                .accessibilityIdentifier("settings.import")
                NavigationLink {
                    ActivityView()
                } label: {
                    Label(app.t("prefs.privacy.activity"), systemImage: "list.bullet.clipboard")
                }
                .accessibilityIdentifier("settings.activity")
            } header: {
                Text(app.t("ios.settings.data"))
            } footer: {
                Text(app.t("prefs.statement.subtitle"))
            }

            Section {
                TextField(AppModel.defaultBaseURL, text: $urlDraft)
                    .keyboardType(.URL)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                    .accessibilityLabel(app.t("settings.apiURL"))
                Button(app.t("settings.apiSave")) {
                    app.baseURLString = urlDraft.trimmingCharacters(in: .whitespaces)
                    Task { await app.bootstrap(); app.dataChanged() }
                }
                .disabled(urlDraft.trimmingCharacters(in: .whitespaces) == app.baseURLString || URL(string: urlDraft) == nil)
            } header: {
                Text(app.t("settings.apiURL"))
            } footer: {
                Text(app.t("settings.apiNote"))
            }

            Section {
                if app.isConnected {
                    Button(app.t("settings.revoke"), role: .destructive) { confirmDisconnect = true }
                }
                Button(role: .destructive) {
                    confirmReset = true
                } label: {
                    HStack {
                        Text(app.t("footer.reset"))
                        if resetting { Spacer(); ProgressView() }
                    }
                }
                .disabled(resetting)
                .accessibilityIdentifier("resetDemo")
                if let status { Text(status).foregroundStyle(Color.verdigrisDeep) }
            } header: {
                Text(app.t("settings.demo"))
            } footer: {
                if app.connection?.mockMode == true { Text(app.t("mode.sandboxHint")) }
            }

            Section {
                VStack(alignment: .leading, spacing: 6) {
                    HStack(spacing: 10) {
                        IngotMark(color: .copper).frame(width: 28, height: 28)
                        Text(verbatim: "Pyxis").font(.headline)
                        Spacer()
                        Text(verbatim: version).font(.footnote).foregroundStyle(Color.mutedInk)
                    }
                    Text(app.t("app.tagline")).font(.subheadline).foregroundStyle(Color.mutedInk)
                    Text(app.t("footer.licence")).font(.footnote).foregroundStyle(Color.mutedInk)
                    Link(destination: URL(string: "https://creativecommons.org/licenses/by-sa/4.0/")!) {
                        Text(verbatim: "creativecommons.org/licenses/by-sa/4.0")
                    }
                    .font(.footnote)
                }
                .padding(.vertical, 4)
            } header: {
                Text(app.t("settings.about"))
            }
        }
        .scrollContentBackground(.hidden)
        .background(Color.limestone.ignoresSafeArea())
        .navigationTitle(app.t("nav.settings"))
        .navigationBarTitleDisplayMode(.inline)
        .inkNavigationBar()
        .onAppear {
            urlDraft = app.baseURLString
            bufferDraft = bufferText
        }
        .onChange(of: app.profile?.cashBufferCents) { bufferDraft = bufferText }
        .alert(app.t("footer.reset"), isPresented: $confirmReset) {
            Button(app.t("footer.reset"), role: .destructive) { Task { await reset() } }
            Button(app.t("growth.card.cancel"), role: .cancel) {}
        } message: {
            Text(app.t("footer.resetConfirm"))
        }
        .alert(app.t("settings.revoke"), isPresented: $confirmDisconnect) {
            Button(app.t("settings.revoke"), role: .destructive) {
                Task {
                    try? await app.disconnect()
                    status = app.t("settings.disconnected")
                }
            }
            Button(app.t("growth.card.cancel"), role: .cancel) {}
        } message: {
            Text(app.t("settings.revokeConfirm"))
        }
    }

    private var version: String {
        let v = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "1.0"
        return "v\(v)"
    }

    private var bufferText: String {
        guard let c = app.profile?.cashBufferCents, c > 0 else { return "" }
        return String(c / 100)
    }

    /// PUT /profile is a full replace: send back the profile as read with only the buffer changed.
    private func saveBuffer() async {
        let text = bufferDraft.trimmingCharacters(in: .whitespaces)
        guard text.isEmpty || (Int(text).map { $0 >= 0 } ?? false) else {
            bufferNote = app.t("prefs.error.buffer")
            bufferError = true
            return
        }
        bufferSaving = true
        defer { bufferSaving = false }
        do {
            var p: Profile = try await app.api.get("/profile")
            p.cashBufferCents = (Int(text) ?? 0) * 100
            app.profile = try await app.api.put("/profile", p)
            bufferNote = p.cashBufferCents > 0
                ? app.t("prefs.field.bufferPreview", app.money(p.cashBufferCents))
                : app.t("ios.saved")
            bufferError = false
            app.dataChanged()
        } catch {
            bufferNote = error.localizedDescription
            bufferError = true
        }
    }

    private func setType(_ t: AccountType) async {
        savingType = true
        typeError = nil
        defer { savingType = false }
        do {
            try await app.saveAccountType(t)
            app.dataChanged()
        } catch {
            typeError = error.localizedDescription
        }
    }

    private func reset() async {
        resetting = true
        status = nil
        defer { resetting = false }
        do {
            try await app.resetDemo()
            status = app.t("settings.resetDone")
        } catch {
            status = error.localizedDescription
        }
    }
}
