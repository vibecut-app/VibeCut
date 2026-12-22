// What is heard in a film's sound, second by second, named. Nothing leaves the machine.
//
//   filmsound a.wav   -> one JSON object on stdout
//
// VibeCut's own helper (web/backend/sound/vibesound.swift) keeps four
// groups: voice, music, singing, laughter. Studying a film's sound design
// asks a wider question -- is this a train, a crowd, a drum, footsteps, or
// the score? -- so this one keeps the classifier's own top names for every
// window. Apple's built-in sound classifier (SoundAnalysis, version1,
// about 300 classes), windows of one second, half overlapped.

import AVFoundation
import Foundation
import SoundAnalysis

struct Heard: Encodable {
    let name: String
    let p: Double
}

struct Window: Encodable {
    let t: Double
    let d: Double
    let top: [Heard]
}

struct Out: Encodable {
    let windows: [Window]
    let error: String?
}

final class Collector: NSObject, SNResultsObserving {
    var windows: [Window] = []
    var failure: String?

    func request(_ request: SNRequest, didProduce result: SNResult) {
        guard let r = result as? SNClassificationResult else { return }
        let best = r.classifications.sorted { $0.confidence > $1.confidence }.prefix(6)
            .filter { $0.confidence >= 0.05 }
            .map { Heard(name: $0.identifier, p: (Double($0.confidence) * 1000).rounded() / 1000) }
        windows.append(Window(t: r.timeRange.start.seconds, d: r.timeRange.duration.seconds, top: Array(best)))
    }

    func request(_ request: SNRequest, didFailWithError error: Error) {
        failure = error.localizedDescription
    }
}

func analyse(_ path: String) -> Out {
    do {
        let req = try SNClassifySoundRequest(classifierIdentifier: .version1)
        req.windowDuration = CMTime(seconds: 1.0, preferredTimescale: 1000)
        req.overlapFactor = 0.5
        let analyzer = try SNAudioFileAnalyzer(url: URL(fileURLWithPath: path))
        let c = Collector()
        try analyzer.add(req, withObserver: c)
        analyzer.analyze()
        return Out(windows: c.windows, error: c.failure)
    } catch {
        return Out(windows: [], error: error.localizedDescription)
    }
}

if let path = CommandLine.arguments.dropFirst().first,
   let data = try? JSONEncoder().encode(analyse(path)), let line = String(data: data, encoding: .utf8) {
    print(line)
}
