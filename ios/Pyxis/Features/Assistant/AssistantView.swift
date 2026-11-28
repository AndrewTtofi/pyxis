// Ask Pyxis: chat + voice, EN / EL, with metric / forecast / list / afford cards, action buttons with an
// inline confirm, and follow-up chips. CC BY-SA 4.0.
import Charts
import SwiftUI

struct AssistantView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dismiss) private var dismiss
    @State private var model = AssistantModel()
    @State private var speech = SpeechController()
    @State private var input = ""
    @FocusState private var focused: Bool

    private var workspace: String {
        switch app.accountType {
        case .business: "business"
        case .personal: "personal"
        case .both: app.tab == .personal ? "personal" : "business"
        }
    }

    private var page: String { workspace == "personal" ? "/personal" : "/" }

    var body: some View {
        NavigationStack {
            ScrollViewReader { proxy in
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 14) {
                        if model.turns.isEmpty { welcome }
                        ForEach(model.turns) { turn in
                            if turn.role == "user" {
                                UserBubble(text: turn.text)
                            } else {
                                ReplyView(turn: turn, model: model) { q in ask(q) }
                            }
                        }
                        if model.sending {
                            HStack(spacing: 8) {
                                ProgressView()
                                Text(app.t("assistant.thinking")).font(.subheadline).foregroundStyle(Color.mutedInk)
                            }
                            .accessibilityElement(children: .combine)
                            .id("thinking")
                        }
                        if let err = model.error {
                            VStack(alignment: .leading, spacing: 8) {
                                Text(app.t("assistant.error", err)).font(.subheadline).foregroundStyle(Color.shortfall)
                                Button(app.t("assistant.retry")) {
                                    Task { await model.retryLast(api: app.api, workspace: workspace, lang: app.lang, page: page) }
                                }
                                .buttonStyle(SecondaryButtonStyle())
                            }
                        }
                        Color.clear.frame(height: 1).id("bottom")
                    }
                    .padding(Metrics.gutter)
                }
                .scrollDismissesKeyboard(.interactively)
                .onChange(of: model.turns.count) {
                    withAnimation { proxy.scrollTo("bottom", anchor: .bottom) }
                }
                .onChange(of: model.sending) {
                    withAnimation { proxy.scrollTo("bottom", anchor: .bottom) }
                }
            }
            .screenBackground()
            .safeAreaInset(edge: .bottom) { inputBar }
            .navigationTitle(app.t("assistant.title"))
            .navigationBarTitleDisplayMode(.inline)
            .inkNavigationBar()
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Button {
                        speech.stopSpeaking()
                        dismiss()
                    } label: {
                        Image(systemName: "xmark").frame(minWidth: Metrics.minTap, minHeight: Metrics.minTap)
                    }
                    .accessibilityLabel(app.t("assistant.close"))
                    .accessibilityIdentifier("closeAssistant")
                }
                ToolbarItemGroup(placement: .topBarTrailing) {
                    @Bindable var app = app
                    Toggle(isOn: $app.speakReplies) {
                        Image(systemName: app.speakReplies ? "speaker.wave.2.fill" : "speaker.slash")
                    }
                    .toggleStyle(.button)
                    .accessibilityLabel(app.t("assistant.speak"))
                    .onChange(of: app.speakReplies) { if !app.speakReplies { speech.stopSpeaking() } }
                    Button {
                        model.clear()
                    } label: {
                        Image(systemName: "square.and.pencil")
                    }
                    .accessibilityLabel(app.t("assistant.clear"))
                    .disabled(model.turns.isEmpty)
                }
            }
        }
        .task {
            speech.onFinal = { text in ask(text) }
            await model.loadStarters(api: app.api, workspace: workspace, lang: app.lang)
            if let q = app.pendingQuestion {
                app.pendingQuestion = nil
                ask(q)
            }
        }
        .onDisappear { speech.stop(send: false); speech.stopSpeaking() }
    }

    private var welcome: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack(spacing: 12) {
                IngotMark(tone: .light).frame(width: 36, height: 36)
                Text(app.t("assistant.welcome", app.profile?.ownerName.isEmpty == false ? app.profile!.ownerName : "Maria"))
                    .font(.body)
                    .foregroundStyle(Color.ink)
            }
            Text(app.t("assistant.subtitle")).font(.footnote).foregroundStyle(Color.mutedInk)
            VStack(alignment: .leading, spacing: 8) {
                ForEach(model.starters, id: \.self) { s in
                    Button { ask(s) } label: {
                        HStack {
                            Text(s).multilineTextAlignment(.leading)
                            Spacer(minLength: 6)
                            Image(systemName: "arrow.up.right").font(.footnote).accessibilityHidden(true)
                        }
                        .font(.subheadline.weight(.medium))
                        .foregroundStyle(Color.verdigrisDeep)
                        .padding(.horizontal, 14)
                        .frame(maxWidth: .infinity, minHeight: Metrics.minTap, alignment: .leading)
                        .background(Color.white, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                        .overlay(RoundedRectangle(cornerRadius: 12, style: .continuous).strokeBorder(Color.hairline))
                    }
                    .buttonStyle(.plain)
                }
            }
        }
    }

    /// Who answered the last question: the built-in rules engine, or a language model (by name).
    private var engineNote: String {
        let last = model.turns.last(where: { $0.response != nil })?.response
        guard let last, last.engine == "llm" else { return app.t("assistant.engine.rules") }
        return app.t("assistant.engine.llm", last.providerLabel ?? "AI")
    }

    private var inputBar: some View {
        VStack(spacing: 6) {
            if speech.listening {
                Text(speech.transcript.isEmpty ? app.t("assistant.listening") : speech.transcript)
                    .font(.subheadline)
                    .foregroundStyle(Color.ink)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .accessibilityAddTraits(.updatesFrequently)
            } else if let f = speech.failure {
                Text(f == .denied ? app.t("assistant.voiceDenied") : app.t("assistant.noVoice"))
                    .font(.footnote)
                    .foregroundStyle(Color.shortfall)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
            HStack(alignment: .bottom, spacing: 8) {
                Button {
                    Task { await speech.toggle(lang: app.lang) }
                } label: {
                    Image(systemName: speech.listening ? "stop.circle.fill" : "mic.fill")
                        .font(.title3)
                        .foregroundStyle(speech.listening ? Color.shortfall : Color.verdigrisDeep)
                        .frame(width: Metrics.minTap, height: Metrics.minTap)
                        .background(Color.white, in: Circle())
                        .overlay(Circle().strokeBorder(Color.hairline))
                }
                .accessibilityLabel(speech.listening ? app.t("assistant.listening") : app.t("assistant.listen"))
                .accessibilityIdentifier("mic")

                TextField(app.t("assistant.placeholder"), text: $input, axis: .vertical)
                    .lineLimit(1...4)
                    .focused($focused)
                    .submitLabel(.send)
                    .onSubmit { submit() }
                    .padding(.horizontal, 14)
                    .padding(.vertical, 11)
                    .frame(minHeight: Metrics.minTap)
                    .background(Color.white, in: RoundedRectangle(cornerRadius: 22, style: .continuous))
                    .overlay(RoundedRectangle(cornerRadius: 22, style: .continuous).strokeBorder(Color.hairline))
                    .accessibilityIdentifier("assistantInput")

                Button(action: submit) {
                    Image(systemName: "arrow.up")
                        .font(.body.weight(.bold))
                        .foregroundStyle(.white)
                        .frame(width: Metrics.minTap, height: Metrics.minTap)
                        .background(input.trimmingCharacters(in: .whitespaces).isEmpty ? Color.mutedInk.opacity(0.5) : Color.verdigrisDeep,
                                    in: Circle())
                }
                .disabled(input.trimmingCharacters(in: .whitespaces).isEmpty || model.sending)
                .accessibilityLabel(app.t("assistant.send"))
                .accessibilityIdentifier("sendQuestion")
            }
            Text(engineNote).font(.caption2).foregroundStyle(Color.mutedInk)
        }
        .padding(.horizontal, Metrics.gutter)
        .padding(.top, 8)
        .padding(.bottom, 6)
        .background(.bar)
    }

    private func submit() {
        let q = input
        input = ""
        focused = false
        ask(q)
    }

    private func ask(_ q: String) {
        Task {
            if let reply = await model.send(q, api: app.api, workspace: workspace, lang: app.lang, page: page), app.speakReplies {
                speech.speak(reply, lang: app.lang)
            }
        }
    }
}

// MARK: Bubbles and replies

private struct UserBubble: View {
    @Environment(AppModel.self) private var app
    let text: String
    var body: some View {
        HStack {
            Spacer(minLength: 48)
            Text(text)
                .foregroundStyle(.white)
                .padding(.horizontal, 14)
                .padding(.vertical, 10)
                .background(Color.ink, in: RoundedRectangle(cornerRadius: 18, style: .continuous))
                .accessibilityLabel("\(app.t("assistant.you")): \(text)")
        }
    }
}

private struct ReplyView: View {
    @Environment(AppModel.self) private var app
    let turn: AssistantModel.Turn
    let model: AssistantModel
    let ask: (String) -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .top, spacing: 10) {
                IngotMark(tone: .light).frame(width: 22, height: 22).padding(.top, 2)
                Text(turn.text)
                    .foregroundStyle(Color.ink)
                    .textSelection(.enabled)
                    .accessibilityIdentifier("assistantReply")
            }
            if let r = turn.response {
                ForEach(Array(r.cards.enumerated()), id: \.offset) { _, card in
                    CardView(card: card)
                }
                if !r.actions.isEmpty {
                    VStack(alignment: .leading, spacing: 8) {
                        ForEach(r.actions) { a in ActionButton(action: a, turn: turn, model: model) }
                    }
                }
                if !r.suggestions.isEmpty {
                    FlowLayout(spacing: 8, lineSpacing: 8) {
                        ForEach(r.suggestions, id: \.self) { s in
                            Button { ask(s) } label: {
                                Text(s)
                                    .font(.subheadline)
                                    .foregroundStyle(Color.verdigrisDeep)
                                    .padding(.horizontal, 12)
                                    .frame(minHeight: Metrics.minTap)
                                    .background(Color.accentSoft, in: Capsule())
                            }
                            .buttonStyle(.plain)
                        }
                    }
                }
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.white, in: RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: Metrics.radius, style: .continuous).strokeBorder(Color.hairline))
    }
}

private struct ActionButton: View {
    @Environment(AppModel.self) private var app
    let action: ChatAction
    let turn: AssistantModel.Turn
    let model: AssistantModel

    var body: some View {
        let state = model.actionStates[model.key(turn, action)] ?? .idle
        if let href = action.href, !action.isCall {
            Button {
                app.navigate(href: href)
            } label: {
                Label(action.label, systemImage: "arrow.right.circle")
            }
            .buttonStyle(SecondaryButtonStyle(tint: .verdigrisDeep))
        } else {
            switch state {
            case .done(let label):
                Label(label, systemImage: "checkmark.circle.fill")
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(Color.verdigrisDeep)
            case .confirming:
                VStack(alignment: .leading, spacing: 10) {
                    Text(app.t("assistant.confirm")).font(.subheadline).foregroundStyle(Color.ink)
                    Text(action.label).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink)
                    HStack(spacing: 10) {
                        Button(app.t("assistant.approve")) { run() }
                            .buttonStyle(PrimaryButtonStyle())
                            .accessibilityIdentifier("assistantApprove")
                        Button(app.t("assistant.cancel")) { model.actionStates[model.key(turn, action)] = .idle }
                            .buttonStyle(SecondaryButtonStyle())
                    }
                }
                .padding(12)
                .background(Color.limestone, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
            default:
                VStack(alignment: .leading, spacing: 6) {
                    Button {
                        if action.confirm == true { model.actionStates[model.key(turn, action)] = .confirming } else { run() }
                    } label: {
                        HStack {
                            if state == .running { ProgressView().tint(.white) }
                            Text(action.label)
                        }
                    }
                    .buttonStyle(PrimaryButtonStyle())
                    .disabled(state == .running)
                    if case .failed(let why) = state {
                        Text(app.t("plan.result.failed", why)).font(.footnote).foregroundStyle(Color.shortfall)
                    }
                }
            }
        }
    }

    private func run() {
        Task {
            if await model.run(action, in: turn, api: app.api, doneFallback: app.t("assistant.done"), notAllowed: app.t("assistant.notAllowed")) {
                app.dataChanged()
            }
        }
    }
}

// MARK: Cards

private struct CardView: View {
    @Environment(AppModel.self) private var app
    let card: ChatCard

    var body: some View {
        switch card {
        case let .metric(label, value, date, tone):
            VStack(alignment: .leading, spacing: 2) {
                Text(label).font(.caption).foregroundStyle(Color.mutedInk)
                Text(app.money(value)).font(.title2.weight(.bold)).monospacedDigit().foregroundStyle(color(tone))
                if let date { Text(app.date(date, .long)).font(.caption).foregroundStyle(Color.mutedInk) }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(12)
            .background(Color.limestone, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
            .accessibilityElement(children: .combine)
        case let .forecast(points):
            MiniForecast(points: points)
        case let .list(title, items):
            VStack(alignment: .leading, spacing: 8) {
                if !title.isEmpty { Text(title).font(.subheadline.weight(.semibold)).foregroundStyle(Color.ink) }
                ForEach(Array(items.enumerated()), id: \.offset) { _, it in
                    HStack(alignment: .firstTextBaseline) {
                        VStack(alignment: .leading, spacing: 1) {
                            Text(it.label).font(.subheadline).foregroundStyle(Color.ink)
                            if let d = it.detail { Text(d).font(.caption).foregroundStyle(Color.mutedInk) }
                        }
                        Spacer(minLength: 8)
                        if let a = it.amountCents {
                            Text(app.money(a)).font(.subheadline.weight(.semibold)).monospacedDigit().foregroundStyle(Color.ink)
                        }
                    }
                    .accessibilityElement(children: .combine)
                }
            }
            .padding(12)
            .background(Color.limestone, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
            .accessibilityIdentifier("listCard")
        case let .afford(verdict, label, amount, lowest, alternatives):
            VStack(alignment: .leading, spacing: 8) {
                Pill(text: app.t("assistant.verdict.\(verdict)"),
                     fill: verdict == "yes" ? .accentSoft : verdict == "tight" ? .carobSoft : .shortfallSoft,
                     foreground: verdict == "yes" ? .verdigrisDeep : verdict == "tight" ? .carobDeep : .shortfall)
                Text("\(label) · \(app.money(amount))").font(.headline).foregroundStyle(Color.ink)
                if let lowest {
                    Text(app.t("assistant.lowest", app.money(lowest)))
                        .font(.subheadline).foregroundStyle(lowest < 0 ? Color.shortfall : Color.ink)
                }
                ForEach(Array(alternatives.enumerated()), id: \.offset) { _, alt in
                    HStack(spacing: 6) {
                        Image(systemName: alt.verdict == "no" ? "xmark.circle" : "checkmark.circle")
                            .foregroundStyle(alt.verdict == "no" ? Color.shortfall : Color.verdigrisDeep)
                            .accessibilityHidden(true)
                        Text(alt.label).font(.subheadline).foregroundStyle(Color.ink)
                    }
                }
            }
            .padding(12)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Color.limestone, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
            .accessibilityElement(children: .combine)
        case .unknown:
            EmptyView()
        }
    }

    private func color(_ tone: String?) -> Color {
        switch tone {
        case "bad": .shortfall
        case "good": .verdigrisDeep
        case "warn": .warnText
        default: .ink
        }
    }
}

private struct MiniForecast: View {
    @Environment(AppModel.self) private var app
    let points: [ChartPoint]

    var body: some View {
        let changed = points.contains { ($0.withChangeCents ?? $0.balanceCents) != $0.balanceCents }
        VStack(alignment: .leading, spacing: 6) {
            Text(app.t("assistant.chart")).font(.caption.weight(.semibold)).foregroundStyle(Color.mutedInk)
            Chart {
                ForEach(points) { p in
                    if let d = Fmt.day(p.date) {
                        LineMark(x: .value("Date", d), y: .value("Balance", Double(p.balanceCents) / 100),
                                 series: .value("Series", "now"))
                            .foregroundStyle(Color.ink)
                            .interpolationMethod(.monotone)
                            .accessibilityLabel(app.date(p.date, .dayMonth))
                            .accessibilityValue(app.money(p.balanceCents))
                        if changed, let w = p.withChangeCents {
                            LineMark(x: .value("Date", d), y: .value("Balance", Double(w) / 100),
                                     series: .value("Series", "change"))
                                .foregroundStyle(Color.copper)
                                .lineStyle(StrokeStyle(lineWidth: 2, dash: [5, 4]))
                                .interpolationMethod(.monotone)
                                .accessibilityLabel("\(app.t("assistant.withChange")), \(app.date(p.date, .dayMonth))")
                                .accessibilityValue(app.money(w))
                        }
                    }
                }
                RuleMark(y: .value("Zero", 0)).foregroundStyle(Color.shortfall.opacity(0.5)).accessibilityHidden(true)
            }
            .chartYAxis {
                AxisMarks(position: .leading, values: .automatic(desiredCount: 4)) { v in
                    AxisGridLine().foregroundStyle(Color.hairline)
                    AxisValueLabel { if let d = v.as(Double.self) { Text(compactMoney(d, app.lang)).font(.caption2) } }
                }
            }
            .chartXAxis { monthAxis(app.lang, grid: false) }
            .frame(height: 140)
            .accessibilityLabel(app.t("assistant.chart"))
            if changed {
                Legend(items: [
                    .init(label: app.t("forecast.balance"), color: .ink, style: .line),
                    .init(label: app.t("assistant.withChange"), color: .copper, style: .dashed),
                ])
            }
        }
        .padding(12)
        .background(Color.limestone, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
    }
}
