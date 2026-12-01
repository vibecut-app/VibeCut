// vibebody a.jpg b.jpg ...   (macOS 12+)
//
// Where the people are when their faces aren't seen: someone walking away
// from the camera, filmed from behind, has no face for vibevision --faces
// to find, and a crop that only follows faces keeps the middle of the
// picture and cuts their head off. Vision's human rectangles find the whole
// body either way. A separate helper from vibevision on purpose: if this one
// fails to build, faces, labels and text still work.
//
// One JSON line per image: {"path": ..., "bodies": [[x, y, w, h], ...]}
// normalised, origin bottom-left (as Vision gives them).

import Foundation
import Vision

struct Out: Encodable {
    let path: String
    let bodies: [[Double]]
}

let enc = JSONEncoder()
for p in CommandLine.arguments.dropFirst() {
    let req = VNDetectHumanRectanglesRequest()
    if #available(macOS 12.0, *) {
        req.upperBodyOnly = false
    }
    let handler = VNImageRequestHandler(url: URL(fileURLWithPath: p), options: [:])
    var boxes: [[Double]] = []
    if (try? handler.perform([req])) != nil {
        for o in req.results ?? [] {
            let b = o.boundingBox
            boxes.append([Double(b.origin.x), Double(b.origin.y), Double(b.size.width), Double(b.size.height)])
        }
    }
    if let d = try? enc.encode(Out(path: p, bodies: boxes)), let s = String(data: d, encoding: .utf8) {
        print(s)
    }
}
