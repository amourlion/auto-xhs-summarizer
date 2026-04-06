import Cocoa
import ApplicationServices
import Foundation

let args = CommandLine.arguments.dropFirst()
guard args.count >= 2,
      let x = Double(args[args.startIndex]),
      let rawY = Double(args[args.index(args.startIndex, offsetBy: 1)]) else {
    fputs("usage: click_screen.swift <x> <y> [--flip-y]\n", stderr)
    exit(1)
}

let flipY = args.contains("--flip-y")
let screenHeight = NSScreen.main?.frame.height ?? 0
let y = flipY ? (screenHeight - rawY) : rawY
let point = CGPoint(x: x, y: y)

func emit(_ type: CGEventType) {
    let event = CGEvent(mouseEventSource: nil, mouseType: type, mouseCursorPosition: point, mouseButton: .left)
    event?.post(tap: .cghidEventTap)
}

emit(.leftMouseDown)
usleep(20_000)
emit(.leftMouseUp)
