// Voice input (Speech framework, el-GR / en-GB) and spoken replies (AVSpeechSynthesizer). CC BY-SA 4.0.
import AVFoundation
import Observation
import Speech

@Observable
final class SpeechController {
    enum Failure: Equatable { case denied, unavailable }

    var listening = false
    var transcript = ""
    var failure: Failure?

    private var engine: AVAudioEngine?
    private var request: SFSpeechAudioBufferRecognitionRequest?
    private var task: SFSpeechRecognitionTask?
    private let synthesizer = AVSpeechSynthesizer()
    /// Called with the final transcript when listening stops on its own.
    var onFinal: ((String) -> Void)?

    func toggle(lang: Lang) async {
        if listening { stop(send: true) } else { await start(lang: lang) }
    }

    func start(lang: Lang) async {
        failure = nil
        transcript = ""
        stopSpeaking()
        guard await Self.requestSpeechAuth() == .authorized, await AVAudioApplication.requestRecordPermission() else {
            failure = .denied
            return
        }
        guard let recognizer = SFSpeechRecognizer(locale: Locale(identifier: lang.speechIdentifier)), recognizer.isAvailable else {
            failure = .unavailable
            return
        }
        do {
            let session = AVAudioSession.sharedInstance()
            try session.setCategory(.playAndRecord, mode: .measurement, options: [.duckOthers, .defaultToSpeaker])
            try session.setActive(true, options: .notifyOthersOnDeactivation)

            let engine = AVAudioEngine()
            let request = SFSpeechAudioBufferRecognitionRequest()
            request.shouldReportPartialResults = true
            if recognizer.supportsOnDeviceRecognition { request.requiresOnDeviceRecognition = false }
            try Self.installTap(on: engine, feeding: request)
            engine.prepare()
            try engine.start()
            self.engine = engine
            self.request = request
            listening = true
            task = Self.recognize(recognizer, request) { [weak self] text, isFinal in
                Task { @MainActor in
                    guard let self, self.listening else { return }
                    if let text { self.transcript = text }
                    if isFinal { self.stop(send: true) }
                }
            }
        } catch {
            failure = .unavailable
            stop(send: false)
        }
    }

    func stop(send: Bool) {
        guard listening || engine != nil else { return }
        listening = false
        engine?.stop()
        engine?.inputNode.removeTap(onBus: 0)
        request?.endAudio()
        task?.cancel()
        engine = nil
        request = nil
        task = nil
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
        let text = transcript.trimmingCharacters(in: .whitespacesAndNewlines)
        if send, !text.isEmpty { onFinal?(text) }
    }

    func speak(_ text: String, lang: Lang) {
        stopSpeaking()
        try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .spokenAudio, options: [.duckOthers])
        try? AVAudioSession.sharedInstance().setActive(true)
        let u = AVSpeechUtterance(string: text)
        u.voice = AVSpeechSynthesisVoice(language: lang.speechIdentifier)
        u.rate = AVSpeechUtteranceDefaultSpeechRate
        synthesizer.speak(u)
    }

    func stopSpeaking() {
        if synthesizer.isSpeaking { synthesizer.stopSpeaking(at: .immediate) }
    }

    // MARK: Off-main helpers (the audio tap and recogniser callbacks run on background queues).

    private nonisolated static func requestSpeechAuth() async -> SFSpeechRecognizerAuthorizationStatus {
        await withCheckedContinuation { c in
            SFSpeechRecognizer.requestAuthorization { c.resume(returning: $0) }
        }
    }

    private nonisolated static func installTap(on engine: AVAudioEngine, feeding request: SFSpeechAudioBufferRecognitionRequest) throws {
        let input = engine.inputNode
        let format = input.outputFormat(forBus: 0)
        guard format.sampleRate > 0, format.channelCount > 0 else {
            throw NSError(domain: "Pyxis.Speech", code: 1)
        }
        input.installTap(onBus: 0, bufferSize: 1024, format: format) { buffer, _ in
            request.append(buffer)
        }
    }

    private nonisolated static func recognize(
        _ recognizer: SFSpeechRecognizer,
        _ request: SFSpeechAudioBufferRecognitionRequest,
        update: @escaping @Sendable (String?, Bool) -> Void
    ) -> SFSpeechRecognitionTask {
        recognizer.recognitionTask(with: request) { result, error in
            update(result?.bestTranscription.formattedString, (result?.isFinal ?? false) || error != nil)
        }
    }
}
