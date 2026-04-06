import AppKit
import ApplicationServices
import Foundation
import Vision

struct OCRLine: Codable {
    let text: String
    let confidence: Float
    let bbox: [Double]
}

struct OCROutput: Codable {
    let keyword: String
    let screenshot: String
    let windowRect: [Int]
    let lines: [OCRLine]
}

func axAttr(_ element: AXUIElement, _ name: String) -> AnyObject? {
    var value: CFTypeRef?
    let result = AXUIElementCopyAttributeValue(element, name as CFString, &value)
    return result == .success ? value : nil
}

func cgPoint(from value: AnyObject?) -> CGPoint? {
    guard let value, CFGetTypeID(value) == AXValueGetTypeID() else { return nil }
    let axValue = unsafeBitCast(value, to: AXValue.self)
    guard AXValueGetType(axValue) == .cgPoint else { return nil }
    var point = CGPoint.zero
    guard AXValueGetValue(axValue, .cgPoint, &point) else { return nil }
    return point
}

func cgSize(from value: AnyObject?) -> CGSize? {
    guard let value, CFGetTypeID(value) == AXValueGetTypeID() else { return nil }
    let axValue = unsafeBitCast(value, to: AXValue.self)
    guard AXValueGetType(axValue) == .cgSize else { return nil }
    var size = CGSize.zero
    guard AXValueGetValue(axValue, .cgSize, &size) else { return nil }
    return size
}

let keyword = CommandLine.arguments.dropFirst().first ?? "宠物烘焙"
let encoded = keyword.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed) ?? keyword
let artifactsDir = URL(fileURLWithPath: FileManager.default.currentDirectoryPath)
    .appendingPathComponent("artifacts")
    .appendingPathComponent("rednote-ocr")

try FileManager.default.createDirectory(at: artifactsDir, withIntermediateDirectories: true)

let urlString = "xhsdiscover://search/result?keyword=\(encoded)"
if let url = URL(string: urlString) {
    NSWorkspace.shared.open(url)
}

sleep(3)

guard let app = NSRunningApplication.runningApplications(withBundleIdentifier: "com.xingin.discover").first else {
    fputs("rednote is not running\n", stderr)
    exit(1)
}

app.activate()
usleep(500_000)

let appElement = AXUIElementCreateApplication(app.processIdentifier)
guard let windows = axAttr(appElement, kAXWindowsAttribute) as? [AXUIElement],
      let window = windows.first,
      let origin = cgPoint(from: axAttr(window, kAXPositionAttribute)),
      let size = cgSize(from: axAttr(window, kAXSizeAttribute))
else {
    fputs("failed to resolve rednote window bounds\n", stderr)
    exit(1)
}

let x = Int(origin.x.rounded())
let y = Int(origin.y.rounded())
let w = Int(size.width.rounded())
let h = Int(size.height.rounded())

let timestamp = ISO8601DateFormatter().string(from: Date()).replacingOccurrences(of: ":", with: "-")
let screenshotURL = artifactsDir.appendingPathComponent("rednote-\(timestamp).png")
let outputURL = artifactsDir.appendingPathComponent("rednote-\(timestamp).json")

let capture = Process()
capture.executableURL = URL(fileURLWithPath: "/usr/sbin/screencapture")
capture.arguments = ["-x", "-R\(x),\(y),\(w),\(h)", screenshotURL.path]
try capture.run()
capture.waitUntilExit()

guard capture.terminationStatus == 0 else {
    fputs("screencapture failed\n", stderr)
    exit(1)
}

guard let image = NSImage(contentsOf: screenshotURL),
      let tiff = image.tiffRepresentation,
      let bitmap = NSBitmapImageRep(data: tiff),
      let cgImage = bitmap.cgImage
else {
    fputs("failed to load screenshot\n", stderr)
    exit(1)
}

let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = false
request.recognitionLanguages = ["zh-Hans", "en-US"]

let handler = VNImageRequestHandler(cgImage: cgImage, options: [:])
try handler.perform([request])

let observations = request.results ?? []
let lines: [OCRLine] = observations.compactMap { observation in
    guard let candidate = observation.topCandidates(1).first else { return nil }
    return OCRLine(
        text: candidate.string,
        confidence: candidate.confidence,
        bbox: [
            Double(observation.boundingBox.origin.x),
            Double(observation.boundingBox.origin.y),
            Double(observation.boundingBox.size.width),
            Double(observation.boundingBox.size.height),
        ]
    )
}

let output = OCROutput(
    keyword: keyword,
    screenshot: screenshotURL.path,
    windowRect: [x, y, w, h],
    lines: lines
)

let encoder = JSONEncoder()
encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
let data = try encoder.encode(output)
try data.write(to: outputURL)
print(String(data: data, encoding: .utf8)!)
