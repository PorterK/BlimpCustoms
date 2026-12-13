import Foundation
import AVFoundation
import CoreGraphics
import CoreText
import ImageIO

// Native macOS H.264 + AAC MP4 renderer for BlimpCustoms Christmas Tree Music Preview.
// Rasterizes the ACTUAL Minecraft JSON models + 64x64 pixel-art PNG textures with pulsing
// fairy-light bloom, falling snow, pitch-colored floating Minecraft musical notes, and
// a clean actionbar HUD synchronized directly to renders/medley_timeline.json & WAV audio.

struct Vec3 {
    var x: Double
    var y: Double
    var z: Double
}

struct Texture {
    let w: Int
    let h: Int
    let data: [UInt8]
    let solid: Bool
}

struct Tri {
    let v0: Vec3, v1: Vec3, v2: Vec3
    let u0: Double, w0v: Double
    let u1: Double, w1v: Double
    let u2: Double, w2v: Double
    let n: Vec3
    let texIndex: Int
    let emissive: Bool
}

struct TimelineNote: Decodable {
    let timeSec: Double
    let inst: String
    let semi: Int
    let pitch: Double
    let vol: Double
}

struct TimelineSegment: Decodable {
    let id: String
    let title: String
    let startSec: Double
    let endSec: Double
}

struct Timeline: Decodable {
    let totalDurationSec: Double
    let segments: [TimelineSegment]
    let notes: [TimelineNote]
}

struct ModelRotation: Decodable {
    let origin: [Double]
    let axis: String
    let angle: Double
}

struct ModelFace: Decodable {
    let uv: [Double]?
    let rotation: Int?
}

struct ModelElement: Decodable {
    let from: [Double]
    let to: [Double]
    let rotation: ModelRotation?
    let shade: Bool?
    let light_emission: Int?
    let faces: [String: ModelFace]
}

struct MCModel: Decodable {
    let elements: [ModelElement]
}

func loadPNGTexture(_ path: String) -> Texture {
    let url = URL(fileURLWithPath: path)
    guard let src = CGImageSourceCreateWithURL(url as CFURL, nil),
          let cg = CGImageSourceCreateImageAtIndex(src, 0, nil) else {
        fatalError("Failed to load PNG: \(path)")
    }
    let w = cg.width
    let h = cg.height
    var data = [UInt8](repeating: 0, count: w * h * 4)
    let cs = CGColorSpaceCreateDeviceRGB()
    let ctx = CGContext(data: &data, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4,
                        space: cs, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    ctx.draw(cg, in: CGRect(x: 0, y: 0, width: w, height: h))
    return Texture(w: w, h: h, data: data, solid: false)
}

func rotPt(_ p: Vec3, origin: Vec3, axis: String, deg: Double) -> Vec3 {
    if deg == 0 { return p }
    let rad = deg * .pi / 180.0
    let c = cos(rad), s = sin(rad)
    let x = p.x - origin.x, y = p.y - origin.y, z = p.z - origin.z
    switch axis {
    case "x": return Vec3(x: x + origin.x, y: y * c - z * s + origin.y, z: y * s + z * c + origin.z)
    case "y": return Vec3(x: x * c + z * s + origin.x, y: y + origin.y, z: -x * s + z * c + origin.z)
    case "z": return Vec3(x: x * c - y * s + origin.x, y: x * s + y * c + origin.y, z: z + origin.z)
    default: return p
    }
}

func appendModel(path: String, texIndex: Int, offset: Vec3, scale: Double, rotY: Double, into tris: inout [Tri]) {
    let data = try! Data(contentsOf: URL(fileURLWithPath: path))
    let model = try! JSONDecoder().decode(MCModel.self, from: data)
    let zero = Vec3(x: 0, y: 0, z: 0)
    let pivot = Vec3(x: 8, y: 0, z: 8)

    func xform(_ v: Vec3) -> Vec3 {
        var p = rotY != 0 ? rotPt(v, origin: pivot, axis: "y", deg: rotY) : v
        p = Vec3(x: (p.x - 8.0) * scale + offset.x, y: p.y * scale + offset.y, z: (p.z - 8.0) * scale + offset.z)
        return p
    }

    for el in model.elements {
        let emissive = (el.shade == false) || ((el.light_emission ?? 0) > 0)
        let x1 = el.from[0], y1 = el.from[1], z1 = el.from[2]
        let x2 = el.to[0], y2 = el.to[1], z2 = el.to[2]

        for (dir, face) in el.faces {
            var verts: [Vec3]
            var normal: Vec3
            switch dir {
            case "north":
                verts = [Vec3(x: x2, y: y2, z: z1), Vec3(x: x1, y: y2, z: z1), Vec3(x: x1, y: y1, z: z1), Vec3(x: x2, y: y1, z: z1)]
                normal = Vec3(x: 0, y: 0, z: -1)
            case "south":
                verts = [Vec3(x: x1, y: y2, z: z2), Vec3(x: x2, y: y2, z: z2), Vec3(x: x2, y: y1, z: z2), Vec3(x: x1, y: y1, z: z2)]
                normal = Vec3(x: 0, y: 0, z: 1)
            case "east":
                verts = [Vec3(x: x2, y: y2, z: z2), Vec3(x: x2, y: y2, z: z1), Vec3(x: x2, y: y1, z: z1), Vec3(x: x2, y: y1, z: z2)]
                normal = Vec3(x: 1, y: 0, z: 0)
            case "west":
                verts = [Vec3(x: x1, y: y2, z: z1), Vec3(x: x1, y: y2, z: z2), Vec3(x: x1, y: y1, z: z2), Vec3(x: x1, y: y1, z: z1)]
                normal = Vec3(x: -1, y: 0, z: 0)
            case "up":
                verts = [Vec3(x: x1, y: y2, z: z1), Vec3(x: x2, y: y2, z: z1), Vec3(x: x2, y: y2, z: z2), Vec3(x: x1, y: y2, z: z2)]
                normal = Vec3(x: 0, y: 1, z: 0)
            case "down":
                verts = [Vec3(x: x1, y: y1, z: z2), Vec3(x: x2, y: y1, z: z2), Vec3(x: x2, y: y1, z: z1), Vec3(x: x1, y: y1, z: z1)]
                normal = Vec3(x: 0, y: -1, z: 0)
            default: continue
            }

            if let rot = el.rotation, rot.angle != 0 {
                let org = Vec3(x: rot.origin[0], y: rot.origin[1], z: rot.origin[2])
                verts = verts.map { rotPt($0, origin: org, axis: rot.axis, deg: rot.angle) }
                normal = rotPt(normal, origin: zero, axis: rot.axis, deg: rot.angle)
            }
            if rotY != 0 {
                normal = rotPt(normal, origin: zero, axis: "y", deg: rotY)
            }
            let tv = verts.map(xform)
            let uv = face.uv ?? [0, 0, 16, 16]
            var uvs: [(Double, Double)] = [(uv[0], uv[1]), (uv[2], uv[1]), (uv[2], uv[3]), (uv[0], uv[3])]
            let steps = (((face.rotation ?? 0) / 90) % 4 + 4) % 4
            for _ in 0..<steps { uvs = [uvs[3], uvs[0], uvs[1], uvs[2]] }

            tris.append(Tri(v0: tv[0], v1: tv[1], v2: tv[2], u0: uvs[0].0, w0v: uvs[0].1, u1: uvs[1].0, w1v: uvs[1].1, u2: uvs[2].0, w2v: uvs[2].1, n: normal, texIndex: texIndex, emissive: emissive))
            tris.append(Tri(v0: tv[0], v1: tv[2], v2: tv[3], u0: uvs[0].0, w0v: uvs[0].1, u1: uvs[2].0, w1v: uvs[2].1, u2: uvs[3].0, w2v: uvs[3].1, n: normal, texIndex: texIndex, emissive: emissive))
        }
    }
}

func appendSolidBox(from: Vec3, to: Vec3, texIndex: Int, into tris: inout [Tri]) {
    let x1 = from.x, y1 = from.y, z1 = from.z
    let x2 = to.x, y2 = to.y, z2 = to.z
    let faces: [([Vec3], Vec3)] = [
        ([Vec3(x: x2, y: y2, z: z1), Vec3(x: x1, y: y2, z: z1), Vec3(x: x1, y: y1, z: z1), Vec3(x: x2, y: y1, z: z1)], Vec3(x: 0, y: 0, z: -1)),
        ([Vec3(x: x1, y: y2, z: z2), Vec3(x: x2, y: y2, z: z2), Vec3(x: x2, y: y1, z: z2), Vec3(x: x1, y: y1, z: z2)], Vec3(x: 0, y: 0, z: 1)),
        ([Vec3(x: x2, y: y2, z: z2), Vec3(x: x2, y: y2, z: z1), Vec3(x: x2, y: y1, z: z1), Vec3(x: x2, y: y1, z: z2)], Vec3(x: 1, y: 0, z: 0)),
        ([Vec3(x: x1, y: y2, z: z1), Vec3(x: x1, y: y2, z: z2), Vec3(x: x1, y: y1, z: z2), Vec3(x: x1, y: y1, z: z1)], Vec3(x: -1, y: 0, z: 0)),
        ([Vec3(x: x1, y: y2, z: z1), Vec3(x: x2, y: y2, z: z1), Vec3(x: x2, y: y2, z: z2), Vec3(x: x1, y: y2, z: z2)], Vec3(x: 0, y: 1, z: 0)),
        ([Vec3(x: x1, y: y1, z: z2), Vec3(x: x2, y: y1, z: z2), Vec3(x: x2, y: y1, z: z1), Vec3(x: x1, y: y1, z: z1)], Vec3(x: 0, y: -1, z: 0)),
    ]
    for (v, n) in faces {
        tris.append(Tri(v0: v[0], v1: v[1], v2: v[2], u0: 0, w0v: 0, u1: 16, w1v: 0, u2: 16, w2v: 16, n: n, texIndex: texIndex, emissive: false))
        tris.append(Tri(v0: v[0], v1: v[2], v2: v[3], u0: 0, w0v: 0, u1: 16, w1v: 16, u2: 0, w2v: 16, n: n, texIndex: texIndex, emissive: false))
    }
}

// Minecraft's authentic 25-color rainbow note particle palette
func noteColor(_ semi: Int) -> (CGFloat, CGFloat, CGFloat) {
    let t = Double(semi) / 24.0
    let r = max(0.0, min(1.0, sin((t + 0.0) * 2.0 * .pi) * 0.5 + 0.65))
    let g = max(0.0, min(1.0, sin((t + 0.33) * 2.0 * .pi) * 0.5 + 0.65))
    let b = max(0.0, min(1.0, sin((t + 0.67) * 2.0 * .pi) * 0.5 + 0.65))
    return (CGFloat(r), CGFloat(g), CGFloat(b))
}

let root = FileManager.default.currentDirectoryPath
let nsDir = "\(root)/resourcepack/assets/blimpcustoms"
let timelineData = try! Data(contentsOf: URL(fileURLWithPath: "\(root)/renders/medley_timeline.json"))
let timeline = try! JSONDecoder().decode(Timeline.self, from: timelineData)
let wavURL = URL(fileURLWithPath: "\(root)/renders/tree_music_preview.wav")
let mp4URL = URL(fileURLWithPath: "\(root)/renders/tree_music_preview.mp4")
try? FileManager.default.removeItem(at: mp4URL)

// Load actual resource pack models & textures
var textures: [Texture] = [
    loadPNGTexture("\(nsDir)/textures/item/christmas_tree.png"),
    loadPNGTexture("\(nsDir)/textures/item/gift_red.png"),
    loadPNGTexture("\(nsDir)/textures/item/gift_green.png"),
    loadPNGTexture("\(nsDir)/textures/item/gift_peppermint.png"),
    loadPNGTexture("\(nsDir)/textures/item/gift_stack.png"),
    Texture(w: 1, h: 1, data: [84, 56, 35, 255], solid: true),     // 5: spruce trim
    Texture(w: 1, h: 1, data: [224, 238, 250, 255], solid: true),  // 6: snow top
]

var tris: [Tri] = []
// Cozy snowy island pedestal
appendSolidBox(from: Vec3(x: -20, y: -2.6, z: -20), to: Vec3(x: 20, y: -1.0, z: 20), texIndex: 5, into: &tris)
appendSolidBox(from: Vec3(x: -20.5, y: -1.0, z: -20.5), to: Vec3(x: 20.5, y: 0.0, z: 20.5), texIndex: 6, into: &tris)
// Hero Christmas tree + festive gifts orbiting around it
appendModel(path: "\(nsDir)/models/item/christmas_tree.json", texIndex: 0, offset: Vec3(x: 0, y: 0, z: 0), scale: 1.05, rotY: 0, into: &tris)
appendModel(path: "\(nsDir)/models/item/gift_red.json", texIndex: 1, offset: Vec3(x: -11.8, y: 0, z: -5.5), scale: 0.72, rotY: 22, into: &tris)
appendModel(path: "\(nsDir)/models/item/gift_green.json", texIndex: 2, offset: Vec3(x: 11.5, y: 0, z: -5.0), scale: 0.70, rotY: -18, into: &tris)
appendModel(path: "\(nsDir)/models/item/gift_peppermint.json", texIndex: 3, offset: Vec3(x: -10.2, y: 0, z: 9.8), scale: 0.68, rotY: 45, into: &tris)
appendModel(path: "\(nsDir)/models/item/gift_stack.json", texIndex: 4, offset: Vec3(x: 10.6, y: 0, z: 9.2), scale: 0.68, rotY: -35, into: &tris)

let W = 640
let H = 480
let FPS = 30
let totalFrames = Int(ceil(timeline.totalDurationSec * Double(FPS)))

// Pre-seeded falling snow particles
struct SnowFlake { let x0: Double; let y0: Double; let speed: Double; let drift: Double; let size: Int; let alpha: Double }
var snow: [SnowFlake] = []
var rngState: UInt64 = 424242
func nextRand() -> Double {
    rngState = rngState &* 6364136223846793005 &+ 1442695040888963407
    return Double((rngState >> 33) & 0x7fffffff) / Double(0x7fffffff)
}
for _ in 0..<65 {
    snow.append(SnowFlake(
        x0: nextRand() * Double(W),
        y0: nextRand() * Double(H),
        speed: 22.0 + nextRand() * 38.0,
        drift: (nextRand() - 0.5) * 18.0,
        size: nextRand() > 0.7 ? 3 : 2,
        alpha: 0.25 + nextRand() * 0.55
    ))
}

// Configure AVAssetWriter (H.264 video + AAC stereo audio)
let writer = try! AVAssetWriter(outputURL: mp4URL, fileType: .mp4)
writer.shouldOptimizeForNetworkUse = true

let videoSettings: [String: Any] = [
    AVVideoCodecKey: AVVideoCodecType.h264,
    AVVideoWidthKey: W,
    AVVideoHeightKey: H,
    AVVideoCompressionPropertiesKey: [
        AVVideoAverageBitRateKey: 2_600_000,
        AVVideoProfileLevelKey: AVVideoProfileLevelH264HighAutoLevel,
    ]
]
let videoInput = AVAssetWriterInput(mediaType: .video, outputSettings: videoSettings)
videoInput.expectsMediaDataInRealTime = false
let adaptor = AVAssetWriterInputPixelBufferAdaptor(
    assetWriterInput: videoInput,
    sourcePixelBufferAttributes: [
        kCVPixelBufferPixelFormatTypeKey as String: Int(kCVPixelFormatType_32BGRA),
        kCVPixelBufferWidthKey as String: W,
        kCVPixelBufferHeightKey as String: H,
    ]
)
writer.add(videoInput)

let audioSettings: [String: Any] = [
    AVFormatIDKey: kAudioFormatMPEG4AAC,
    AVNumberOfChannelsKey: 2,
    AVSampleRateKey: 44100,
    AVEncoderBitRateKey: 192_000,
]
let audioInput = AVAssetWriterInput(mediaType: .audio, outputSettings: audioSettings)
audioInput.expectsMediaDataInRealTime = false
writer.add(audioInput)

// Prepare audio reader BEFORE writing so video and audio interleave cleanly without stalling AVAssetWriter
let audioAsset = AVURLAsset(url: wavURL)
let audioReader = try! AVAssetReader(asset: audioAsset)
let audioTrack = audioAsset.tracks(withMediaType: .audio).first!
let readerOutput = AVAssetReaderTrackOutput(track: audioTrack, outputSettings: [
    AVFormatIDKey: kAudioFormatLinearPCM,
    AVLinearPCMBitDepthKey: 16,
    AVLinearPCMIsBigEndianKey: false,
    AVLinearPCMIsFloatKey: false,
    AVLinearPCMIsNonInterleaved: false,
])
audioReader.add(readerOutput)
audioReader.startReading()

guard writer.startWriting() else { fatalError("startWriting failed: \(String(describing: writer.error))") }
writer.startSession(atSourceTime: .zero)

// Feed audio track asynchronously so AVAssetWriter interleaves audio & video smoothly
let audioDone = DispatchSemaphore(value: 0)
let audioQueue = DispatchQueue(label: "blimpcustoms.audio")
audioInput.requestMediaDataWhenReady(on: audioQueue) {
    while audioInput.isReadyForMoreMediaData {
        if let sampleBuf = readerOutput.copyNextSampleBuffer() {
            audioInput.append(sampleBuf)
        } else {
            audioInput.markAsFinished()
            audioDone.signal()
            break
        }
    }
}

// Reusable pixel buffers for fast rasterization
var rgba = [UInt8](repeating: 0, count: W * H * 4)
var zbuf = [Float](repeating: .infinity, count: W * H)
var glowR = [Float](repeating: 0, count: W * H)
var glowG = [Float](repeating: 0, count: W * H)
var glowB = [Float](repeating: 0, count: W * H)
let cs = CGColorSpaceCreateDeviceRGB()
let titleFont = CTFontCreateWithName("HelveticaNeue-Bold" as CFString, 17, nil)
let subFont = CTFontCreateWithName("HelveticaNeue-Medium" as CFString, 12, nil)
let noteFont = CTFontCreateWithName("HelveticaNeue-Bold" as CFString, 22, nil)

func drawText(_ ctx: CGContext, _ str: String, font: CTFont, x: CGFloat, y: CGFloat, color: CGColor, centered: Bool = false) {
    let attrs: [NSAttributedString.Key: Any] = [
        NSAttributedString.Key(kCTFontAttributeName as String): font,
        NSAttributedString.Key(kCTForegroundColorAttributeName as String): color,
    ]
    let attrStr = NSAttributedString(string: str, attributes: attrs)
    let line = CTLineCreateWithAttributedString(attrStr)
    var drawX = x
    if centered {
        let bounds = CTLineGetBoundsWithOptions(line, [])
        drawX = x - bounds.width * 0.5
    }
    ctx.textPosition = CGPoint(x: drawX, y: y)
    CTLineDraw(line, ctx)
}

let center = Vec3(x: 0, y: 15.0, z: 0)
let lLen = sqrt(0.42 * 0.42 + 0.78 * 0.78 + 0.46 * 0.46)
let ldx = 0.42 / lLen, ldy = 0.78 / lLen, ldz = -0.46 / lLen
let fovScale = Double(min(W, H)) * 1.18
let cx = Double(W) * 0.5
let cy = Double(H) * 0.53

var savedSampleFrame = false

print("Rendering \(totalFrames) frames (\(String(format: "%.1f", timeline.totalDurationSec))s @ \(FPS)fps)...")

for frameIdx in 0..<totalFrames {
    let t = Double(frameIdx) / Double(FPS)

    // Determine active tune & pulse intensity from recent note attacks
    var activeSeg: TimelineSegment? = nil
    for seg in timeline.segments {
        if t >= seg.startSec - 0.15 && t <= seg.endSec + 0.4 {
            activeSeg = seg
            break
        }
    }
    var beatPulse = 0.0
    var activeNotes: [TimelineNote] = []
    for n in timeline.notes {
        let dt = t - n.timeSec
        if dt >= 0 && dt < 1.25 {
            if n.inst != "BASS" { activeNotes.append(n) }
            if dt < 0.25 { beatPulse = max(beatPulse, (1.0 - dt / 0.25) * n.vol) }
        }
    }

    // 1. Cozy winter night sky backdrop
    for y in 0..<H {
        let f = Double(y) / Double(H - 1)
        let r = UInt8(11.0 + f * 15.0)
        let g = UInt8(18.0 + f * 18.0)
        let b = UInt8(36.0 + f * 24.0)
        let row = y * W * 4
        for x in 0..<W {
            let i = row + x * 4
            rgba[i] = b; rgba[i + 1] = g; rgba[i + 2] = r; rgba[i + 3] = 255
        }
    }

    // Background falling snow
    for sf in snow {
        let sy = Int((sf.y0 + t * sf.speed).truncatingRemainder(dividingBy: Double(H)))
        var sx = Int((sf.x0 + t * sf.drift + sin(t * 1.3 + sf.y0) * 6.0).truncatingRemainder(dividingBy: Double(W)))
        if sx < 0 { sx += W }
        let a = sf.alpha
        for dy in 0..<sf.size {
            let py = sy + dy
            if py >= H { continue }
            for dx in 0..<sf.size {
                let px = sx + dx
                if px >= W { continue }
                let idx = (py * W + px) * 4
                rgba[idx] = UInt8(min(255.0, Double(rgba[idx]) * (1 - a) + 255.0 * a))
                rgba[idx + 1] = UInt8(min(255.0, Double(rgba[idx + 1]) * (1 - a) + 255.0 * a))
                rgba[idx + 2] = UInt8(min(255.0, Double(rgba[idx + 2]) * (1 - a) + 255.0 * a))
            }
        }
    }

    // 2. Smooth 3D turntable camera orbiting the tree
    let yawDeg = 20.0 + t * 14.0
    let pitchDeg = 16.5 + sin(t * 0.45) * 2.5
    let yaw = yawDeg * .pi / 180.0
    let pitch = pitchDeg * .pi / 180.0
    let dist = 54.0
    let camX = center.x + dist * sin(yaw) * cos(pitch)
    let camY = center.y + dist * sin(pitch)
    let camZ = center.z - dist * cos(yaw) * cos(pitch)

    var fx = center.x - camX, fy = center.y - camY, fz = center.z - camZ
    let fl = sqrt(fx * fx + fy * fy + fz * fz)
    fx /= fl; fy /= fl; fz /= fl

    var rx = fz, rz = -fx
    let rl = sqrt(rx * rx + rz * rz)
    rx /= rl; rz /= rl
    let ux = fy * rz
    let uy = fz * rx - fx * rz
    let uz = -fy * rx

    for i in 0..<(W * H) {
        zbuf[i] = .infinity
        glowR[i] = 0; glowG[i] = 0; glowB[i] = 0
    }

    var emissiveSpots: [(Double, Double, Double, Double, Double, Double)] = []
    let glowBoost = 1.15 + beatPulse * 0.32

    for tri in tris {
        let vx = tri.v0.x - camX, vy = tri.v0.y - camY, vz = tri.v0.z - camZ
        if vx * tri.n.x + vy * tri.n.y + vz * tri.n.z > 0.001 { continue }

        // Project 3 vertices
        let dx0 = tri.v0.x - camX, dy0 = tri.v0.y - camY, dz0 = tri.v0.z - camZ
        let cz0 = dx0 * fx + dy0 * fy + dz0 * fz
        if cz0 <= 1.0 { continue }
        let iz0 = 1.0 / cz0
        let sx0 = cx + (dx0 * rx + dz0 * rz) * fovScale * iz0
        let sy0 = cy - (dx0 * ux + dy0 * uy + dz0 * uz) * fovScale * iz0

        let dx1 = tri.v1.x - camX, dy1 = tri.v1.y - camY, dz1 = tri.v1.z - camZ
        let cz1 = dx1 * fx + dy1 * fy + dz1 * fz
        if cz1 <= 1.0 { continue }
        let iz1 = 1.0 / cz1
        let sx1 = cx + (dx1 * rx + dz1 * rz) * fovScale * iz1
        let sy1 = cy - (dx1 * ux + dy1 * uy + dz1 * uz) * fovScale * iz1

        let dx2 = tri.v2.x - camX, dy2 = tri.v2.y - camY, dz2 = tri.v2.z - camZ
        let cz2 = dx2 * fx + dy2 * fy + dz2 * fz
        if cz2 <= 1.0 { continue }
        let iz2 = 1.0 / cz2
        let sx2 = cx + (dx2 * rx + dz2 * rz) * fovScale * iz2
        let sy2 = cy - (dx2 * ux + dy2 * uy + dz2 * uz) * fovScale * iz2

        let minX = max(0, Int(floor(min(sx0, min(sx1, sx2)))))
        let maxX = min(W - 1, Int(ceil(max(sx0, max(sx1, sx2)))))
        let minY = max(0, Int(floor(min(sy0, min(sy1, sy2)))))
        let maxY = min(H - 1, Int(ceil(max(sy0, max(sy1, sy2)))))
        if minX > maxX || minY > maxY { continue }

        let area = (sx1 - sx0) * (sy2 - sy0) - (sx2 - sx0) * (sy1 - sy0)
        if abs(area) < 0.001 { continue }
        let invArea = 1.0 / area

        let shadeR: Double, shadeG: Double, shadeB: Double
        if tri.emissive {
            shadeR = glowBoost; shadeG = glowBoost; shadeB = glowBoost
        } else {
            let ndotl = max(0.0, tri.n.x * ldx + tri.n.y * ldy + tri.n.z * ldz)
            let upBias = 0.5 + 0.5 * tri.n.y
            let base = 0.45 + 0.37 * ndotl + 0.14 * upBias + beatPulse * 0.04
            shadeR = base * 0.97; shadeG = base * 0.99; shadeB = base * 1.08
        }

        let tex = textures[tri.texIndex]
        let tw = tex.w, th = tex.h
        let u0z = tri.u0 * iz0, v0z = tri.w0v * iz0
        let u1z = tri.u1 * iz1, v1z = tri.w1v * iz1
        let u2z = tri.u2 * iz2, v2z = tri.w2v * iz2

        var emX = 0.0, emY = 0.0, emN = 0.0, emR = 0.0, emG = 0.0, emB = 0.0

        for y in minY...maxY {
            let py = Double(y) + 0.5
            let rowIdx = y * W
            for x in minX...maxX {
                let px = Double(x) + 0.5
                let w0 = ((sx1 - px) * (sy2 - py) - (sx2 - px) * (sy1 - py)) * invArea
                let w1 = ((sx2 - px) * (sy0 - py) - (sx0 - px) * (sy2 - py)) * invArea
                let w2 = 1.0 - w0 - w1
                if w0 < -0.0005 || w1 < -0.0005 || w2 < -0.0005 { continue }

                let invZ = w0 * iz0 + w1 * iz1 + w2 * iz2
                let depth = Float(1.0 / invZ)
                let idx = rowIdx + x
                if depth >= zbuf[idx] { continue }

                let cr: Double, cg: Double, cb: Double
                if tex.solid {
                    cr = Double(tex.data[0]); cg = Double(tex.data[1]); cb = Double(tex.data[2])
                } else {
                    let u = (w0 * u0z + w1 * u1z + w2 * u2z) * Double(depth)
                    let v = (w0 * v0z + w1 * v1z + w2 * v2z) * Double(depth)
                    let tx = max(0, min(tw - 1, Int(floor((u / 16.0) * Double(tw)))))
                    let ty = max(0, min(th - 1, Int(floor((v / 16.0) * Double(th)))))
                    let ti4 = (ty * tw + tx) * 4
                    if tex.data[ti4 + 3] < 128 { continue }
                    cr = Double(tex.data[ti4]); cg = Double(tex.data[ti4 + 1]); cb = Double(tex.data[ti4 + 2])
                }

                zbuf[idx] = depth
                let o4 = idx * 4
                // BGRA pixel layout for CVPixelBuffer
                rgba[o4] = UInt8(min(255.0, cb * shadeB))
                rgba[o4 + 1] = UInt8(min(255.0, cg * shadeG))
                rgba[o4 + 2] = UInt8(min(255.0, cr * shadeR))
                rgba[o4 + 3] = 255

                if tri.emissive {
                    emX += Double(x); emY += Double(y); emN += 1.0
                    emR += cr; emG += cg; emB += cb
                }
            }
        }
        if emN > 0 {
            emissiveSpots.append((emX / emN, emY / emN, emR / emN, emG / emN, emB / emN,
                                  min(20.0, 7.0 + sqrt(emN) * 1.15 + beatPulse * 4.5)))
        }
    }

    // Warm fairy-light bloom pass pulsing subtly with the notes!
    for (gx, gy, r, g, b, rad) in emissiveSpots {
        let rInt = Int(ceil(rad))
        let x0 = max(0, Int(floor(gx)) - rInt), x1 = min(W - 1, Int(ceil(gx)) + rInt)
        let y0 = max(0, Int(floor(gy)) - rInt), y1 = min(H - 1, Int(ceil(gy)) + rInt)
        let invR = 1.0 / rad
        let gain = 0.21 + beatPulse * 0.08
        for y in y0...y1 {
            let dy = Double(y) - gy
            let rowIdx = y * W
            for x in x0...x1 {
                let d = hypot(Double(x) - gx, dy) * invR
                if d >= 1.0 { continue }
                let fall = Float((1.0 - d) * (1.0 - d) * gain)
                let idx = rowIdx + x
                glowR[idx] += Float(r) * fall
                glowG[idx] += Float(g) * fall
                glowB[idx] += Float(b) * fall
            }
        }
    }
    for i in 0..<(W * H) {
        if glowR[i] > 0.5 || glowG[i] > 0.5 || glowB[i] > 0.5 {
            let o4 = i * 4
            rgba[o4] = UInt8(min(255.0, Double(rgba[o4]) + Double(glowB[i])))
            rgba[o4 + 1] = UInt8(min(255.0, Double(rgba[o4 + 1]) + Double(glowG[i])))
            rgba[o4 + 2] = UInt8(min(255.0, Double(rgba[o4 + 2]) + Double(glowR[i])))
        }
    }

    // 3. Draw floating rainbow Minecraft musical notes + crisp actionbar HUD via CoreGraphics
    var pixelBufferOpt: CVPixelBuffer?
    CVPixelBufferPoolCreatePixelBuffer(nil, adaptor.pixelBufferPool!, &pixelBufferOpt)
    guard let pb = pixelBufferOpt else { fatalError("Failed to allocate CVPixelBuffer") }
    CVPixelBufferLockBaseAddress(pb, [])
    let basePtr = CVPixelBufferGetBaseAddress(pb)!
    let bpr = CVPixelBufferGetBytesPerRow(pb)
    rgba.withUnsafeBytes { raw in
        let srcBase = raw.baseAddress!
        for y in 0..<H {
            memcpy(basePtr.advanced(by: y * bpr), srcBase.advanced(by: y * W * 4), W * 4)
        }
    }

    let ctx = CGContext(data: basePtr, width: W, height: H, bitsPerComponent: 8, bytesPerRow: bpr,
                        space: cs, bitmapInfo: CGBitmapInfo.byteOrder32Little.rawValue | CGImageAlphaInfo.premultipliedFirst.rawValue)!

    // Floating rainbow Minecraft NOTE particles rising from the tree on every note!
    for n in activeNotes {
        let dt = t - n.timeSec
        let alpha = CGFloat(max(0.0, 1.0 - dt / 1.25))
        let lane = (Double(n.semi - 12) / 12.0) * 95.0
        let sway = sin(dt * 5.0 + Double(n.semi)) * 10.0
        let nx = CGFloat(Double(W) * 0.5 + lane + sway)
        let ny = CGFloat(Double(H) * 0.52 + dt * 78.0 + Double(n.semi % 4) * 14.0)
        let (nr, ng, nb) = noteColor(n.semi)
        let col = CGColor(colorSpace: cs, components: [nr, ng, nb, alpha])!
        let sym = n.inst == "BELL" ? "♪" : (n.inst == "CHIME" ? "♫" : "♩")
        drawText(ctx, sym, font: noteFont, x: nx, y: ny, color: col, centered: true)
    }

    // Top subtle badge: BlimpCustoms · Note-Block Tree Music
    ctx.setFillColor(CGColor(colorSpace: cs, components: [0.06, 0.09, 0.16, 0.72])!)
    let topRect = CGRect(x: 16, y: CGFloat(H) - 42, width: 256, height: 28)
    let topPath = CGPath(roundedRect: topRect, cornerWidth: 8, cornerHeight: 8, transform: nil)
    ctx.addPath(topPath); ctx.fillPath()
    drawText(ctx, "BlimpCustoms · Tree Music Box", font: subFont, x: 28, y: CGFloat(H) - 32,
             color: CGColor(colorSpace: cs, components: [0.90, 0.94, 1.0, 0.92])!)

    // Bottom Minecraft-style Actionbar HUD + song progress bar
    let barW: CGFloat = 460
    let barH: CGFloat = 58
    let barX = (CGFloat(W) - barW) * 0.5
    let barY: CGFloat = 18
    ctx.setFillColor(CGColor(colorSpace: cs, components: [0.05, 0.08, 0.14, 0.84])!)
    ctx.addPath(CGPath(roundedRect: CGRect(x: barX, y: barY, width: barW, height: barH), cornerWidth: 10, cornerHeight: 10, transform: nil))
    ctx.fillPath()
    ctx.setStrokeColor(CGColor(colorSpace: cs, components: [1.0, 1.0, 1.0, 0.14])!)
    ctx.setLineWidth(1.0)
    ctx.addPath(CGPath(roundedRect: CGRect(x: barX, y: barY, width: barW, height: barH), cornerWidth: 10, cornerHeight: 10, transform: nil))
    ctx.strokePath()

    let songTitle = activeSeg != nil ? "♪  Now playing: \(activeSeg!.title)" : "♪  BlimpCustoms Christmas Tree"
    drawText(ctx, songTitle, font: titleFont, x: CGFloat(W) * 0.5, y: barY + 32,
             color: CGColor(colorSpace: cs, components: [1.0, 0.89, 0.42, 1.0])!, centered: true)

    // 4-song timeline progress bar
    let progW: CGFloat = barW - 44
    let progX = barX + 22
    let progY = barY + 13
    ctx.setFillColor(CGColor(colorSpace: cs, components: [1.0, 1.0, 1.0, 0.16])!)
    ctx.addPath(CGPath(roundedRect: CGRect(x: progX, y: progY, width: progW, height: 5), cornerWidth: 2.5, cornerHeight: 2.5, transform: nil))
    ctx.fillPath()
    let frac = CGFloat(max(0.0, min(1.0, t / timeline.totalDurationSec)))
    ctx.setFillColor(CGColor(colorSpace: cs, components: [0.32, 0.83, 0.48, 1.0])!)
    ctx.addPath(CGPath(roundedRect: CGRect(x: progX, y: progY, width: max(6, progW * frac), height: 5), cornerWidth: 2.5, cornerHeight: 2.5, transform: nil))
    ctx.fillPath()

    // Save one still PNG mid-Jingle-Bells (~2.5s) for visual inspection
    if !savedSampleFrame && frameIdx == 75 {
        savedSampleFrame = true
        if let snap = ctx.makeImage(),
           let dest = CGImageDestinationCreateWithURL(URL(fileURLWithPath: "\(root)/renders/tree_music_frame.png") as CFURL, "public.png" as CFString, 1, nil) {
            CGImageDestinationAddImage(dest, snap, nil)
            CGImageDestinationFinalize(dest)
        }
    }

    CVPixelBufferUnlockBaseAddress(pb, [])

    while !videoInput.isReadyForMoreMediaData { Thread.sleep(forTimeInterval: 0.002) }
    adaptor.append(pb, withPresentationTime: CMTime(value: CMTimeValue(frameIdx), timescale: CMTimeScale(FPS)))
}

videoInput.markAsFinished()
audioDone.wait()
print("Video & audio tracks encoded. Finalizing MP4...")

let sem = DispatchSemaphore(value: 0)
writer.finishWriting { sem.signal() }
sem.wait()

if writer.status == .completed {
    print("SUCCESS: Wrote \(mp4URL.path)")
} else {
    fatalError("AVAssetWriter failed: \(String(describing: writer.error))")
}
