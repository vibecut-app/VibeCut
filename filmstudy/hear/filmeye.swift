// Where the eye is drawn in a frame. Nothing leaves the machine.
//
//   filmeye a.jpg b.jpg ...   -> one JSON object per line on stdout
//
// Apple's attention-based saliency (Vision): a small heat map of where a
// viewer is likely to look, and boxes around what stands out. A cut reads
// as smooth when the thing looked at before it and the thing to look at
// after it sit in the same part of the frame; this gives both positions.
// Coordinates are 0..1 from the top-left of the picture.

import CoreGraphics
import Foundation
import ImageIO
import Vision

struct Box: Encodable { let x: Double; let y: Double; let w: Double; let h: Double }
struct Out: Encodable {
    let path: String
    let x: Double?      // centre of attention
    let y: Double?
    let spread: Double? // how far attention is scattered, 0 = one point
    let peak: Double?   // the strongest value in the map, 0..1
    let boxes: [Box]
    let error: String?
}

func r3(_ v: Double) -> Double { (v * 1000).rounded() / 1000 }

func look(_ path: String) -> Out {
    guard let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: path) as CFURL, nil),
          let img = CGImageSourceCreateImageAtIndex(src, 0, nil) else {
        return Out(path: path, x: nil, y: nil, spread: nil, peak: nil, boxes: [], error: "unreadable")
    }
    let req = VNGenerateAttentionBasedSaliencyImageRequest()
    do {
        try VNImageRequestHandler(cgImage: img, options: [:]).perform([req])
    } catch {
        return Out(path: path, x: nil, y: nil, spread: nil, peak: nil, boxes: [], error: error.localizedDescription)
    }
    guard let obs = req.results?.first as? VNSaliencyImageObservation else {
        return Out(path: path, x: nil, y: nil, spread: nil, peak: nil, boxes: [], error: "no result")
    }
    let pb = obs.pixelBuffer
    CVPixelBufferLockBaseAddress(pb, .readOnly)
    defer { CVPixelBufferUnlockBaseAddress(pb, .readOnly) }
    let w = CVPixelBufferGetWidth(pb), h = CVPixelBufferGetHeight(pb)
    let rowBytes = CVPixelBufferGetBytesPerRow(pb)
    guard let base = CVPixelBufferGetBaseAddress(pb) else {
        return Out(path: path, x: nil, y: nil, spread: nil, peak: nil, boxes: [], error: "no map")
    }
    var sum = 0.0, sx = 0.0, sy = 0.0, peak = 0.0
    for yy in 0..<h {
        let row = base.advanced(by: yy * rowBytes).assumingMemoryBound(to: Float32.self)
        for xx in 0..<w {
            let v = Double(row[xx])
            sum += v; sx += v * (Double(xx) + 0.5); sy += v * (Double(yy) + 0.5)
            if v > peak { peak = v }
        }
    }
    var cx: Double? = nil, cy: Double? = nil, spread: Double? = nil
    if sum > 1e-6 {
        let mx = sx / sum, my = sy / sum
        var varSum = 0.0
        for yy in 0..<h {
            let row = base.advanced(by: yy * rowBytes).assumingMemoryBound(to: Float32.self)
            for xx in 0..<w {
                let v = Double(row[xx])
                let dx = (Double(xx) + 0.5 - mx) / Double(w), dy = (Double(yy) + 0.5 - my) / Double(h)
                varSum += v * (dx * dx + dy * dy)
            }
        }
        cx = r3(mx / Double(w)); cy = r3(my / Double(h)); spread = r3((varSum / sum).squareRoot())
    }
    // Vision's boxes have their origin at the bottom-left
    let boxes = (obs.salientObjects ?? []).map {
        Box(x: r3(Double($0.boundingBox.minX)), y: r3(1 - Double($0.boundingBox.maxY)),
            w: r3(Double($0.boundingBox.width)), h: r3(Double($0.boundingBox.height)))
    }
    return Out(path: path, x: cx, y: cy, spread: spread, peak: r3(peak), boxes: boxes, error: nil)
}

let enc = JSONEncoder()
for path in CommandLine.arguments.dropFirst() {
    if let data = try? enc.encode(look(path)), let line = String(data: data, encoding: .utf8) {
        print(line)
    }
}
