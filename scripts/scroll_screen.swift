import Cocoa
import ApplicationServices
import Foundation

guard CommandLine.arguments.count >= 4,
      let x = Double(CommandLine.arguments[1]),
      let y = Double(CommandLine.arguments[2]),
      let delta = Int32(CommandLine.arguments[3]) else {
    fputs("usage: scroll_screen.swift <x> <y> <delta>\n", stderr)
    exit(1)
}

let move = CGEvent(mouseEventSource: nil, mouseType: .mouseMoved, mouseCursorPosition: CGPoint(x: x, y: y), mouseButton: .left)
move?.post(tap: .cghidEventTap)
usleep(30_000)
let event = CGEvent(scrollWheelEvent2Source: nil, units: .pixel, wheelCount: 1, wheel1: delta, wheel2: 0, wheel3: 0)
event?.post(tap: .cghidEventTap)
