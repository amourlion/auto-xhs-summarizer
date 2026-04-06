import AppKit
import ApplicationServices
import Foundation

func copyAttribute(_ element: AXUIElement, _ name: String) -> AnyObject? {
    var value: CFTypeRef?
    let result = AXUIElementCopyAttributeValue(element, name as CFString, &value)
    guard result == .success else { return nil }
    return value
}

func stringValue(_ any: AnyObject?) -> String? {
    switch any {
    case let str as String:
        return str
    case let num as NSNumber:
        return num.stringValue
    default:
        return nil
    }
}

func dumpElement(_ element: AXUIElement, depth: Int, maxDepth: Int) {
    let indent = String(repeating: "  ", count: depth)
    let role = stringValue(copyAttribute(element, kAXRoleAttribute)) ?? "?"
    let subrole = stringValue(copyAttribute(element, kAXSubroleAttribute)) ?? ""
    let title = stringValue(copyAttribute(element, kAXTitleAttribute)) ?? ""
    let value = stringValue(copyAttribute(element, kAXValueAttribute)) ?? ""
    let desc = stringValue(copyAttribute(element, kAXDescriptionAttribute)) ?? ""

    let pieces = [role, subrole, title, value, desc].filter { !$0.isEmpty }
    print(indent + pieces.joined(separator: " | "))

    guard depth < maxDepth,
          let children = copyAttribute(element, kAXChildrenAttribute) as? [AXUIElement]
    else { return }

    for child in children {
        dumpElement(child, depth: depth + 1, maxDepth: maxDepth)
    }
}

let appName = CommandLine.arguments.dropFirst().first ?? "rednote"
let maxDepth = Int(CommandLine.arguments.dropFirst(2).first ?? "6") ?? 6

let runningApps = NSRunningApplication.runningApplications(withBundleIdentifier: "com.xingin.discover")
guard let app = runningApps.first else {
    fputs("rednote is not running\n", stderr)
    exit(1)
}

let appElement = AXUIElementCreateApplication(app.processIdentifier)
guard let windows = copyAttribute(appElement, kAXWindowsAttribute) as? [AXUIElement],
      let window = windows.first else {
    fputs("no windows found\n", stderr)
    exit(1)
}

print("APP \(appName) PID \(app.processIdentifier)")
dumpElement(window, depth: 0, maxDepth: maxDepth)
