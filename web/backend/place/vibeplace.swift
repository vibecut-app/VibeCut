// Place names for a clip's GPS, for captions ("Shibuya", "Golden Gate Park").
//
//   vibeplace 35.659,139.700 37.769,-122.486 ...   -> one JSON object per line
//   vibeplace --poi 40.8075,-73.9626 ...            -> the named places around
//                                                      each point (venues), nearest first
//
// Apple's geocoder on this Mac. It sends only the coordinates to Apple's
// free location service (no frames, no audio, no key, no cost) and returns
// the neighbourhood, city and any named place there. Apple throttles it, so
// callers round coordinates and cache answers; one request at a time here.

import CoreLocation
import Foundation
import MapKit

struct Out: Encodable {
    let at: String
    let name: String?
    let place: String?      // a named place: a park, a landmark, a venue
    let area: String?       // neighbourhood
    let city: String?
    let country: String?
    let error: String?
}

func lookup(_ at: String) async -> Out {
    let p = at.split(separator: ",").compactMap { Double($0.trimmingCharacters(in: .whitespaces)) }
    guard p.count == 2 else { return Out(at: at, name: nil, place: nil, area: nil, city: nil, country: nil, error: "bad coordinate") }
    do {
        let marks = try await CLGeocoder().reverseGeocodeLocation(CLLocation(latitude: p[0], longitude: p[1]))
        guard let m = marks.first else { return Out(at: at, name: nil, place: nil, area: nil, city: nil, country: nil, error: "nothing there") }
        return Out(at: at, name: m.name, place: m.areasOfInterest?.first, area: m.subLocality,
                   city: m.locality, country: m.country, error: nil)
    } catch {
        return Out(at: at, name: nil, place: nil, area: nil, city: nil, country: nil, error: error.localizedDescription)
    }
}

// A venue near a point: the restaurant, cafe, park or museum the clip was
// most likely filmed in. Apple Maps' own points of interest, by category,
// so places.py can insist the picture agrees (food on screen, a restaurant
// here) before a name goes on screen. Only the coordinates leave the Mac.
struct Poi: Encodable {
    let name: String
    let cat: String?        // MKPointOfInterestCategory raw value, "MKPOICategoryRestaurant"
    let m: Double           // metres from the point
}

struct PoiOut: Encodable {
    let at: String
    let pois: [Poi]
    let error: String?
}

let POI_RADIUS_M = 120.0    // wider than the match radius, so neighbours are seen too (ambiguity)

func venues(_ at: String) async -> PoiOut {
    let p = at.split(separator: ",").compactMap { Double($0.trimmingCharacters(in: .whitespaces)) }
    guard p.count == 2 else { return PoiOut(at: at, pois: [], error: "bad coordinate") }
    let here = CLLocation(latitude: p[0], longitude: p[1])
    let req = MKLocalPointsOfInterestRequest(center: here.coordinate, radius: POI_RADIUS_M)
    do {
        let resp = try await MKLocalSearch(request: req).start()
        var out: [Poi] = []
        for item in resp.mapItems {
            guard let name = item.name else { continue }
            let loc: CLLocation?
            if #available(macOS 26, *) { loc = item.location } else { loc = item.placemark.location }
            guard let loc else { continue }
            out.append(Poi(name: name, cat: item.pointOfInterestCategory?.rawValue, m: (loc.distance(from: here) * 10).rounded() / 10))
        }
        out.sort { $0.m < $1.m }
        return PoiOut(at: at, pois: out, error: nil)
    } catch {
        return PoiOut(at: at, pois: [], error: error.localizedDescription)
    }
}

let enc = JSONEncoder()
var args = Array(CommandLine.arguments.dropFirst())
let poiMode = args.first == "--poi"
if poiMode { args.removeFirst() }
for at in args {
    let data: Data?
    if poiMode {
        data = try? enc.encode(await venues(at))
    } else {
        data = try? enc.encode(await lookup(at))
    }
    if let d = data, let line = String(data: d, encoding: .utf8) {
        print(line)
        fflush(stdout)
    }
    try? await Task.sleep(nanoseconds: 300_000_000)   // stay under Apple's rate limit
}
