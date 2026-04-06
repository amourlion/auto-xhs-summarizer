import AppKit
import ApplicationServices
import Foundation

struct AXNode {
    let role: String
    let title: String
    let value: String
    let desc: String
    let children: [AXNode]
}

struct Card: Codable {
    let text: String
    let author: String?
    let date: String?
    let likes: String?
    let isAd: Bool
}

struct Output: Codable {
    let keyword: String
    let tabs: [String]
    let filters: [String]
    let cards: [Card]
}

func attr(_ element: AXUIElement, _ name: String) -> AnyObject? {
    var value: CFTypeRef?
    let result = AXUIElementCopyAttributeValue(element, name as CFString, &value)
    return result == .success ? value : nil
}

func asString(_ any: AnyObject?) -> String {
    switch any {
    case let s as String:
        return s
    case let n as NSNumber:
        return n.stringValue
    default:
        return ""
    }
}

func buildNode(_ element: AXUIElement, depth: Int, maxDepth: Int) -> AXNode {
    let role = asString(attr(element, kAXRoleAttribute))
    let title = asString(attr(element, kAXTitleAttribute))
    let value = asString(attr(element, kAXValueAttribute))
    let desc = asString(attr(element, kAXDescriptionAttribute))
    let children: [AXNode]
    if depth < maxDepth, let rawChildren = attr(element, kAXChildrenAttribute) as? [AXUIElement] {
        children = rawChildren.map { buildNode($0, depth: depth + 1, maxDepth: maxDepth) }
    } else {
        children = []
    }
    return AXNode(role: role, title: title, value: value, desc: desc, children: children)
}

func flatten(_ node: AXNode) -> [AXNode] {
    [node] + node.children.flatMap(flatten)
}

func nodeText(_ node: AXNode) -> String {
    [node.title, node.value, node.desc]
        .map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }
        .filter { !$0.isEmpty }
        .joined(separator: " ")
}

func groupTexts(_ node: AXNode) -> [String] {
    flatten(node)
        .map(nodeText)
        .filter { !$0.isEmpty }
}

func isLikelyCard(_ node: AXNode) -> Bool {
    guard node.role == "AXGroup" else { return false }
    let texts = groupTexts(node)
    return texts.contains(where: { $0.count > 20 }) &&
           texts.contains(where: { $0.range(of: #"^\d+$|^\d{2}-\d{2}$|^\d{4}-\d{2}-\d{2}$"#, options: .regularExpression) != nil })
}

func extractCards(_ node: AXNode) -> [Card] {
    var results: [Card] = []
    if isLikelyCard(node) {
        let texts = groupTexts(node)
        let longTexts = texts.filter { $0.count > 20 && $0 != "广告" }
        let shortTexts = texts.filter { $0.count > 0 && $0.count <= 20 }
        let author = shortTexts.first(where: { !$0.contains("广告") && !$0.allSatisfy(\.isNumber) && !$0.contains("-") })
        let date = shortTexts.first(where: { $0.range(of: #"^\d{2}-\d{2}$|^\d{4}-\d{2}-\d{2}$"#, options: .regularExpression) != nil })
        let likes = shortTexts.first(where: { $0.allSatisfy(\.isNumber) })
        results.append(
            Card(
                text: longTexts.first ?? texts.first ?? "",
                author: author,
                date: date,
                likes: likes,
                isAd: texts.contains("广告")
            )
        )
    }
    for child in node.children {
        results.append(contentsOf: extractCards(child))
    }
    return results
}

func dedupeCards(_ cards: [Card]) -> [Card] {
    var seen = Set<String>()
    var output: [Card] = []
    for card in cards {
        let key = "\(card.author ?? "")|\(card.date ?? "")|\(card.text)"
        guard !seen.contains(key) else { continue }
        seen.insert(key)
        output.append(card)
    }
    return output
}

let keyword = CommandLine.arguments.dropFirst().first ?? "宠物烘焙"
let encoded = keyword.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed) ?? keyword
let urlString = "xhsdiscover://search/result?keyword=\(encoded)"

let config = NSWorkspace.OpenConfiguration()
if let url = URL(string: urlString) {
    NSWorkspace.shared.open([url], withApplicationAt: URL(fileURLWithPath: "/Applications/rednote.app"), configuration: config)
}

sleep(3)

guard let app = NSRunningApplication.runningApplications(withBundleIdentifier: "com.xingin.discover").first else {
    fputs("rednote is not running\n", stderr)
    exit(1)
}

let appElement = AXUIElementCreateApplication(app.processIdentifier)
guard let windows = attr(appElement, kAXWindowsAttribute) as? [AXUIElement],
      let window = windows.first else {
    fputs("no windows found\n", stderr)
    exit(1)
}

let tree = buildNode(window, depth: 0, maxDepth: 8)
let allNodes = flatten(tree)

let tabs = allNodes
    .filter { $0.role == "AXGenericElement" }
    .map(nodeText)
    .filter { !$0.isEmpty }

let filters = allNodes
    .filter { $0.role == "AXStaticText" }
    .map(nodeText)
    .filter { ["综合", "最新", "行业现状", "营业执照", "教程", "日常", "前期"].contains($0) }

let cards = Array(dedupeCards(extractCards(tree)).prefix(10))

let output = Output(keyword: keyword, tabs: tabs, filters: filters, cards: cards)
let encoder = JSONEncoder()
encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
let data = try encoder.encode(output)
print(String(data: data, encoding: .utf8)!)
