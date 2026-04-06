import AppKit
import ApplicationServices
import Foundation

struct CaptureOutput: Codable {
    let screenshot: String
    let windowRect: [Int]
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

let artifactsDir = URL(fileURLWithPath: FileManager.default.currentDirectoryPath)
    .appendingPathComponent("artifacts")
    .appendingPathComponent("rednote-captures")
try FileManager.default.createDirectory(at: artifactsDir, withIntermediateDirectories: true)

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
let screenshotURL = artifactsDir.appendingPathComponent("rednote-capture-\(timestamp).png")
let outputURL = artifactsDir.appendingPathComponent("rednote-capture-\(timestamp).json")

let capture = Process()
capture.executableURL = URL(fileURLWithPath: "/usr/sbin/screencapture")
capture.arguments = ["-x", "-R\(x),\(y),\(w),\(h)", screenshotURL.path]
try capture.run()
capture.waitUntilExit()

guard capture.terminationStatus == 0 else {
    fputs("screencapture failed\n", stderr)
    exit(1)
}

let output = CaptureOutput(screenshot: screenshotURL.path, windowRect: [x, y, w, h])
let encoder = JSONEncoder()
encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
let data = try encoder.encode(output)
try data.write(to: outputURL)
print(String(data: data, encoding: .utf8)!)
