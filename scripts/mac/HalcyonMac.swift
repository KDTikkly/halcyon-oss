// Halcyon helper for macOS (protocol: ../PROTOCOL.md). Stays running for one task and works on apps through Accessibility, mostly in the background.
// One JSON object per line in, one per line out. Element handles are kept, so an action needs no new read of the window.
import AppKit
import AVFoundation
import ApplicationServices
import Carbon
import ScreenCaptureKit
import Vision

typealias J = [String: Any]
struct Oops: Error { let msg: String; var via: String? = nil }
let NEVER = ["com.tencent.xinwechat", "com.tencent.weworkmac"] // automation can get these accounts banned
func pause(_ ms: Int) { usleep(UInt32(ms) * 1000) }
func spin() { RunLoop.main.run(until: Date().addingTimeInterval(0.002)) } // keeps NSWorkspace's app list fresh

// MARK: attributes
func attr(_ e: AXUIElement, _ n: String) -> CFTypeRef? { var v: CFTypeRef?; return AXUIElementCopyAttributeValue(e, n as CFString, &v) == .success ? v : nil }
func text(_ v: Any?) -> String { (v as? String) ?? (v as? NSNumber)?.stringValue ?? "" }
func elems(_ v: Any?) -> [AXUIElement] { v as? [AXUIElement] ?? [] }
func elem(_ v: CFTypeRef?) -> AXUIElement? { v.flatMap { CFGetTypeID($0) == AXUIElementGetTypeID() ? ($0 as! AXUIElement) : nil } }
let want = ["AXRole", "AXSubrole", "AXTitle", "AXDescription", "AXPlaceholderValue", "AXHelp", "AXValue", "AXEnabled", "AXChildren", "AXVisibleRows", "AXSelected"]
/// All attributes of one element in a single round trip.
func fetch(_ e: AXUIElement) -> [String: Any] {
  var out: CFArray?
  guard AXUIElementCopyMultipleAttributeValues(e, want as CFArray, AXCopyMultipleAttributeOptions(rawValue: 0), &out) == .success, let vals = out as? [AnyObject] else { return [:] }
  var d: [String: Any] = [:]
  for (k, v) in zip(want, vals) {
    if CFGetTypeID(v) == AXValueGetTypeID(), AXValueGetType(v as! AXValue) == .axError { continue }
    d[k] = v
  }
  return d
}
func clean(_ s: String, _ n: Int) -> String {
  let bad = CharacterSet(charactersIn: "\u{200e}\u{200f}\u{202a}\u{202b}\u{202c}\u{202d}\u{202e}\u{2066}\u{2067}\u{2068}\u{2069}\u{fffc}")
  return String(String.UnicodeScalarView(s.unicodeScalars.filter { !bad.contains($0) })).replacingOccurrences(of: "\n", with: " ").trimmingCharacters(in: .whitespaces).prefix(n).description
}
func labelOf(_ d: [String: Any]) -> String {
  for k in ["AXTitle", "AXDescription", "AXPlaceholderValue", "AXHelp"] { let s = clean(text(d[k]), 100); if !s.isEmpty { return s } }
  return ["AXCloseButton": "close window", "AXMinimizeButton": "minimize window", "AXZoomButton": "zoom window", "AXFullScreenButton": "full screen"][text(d["AXSubrole"])] ?? ""
}

// MARK: apps
func running() -> [NSRunningApplication] { spin(); return NSWorkspace.shared.runningApplications }
func bare(_ s: String) -> String { let l = s.trimmingCharacters(in: .whitespaces).lowercased(); return l.hasSuffix(".app") ? String(l.dropLast(4)) : l }
func names(_ a: NSRunningApplication) -> [String] { [a.localizedName, a.bundleIdentifier, a.bundleURL?.lastPathComponent].compactMap { $0.map(bare) } }
func resolve(_ q: String) throws -> J {
  let w = bare(q); var url: URL?
  let hits = running().filter { names($0).contains(w) }
  if let a = hits.first(where: { $0.activationPolicy == .regular }) ?? hits.first(where: { $0.activationPolicy == .accessory }) { url = a.bundleURL }
  if url == nil, w.contains(".") { url = NSWorkspace.shared.urlForApplication(withBundleIdentifier: q) }
  if url == nil {
    let fm = FileManager.default, home = NSHomeDirectory()
    search: for dir in ["/Applications", "/System/Applications", "/System/Applications/Utilities", "/Applications/Utilities", home + "/Applications", "/System/Library/CoreServices", "/System/Volumes/Preboot/Cryptexes/App/System/Applications"] {
      for f in (try? fm.contentsOfDirectory(atPath: dir)) ?? [] where f.hasSuffix(".app") {
        let p = dir + "/" + f, b = Bundle(path: p)
        let all = [f, fm.displayName(atPath: p), b?.localizedInfoDictionary?["CFBundleDisplayName"] as? String, b?.localizedInfoDictionary?["CFBundleName"] as? String,
          b?.infoDictionary?["CFBundleDisplayName"] as? String, b?.infoDictionary?["CFBundleName"] as? String].compactMap { $0.map(bare) }
        if all.contains(w) { url = URL(fileURLWithPath: p); break search }
      }
    }
  }
  if url == nil { // names in the user's own language are known to Spotlight only
    let safe = w.filter { !"\\\"*".contains($0) }
    if !safe.isEmpty, let m = MDQueryCreate(nil, "kMDItemContentType == 'com.apple.application-bundle' && (kMDItemDisplayName == \"\(safe)\"cd || kMDItemDisplayName == \"\(safe).app\"cd)" as CFString, nil, nil), MDQueryExecute(m, CFOptionFlags(kMDQuerySynchronous.rawValue)) {
      let found = (0..<MDQueryGetResultCount(m)).compactMap { i -> String? in MDQueryGetResultAtIndex(m, i).flatMap { MDItemCopyAttribute(Unmanaged<MDItem>.fromOpaque($0).takeUnretainedValue(), kMDItemPath) as? String } }
      if let p = found.sorted(by: { ($0.hasPrefix("/System") || $0.hasPrefix("/Applications") ? 0 : 1, $0.count) < ($1.hasPrefix("/System") || $1.hasPrefix("/Applications") ? 0 : 1, $1.count) }).first { url = URL(fileURLWithPath: p) }
    }
  }
  guard let url else { throw Oops(msg: "no app named \(q)") }
  let bid = Bundle(url: url)?.bundleIdentifier ?? ""
  if NEVER.contains(bid.lowercased()) { throw Oops(msg: "this app must never be automated") }
  return ["path": url.path, "bid": bid, "name": FileManager.default.displayName(atPath: url.path).replacingOccurrences(of: ".app", with: ""), "title": "\(q) \(FileManager.default.displayName(atPath: url.path)) \(url.lastPathComponent) \(bid)"]
}
var pid: pid_t = 0, app: NSRunningApplication?, root = AXUIElementCreateApplication(0), woken = Set<pid_t>()
func windows() -> [AXUIElement] { elems(attr(root, "AXWindows")) }
/// Start or reuse the app without taking the user's focus, and wait for a window instead of a fixed time.
func open(_ path: String, _ target: String?) throws -> J {
  if NEVER.contains((Bundle(path: path)?.bundleIdentifier ?? "").lowercased()) { throw Oops(msg: "this app must never be automated") }
  let url = URL(fileURLWithPath: path), conf = NSWorkspace.OpenConfiguration(); conf.activates = false
  func find() -> NSRunningApplication? { running().first { $0.bundleURL?.standardizedFileURL == url.standardizedFileURL && !$0.isTerminated } }
  func use(_ a: NSRunningApplication) { app = a; pid = a.processIdentifier; root = AXUIElementCreateApplication(pid); AXUIElementSetMessagingTimeout(root, 3) }
  let old = find(); if let old { use(old) }
  if target != nil || old == nil || (windows().isEmpty && old?.activationPolicy == .regular) {
    let s = DispatchSemaphore(value: 0); var err: Error?
    if let t = target.flatMap(URL.init(string:)) { NSWorkspace.shared.open([t], withApplicationAt: url, configuration: conf) { _, e in err = e; s.signal() } }
    else { NSWorkspace.shared.openApplication(at: url, configuration: conf) { _, e in err = e; s.signal() } }
    _ = s.wait(timeout: .now() + 15); if let err { throw Oops(msg: "cannot open: \(err.localizedDescription)") }
    let end = Date().addingTimeInterval(8)
    while Date() < end { if let a = find() { if pid != a.processIdentifier { use(a) }; if !windows().isEmpty || a.activationPolicy == .accessory { break } }; pause(60) }
  }
  guard let a = app, !a.isTerminated else { throw Oops(msg: "the app did not start") }
  return ["name": a.localizedName ?? "", "pid": Int(a.processIdentifier), "windows": windows().count]
}
func defaultBrowser() -> String? { NSWorkspace.shared.urlForApplication(toOpen: URL(string: "https://example.com")!)?.path }

// MARK: reading
struct Node { let e: AXUIElement; let role, label, value: String }
var nodes: [Node] = [], lines: [String] = []
let QUIET: Set<String> = ["AXGroup", "AXUnknown", "AXSplitGroup", "AXScrollArea", "AXLayoutArea", "AXLayoutItem", "AXImage", "AXCell", "AXRow", "AXColumn", "AXSplitter", "AXList", "AXToolbar", "AXWebArea", "AXTable", "AXOutline", "AXGrowArea", "AXGenericElement"]
let TREEISH: Set<String> = ["AXTable", "AXOutline", "AXList", "AXBrowser"]
let PLAINCELL: Set<String> = ["AXCell", "AXStaticText", "AXTextField", "AXImage", "AXGroup", "AXUnknown", "AXDisclosureTriangle"]
/// The texts of a table or list row that holds nothing to operate, or nil when it does.
func rowText(_ e: AXUIElement) -> [String]? {
  var out: [String] = [], n = 0
  func go(_ e: AXUIElement) -> Bool {
    for k in elems(attr(e, "AXChildren")) {
      n += 1; if n > 40 { return false }
      let d = fetch(k), role = text(d["AXRole"]); if !PLAINCELL.contains(role) { return false }
      if role == "AXStaticText" || role == "AXTextField" { let v = clean(text(d["AXValue"]), 120), t = v.isEmpty ? labelOf(d) : v; if !t.isEmpty && !out.contains(t) { out.append(t) } }
      if !go(k) { return false }
    }
    return true
  }
  return go(e) && !out.isEmpty ? out : nil
}
func build(_ find: String?, _ limit: Int) -> Bool {
  nodes = []; lines = []; var seen = 0, more = false; let end = Date().addingTimeInterval(8)
  let front = elem(attr(root, "AXFocusedWindow")) ?? elem(attr(root, "AXMainWindow"))
  func walk(_ e: AXUIElement, _ depth: Int, _ up: String, _ top: Bool = false) {
    if !top, let front, CFEqual(e, front) { return } // a dialog is also a child of its window
    if nodes.count >= limit || seen > 12000 || depth > 80 || Date() > end { more = true; return }
    seen += 1
    let d = fetch(e), role = text(d["AXRole"]); if role.isEmpty || role == "AXMenuBar" || role == "AXScrollBar" { return }
    if role == "AXRow", let t = rowText(e) {
      if find == nil || t.contains(where: { $0.lowercased().contains(find!) }) {
        nodes.append(Node(e: e, role: role, label: t[0], value: ""))
        lines.append("Row \"\(t[0])\"" + (t.count > 1 ? " = \"\(t.dropFirst().joined(separator: " | "))\"" : "") + ((d["AXSelected"] as? Bool) == true ? " (selected)" : ""))
      }
      return
    }
    let l = labelOf(d), secret = text(d["AXSubrole"]) == "AXSecureTextField", v = secret ? "(hidden)" : clean(text(d["AXValue"]), 300)
    // Text that only repeats its button or row costs tokens and makes labels ambiguous.
    let echo = role == "AXStaticText" && !up.isEmpty && up.contains(v.isEmpty ? l : v)
    let empty = l.isEmpty && v.isEmpty
    if !(empty && (QUIET.contains(role) || role == "AXStaticText")) && !echo,
      find == nil || l.lowercased().contains(find!) || v.lowercased().contains(find!) {
      var s = role.replacingOccurrences(of: "AX", with: "")
      if role == "AXStaticText" { s = "Text \"\(v.isEmpty ? l : v)\"" }
      else { if !l.isEmpty { s += " \"\(l)\"" }; if !v.isEmpty && v != l { s += " = \"\(v)\"" } }
      if (d["AXEnabled"] as? Bool) == false { s += " (disabled)" }
      if (d["AXSelected"] as? Bool) == true { s += " (selected)" }
      nodes.append(Node(e: e, role: role, label: role == "AXStaticText" && !v.isEmpty ? v : l, value: v)); lines.append(s)
    }
    var kids = elems(d["AXChildren"])
    if TREEISH.contains(role) { let rows = elems(d["AXVisibleRows"]); if !rows.isEmpty && find == nil { if rows.count < elems(attr(e, "AXRows")).count { more = true }; kids = rows } } // find also searches rows out of view
    let ctx = ["AXButton", "AXLink", "AXMenuItem", "AXCheckBox", "AXRadioButton", "AXPopUpButton", "AXMenuButton", "AXHeading"].contains(role) ? l : (["AXGroup", "AXUnknown"].contains(role) ? up : "")
    for k in kids { walk(k, depth + 1, ctx) }
  }
  // What is in front comes first, so a long list never pushes out a dialog, an open menu or the active window.
  let ws = windows()
  let others = elems(attr(root, "AXChildren")).filter { c in !ws.contains { CFEqual($0, c) } }
  for c in others { walk(c, 0, "") }
  if let front { walk(front, 0, "", true) }
  for w in ws where front == nil || !CFEqual(w, front!) { walk(w, 0, "") }
  if let x = elem(attr(root, "AXExtrasMenuBar")) { for k in elems(attr(x, "AXChildren")) { walk(k, 0, "") } } // icons on the right of the menu bar
  return more
}
func menuBar() -> [AXUIElement] { elem(attr(root, "AXMenuBar")).map { elems(attr($0, "AXChildren")) } ?? [] }
func look(_ find: String?, _ limit: Int, _ settle: Int) throws -> J {
  guard let a = app, !a.isTerminated else { throw Oops(msg: "the app is not running") }
  if !woken.contains(pid) { // Electron and Chromium build their tree only when asked, and take a moment.
    woken.insert(pid)
    if AXUIElementSetAttributeValue(root, "AXManualAccessibility" as CFString, kCFBooleanTrue) == .success {
      var last = -1; let end = Date().addingTimeInterval(2.5)
      while Date() < end { _ = build(nil, 400); if nodes.count > 25 && nodes.count == last { break }; last = nodes.count; pause(120) }
    }
  }
  var more = build(find, limit), before = lines
  let end = Date().addingTimeInterval(Double(settle) / 1000)
  while Date() < end { pause(45); more = build(find, limit); if lines == before { break }; before = lines }
  let titles = menuBar().dropFirst().map { clean(text(attr($0, "AXTitle")), 40) }.filter { !$0.isEmpty }
  return ["elems": lines, "labels": nodes.map(\.label), "cut": more, "menus": Array(titles), "windows": windows().count, "front": a.isActive]
}

// MARK: acting
func node(_ i: Any?) throws -> Node {
  guard let i = i as? Int, nodes.indices.contains(i) else { throw Oops(msg: "no such element") }
  let n = nodes[i], d = fetch(n.e), v = clean(text(d["AXValue"]), 300), l = labelOf(d)
  guard text(d["AXRole"]) == n.role, n.role == "AXRow" ? (rowText(n.e)?.first ?? n.label) == n.label : (n.role == "AXStaticText" && !v.isEmpty ? v : l) == n.label else { throw Oops(msg: "stale") }
  if (d["AXEnabled"] as? Bool) == false { throw Oops(msg: "it is disabled") }
  return n
}
func actions(_ e: AXUIElement) -> [String] { var a: CFArray?; return AXUIElementCopyActionNames(e, &a) == .success ? a as? [String] ?? [] : [] }
func act(_ e: AXUIElement, _ name: String) -> Bool { // cannotComplete: sent, but the app was busy, for example with opening a dialog
  let r = AXUIElementPerformAction(e, name as CFString); return r == .success || r == .cannotComplete
}
func settable(_ e: AXUIElement, _ n: String) -> Bool { var b = DarwinBoolean(false); return AXUIElementIsAttributeSettable(e, n as CFString, &b) == .success && b.boolValue }
func rect(_ e: AXUIElement) -> CGRect? {
  guard let p = attr(e, "AXPosition"), let s = attr(e, "AXSize"), CFGetTypeID(p) == AXValueGetTypeID(), CFGetTypeID(s) == AXValueGetTypeID() else { return nil }
  var o = CGPoint.zero, z = CGSize.zero; AXValueGetValue(p as! AXValue, .cgPoint, &o); AXValueGetValue(s as! AXValue, .cgSize, &z)
  return z.width > 1 && z.height > 1 ? CGRect(origin: o, size: z) : nil
}
/// Taking focus while the user types sends their keys to the wrong app, so wait for a pause.
func toFront() throws {
  guard let a = app else { throw Oops(msg: "open an app first") }
  if a.isActive { return }
  let end = Date().addingTimeInterval(10)
  while CGEventSource.secondsSinceLastEventType(.hidSystemState, eventType: CGEventType(rawValue: ~0)!) < 1 { if Date() > end { throw Oops(msg: "the user is busy at the computer; this step needs the focus and was not done") }; pause(150) }
  a.activate(options: []); AXUIElementSetAttributeValue(root, "AXFrontmost" as CFString, kCFBooleanTrue)
  for _ in 0..<40 { pause(40); spin(); if NSWorkspace.shared.frontmostApplication?.processIdentifier == pid { pause(120); return } }
  throw Oops(msg: "could not bring the app to the front")
}
func click(_ e: AXUIElement, _ count: Int) throws {
  try toFront()
  guard let r = rect(e) else { throw Oops(msg: "it has no place on screen") }
  let p = CGPoint(x: r.midX, y: r.midY); var hit: AXUIElement?, owner: pid_t = 0
  guard AXUIElementCopyElementAtPosition(AXUIElementCreateSystemWide(), Float(p.x), Float(p.y), &hit) == .success, let hit, AXUIElementGetPid(hit, &owner) == .success, owner == pid else { throw Oops(msg: "something else covers it") }
  let was = CGEvent(source: nil)?.location, src = CGEventSource(stateID: .hidSystemState)
  for n in 1...count { for t in [CGEventType.leftMouseDown, .leftMouseUp] {
    let ev = CGEvent(mouseEventSource: src, mouseType: t, mouseCursorPosition: p, mouseButton: .left); ev?.setIntegerValueField(.mouseEventClickState, value: Int64(n)); ev?.post(tap: .cghidEventTap); pause(30) } }
  if let was { CGWarpMouseCursorPosition(was) }
}
func describe(_ e: AXUIElement) -> String { let d = fetch(e); return "\(text(d["AXRole"]).replacingOccurrences(of: "AX", with: "")) \"\(labelOf(d))\"" }
func press(_ n: Node, _ climb: Bool) throws -> String {
  if n.role == "AXWindow" { return act(n.e, "AXRaise") ? "raised" : "" }
  let a = actions(n.e)
  for x in ["AXPress", "AXPick", "AXConfirm", "AXOpen"] where a.contains(x) { if act(n.e, x) { return "pressed" } }
  if ["AXTextField", "AXTextArea", "AXComboBox"].contains(n.role), AXUIElementSetAttributeValue(n.e, "AXFocused" as CFString, kCFBooleanTrue) == .success { return "focused" }
  // Text and pictures are often inside the thing that can be pressed. The caller must approve that thing by its own name.
  var up = elem(attr(n.e, "AXParent"))
  for _ in 0..<5 {
    guard let e = up else { break }
    let r = text(attr(e, "AXRole")); if ["AXWindow", "AXWebArea", "AXScrollArea", "AXApplication"].contains(r) { break }
    if actions(e).contains("AXPress") { if !climb { throw Oops(msg: "inside", via: describe(e)) }; if act(e, "AXPress") { return "pressed" } }
    if ["AXRow", "AXCell"].contains(r), settable(e, "AXSelected") { if AXUIElementSetAttributeValue(e, "AXSelected" as CFString, kCFBooleanTrue) == .success { return "selected" } }
    up = elem(attr(e, "AXParent"))
  }
  if settable(n.e, "AXSelected"), AXUIElementSetAttributeValue(n.e, "AXSelected" as CFString, kCFBooleanTrue) == .success { return "selected" }
  try click(n.e, 1); return "clicked"
}
func set(_ n: Node, _ v: String) throws {
  if text(attr(n.e, "AXSubrole")) == "AXSecureTextField" { throw Oops(msg: "password field; the user must fill it") }
  AXUIElementSetAttributeValue(n.e, "AXFocused" as CFString, kCFBooleanTrue)
  let num = attr(n.e, "AXValue") is NSNumber
  let r = AXUIElementSetAttributeValue(n.e, "AXValue" as CFString, num ? (Double(v) ?? 0) as CFNumber : v as CFString)
  if r != .success { throw Oops(msg: "its value cannot be set; press it, then use type") }
  if !num { pause(30); if text(attr(n.e, "AXValue")) != v { throw Oops(msg: "the value did not change; press it, then use type") } }
}
/// Type at the cursor without taking the user's focus. False when the field does not take it.
func insert(_ n: Node, _ t: String) throws -> Bool {
  if text(attr(n.e, "AXSubrole")) == "AXSecureTextField" { throw Oops(msg: "password field; the user must fill it") }
  guard ["AXTextField", "AXTextArea", "AXComboBox"].contains(n.role), settable(n.e, "AXSelectedText") else { return false }
  AXUIElementSetAttributeValue(n.e, "AXFocused" as CFString, kCFBooleanTrue)
  let old = text(attr(n.e, "AXValue"))
  guard AXUIElementSetAttributeValue(n.e, "AXSelectedText" as CFString, t as CFString) == .success else { return false }
  for _ in 0..<5 { pause(30); let v = text(attr(n.e, "AXValue")); if v != old && v.contains(t) { return true } }
  if text(attr(n.e, "AXValue")) != old { throw Oops(msg: "only part of the text arrived; look at the field") }
  return false
}
func plain(_ s: String) -> String { s.lowercased().replacingOccurrences(of: "...", with: "").replacingOccurrences(of: "…", with: "").trimmingCharacters(in: .whitespaces) }
func menu(_ path: [String]) throws -> String {
  var level = menuBar(), e: AXUIElement?
  for (i, p) in path.enumerated() {
    guard let m = level.first(where: { plain(text(attr($0, "AXTitle"))) == plain(p) }) else { throw Oops(msg: "no \"\(p)\"; there is: " + level.map { clean(text(attr($0, "AXTitle")), 40) }.filter { !$0.isEmpty }.joined(separator: ", ")) }
    e = m; let sub = elems(attr(m, "AXChildren")).first.map { elems(attr($0, "AXChildren")) } ?? []
    if i == path.count - 1, !sub.isEmpty {
      return "it contains: " + sub.compactMap { k in let t = clean(text(attr(k, "AXTitle")), 50); return t.isEmpty ? nil : t + ((attr(k, "AXEnabled") as? Bool) == false ? " (disabled)" : "") }.joined(separator: ", ")
    }
    level = sub
  }
  guard let e else { throw Oops(msg: "no menu path") }
  if (attr(e, "AXEnabled") as? Bool) == false { throw Oops(msg: "that menu item is disabled") }
  guard act(e, "AXPress") else { throw Oops(msg: "the menu item did not respond") }
  return "chosen"
}
func scroll(_ dir: String, _ at: Node?) throws -> String {
  var areas: [(AXUIElement, CGFloat)] = []
  func hunt(_ e: AXUIElement, _ d: Int) { if d > 40 || areas.count > 30 { return }
    if text(attr(e, "AXRole")) == "AXScrollArea", let r = rect(e) { areas.append((e, r.width * r.height)) }
    for k in elems(attr(e, "AXChildren")).prefix(80) { hunt(k, d + 1) } }
  if let at { var e: AXUIElement? = at.e; while let x = e { if text(attr(x, "AXRole")) == "AXScrollArea" { areas = [(x, 1)]; break }; e = elem(attr(x, "AXParent")) } }
  else if let w = elem(attr(root, "AXFocusedWindow")) ?? windows().first { hunt(w, 0) }
  let old = lines
  for (e, _) in areas.sorted(by: { $0.1 > $1.1 }).prefix(4) {
    let name = "AXScroll\(dir.capitalized)ByPage"
    if actions(e).contains(name), act(e, name) { pause(80); _ = build(nil, 260); if lines != old { return "scrolled" } }
    if let bar = elem(attr(e, dir == "up" || dir == "down" ? "AXVerticalScrollBar" : "AXHorizontalScrollBar")), let v = attr(bar, "AXValue") as? Double, settable(bar, "AXValue") {
      let step = 0.2, to = max(0, min(1, v + (dir == "down" || dir == "right" ? step : -step)))
      if to == v { continue }
      AXUIElementSetAttributeValue(bar, "AXValue" as CFString, to as CFNumber); pause(80); return "scrolled"
    }
  }
  throw Oops(msg: "nothing scrolls that way; try key \(dir == "up" ? "pageup" : "pagedown")")
}

// MARK: seeing. For windows that list too few elements. The picture stays in memory; only `picture` gives it out.
struct Spot { let kind, text: String; let r: CGRect; let conf: Double } // r in points from the window's top left corner
var shot: CGImage?, spots: [Spot] = [], shotFrame = CGRect.zero, shotWindow: CGWindowID = 0
/// The app's front normal window, as the window server knows it.
func frontWindow() -> (CGWindowID, CGRect, String)? {
  let l = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []
  for w in l where (w[kCGWindowOwnerPID as String] as? pid_t) == pid && (w[kCGWindowAlpha as String] as? Double ?? 1) > 0 {
    guard let b = w[kCGWindowBounds as String] as? NSDictionary, let r = CGRect(dictionaryRepresentation: b), r.width > 60, r.height > 40, let id = w[kCGWindowNumber as String] as? CGWindowID, (w[kCGWindowLayer as String] as? Int ?? 0) < 25 else { continue }
    return (id, r, w[kCGWindowName as String] as? String ?? "")
  }
  return nil
}
func capture(_ id: CGWindowID, _ size: CGSize) throws -> CGImage {
  guard CGPreflightScreenCaptureAccess() else { throw Oops(msg: "no screen recording permission") }
  guard #available(macOS 14.0, *) else { throw Oops(msg: "the window cannot be captured") }
  let s = DispatchSemaphore(value: 0); var out: CGImage?
  SCShareableContent.getExcludingDesktopWindows(true, onScreenWindowsOnly: true) { c, _ in
    guard let w = c?.windows.first(where: { $0.windowID == id }) else { s.signal(); return }
    let f = SCContentFilter(desktopIndependentWindow: w), k = SCStreamConfiguration()
    k.width = Int(size.width * 2); k.height = Int(size.height * 2); k.showsCursor = false; k.ignoreShadowsSingleWindow = true
    SCScreenshotManager.captureImage(contentFilter: f, configuration: k) { i, _ in out = i; s.signal() }
  }
  guard s.wait(timeout: .now() + 6) == .success, let out else { throw Oops(msg: "the window cannot be captured") }
  return out
}
/// A grey copy with one byte per pixel.
func grey(_ i: CGImage, _ w: Int, _ h: Int) -> [UInt8] {
  var b = [UInt8](repeating: 255, count: w * h)
  b.withUnsafeMutableBytes { p in
    guard let c = CGContext(data: p.baseAddress, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: 0) else { return }
    c.interpolationQuality = .medium; c.draw(i, in: CGRect(x: 0, y: 0, width: w, height: h))
  }
  return b
}
func recognize(_ i: CGImage, _ size: CGSize) throws -> [Spot] {
  let q = VNRecognizeTextRequest(); q.recognitionLevel = .accurate; q.usesLanguageCorrection = false; q.minimumTextHeight = 0
  let have = (try? q.supportedRecognitionLanguages()) ?? []; q.recognitionLanguages = ["zh-Hans", "zh-Hant", "en-US", "ja-JP", "ko-KR"].filter(have.contains)
  do { try VNImageRequestHandler(cgImage: i).perform([q]) } catch { throw Oops(msg: "no text recognition on this computer") }
  func box(_ b: CGRect) -> CGRect { CGRect(x: b.minX * size.width, y: (1 - b.maxY) * size.height, width: b.width * size.width, height: b.height * size.height) }
  return (q.results ?? []).flatMap { o -> [Spot] in
    guard let t = o.topCandidates(1).first else { return [] }
    let s = t.string, whole = box(o.boundingBox); var parts: [(String, CGRect)] = []
    for w in s.split(separator: " ") { // split where the gap is wider than two line heights
      let r = (try? t.boundingBox(for: w.startIndex..<w.endIndex)).flatMap { $0 }.map { box($0.boundingBox) } ?? whole
      if let l = parts.last, r.minX - l.1.maxX <= 2 * whole.height { parts[parts.count - 1] = (l.0 + " " + w, l.1.union(r)) } else { parts.append((String(w), r)) }
    }
    return parts.filter { !$0.0.isEmpty }.map { Spot(kind: "text", text: clean($0.0, 300), r: $0.1, conf: Double(t.confidence)) }
  }
}
/// Picture-like spots without text: edges, closed by a few points, then connected parts.
func icons(_ i: CGImage, _ size: CGSize, _ texts: [Spot]) -> [Spot] {
  let w = Int(size.width), h = Int(size.height), g = grey(i, w, h); if w < 20 || h < 20 { return [] }
  var on = [Bool](repeating: false, count: w * h)
  for y in 1..<(h - 1) { for x in 1..<(w - 1) { let p = y * w + x; if abs(Int(g[p + 1]) - Int(g[p - 1])) + abs(Int(g[p + w]) - Int(g[p - w])) > 40 { on[p] = true } } }
  for t in texts { // text is known already
    let r = t.r.insetBy(dx: -1, dy: -1).intersection(CGRect(x: 0, y: 0, width: w, height: h)); if r.isNull { continue }
    for y in Int(r.minY)..<Int(r.maxY) { for x in Int(r.minX)..<Int(r.maxX) { on[y * w + x] = false } }
  }
  var seen = [Bool](repeating: false, count: w * h), out: [(CGRect, Double)] = [], stack: [Int] = []
  for start in 0..<(w * h) where on[start] && !seen[start] {
    var x0 = w, x1 = 0, y0 = h, y1 = 0, n = 0; seen[start] = true; stack = [start]
    while let p = stack.popLast() {
      let x = p % w, y = p / w; n += 1; x0 = min(x0, x); x1 = max(x1, x); y0 = min(y0, y); y1 = max(y1, y)
      for yy in max(0, y - 3)...min(h - 1, y + 3) { for xx in max(0, x - 3)...min(w - 1, x + 3) { let k = yy * w + xx; if on[k] && !seen[k] { seen[k] = true; stack.append(k) } } }
    }
    let r = CGRect(x: x0, y: y0, width: x1 - x0 + 1, height: y1 - y0 + 1), a = max(r.width / r.height, r.height / r.width)
    if min(r.width, r.height) < 12 || max(r.width, r.height) > 72 || a > 2.5 { continue }
    if texts.contains(where: { let c = $0.r.intersection(r); return !c.isNull && c.width * c.height > 0.2 * min(r.width * r.height, $0.r.width * $0.r.height) }) { continue }
    out.append((r, Double(n) / Double(r.width * r.height)))
  }
  let inner = out.filter { o in out.filter { $0.0 != o.0 && o.0.contains($0.0) }.count < 3 && !out.contains { $0.0 != o.0 && $0.0.contains(o.0) } }
  return inner.sorted { $0.1 > $1.1 }.prefix(60).map { Spot(kind: "icon", text: "", r: $0.0, conf: -1) }
}
/// Single characters, such as calculator keys, are missed in the whole picture. Look at each small spot alone, enlarged, on an even background.
func closer(_ i: CGImage, _ size: CGSize, _ s: Spot) -> Spot {
  let kx = CGFloat(i.width) / size.width, ky = CGFloat(i.height) / size.height, r = s.r.insetBy(dx: s.r.width * 0.17, dy: s.r.height * 0.17)
  guard s.r.width >= 20, s.r.height >= 20, let cut = i.cropping(to: CGRect(x: r.minX * kx, y: r.minY * ky, width: r.width * kx, height: r.height * ky)),
    let c = CGContext(data: nil, width: 480, height: 160, bitsPerComponent: 8, bytesPerRow: 480, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: 0) else { return s }
  let edge = grey(cut, 24, 24)[0]; c.setFillColor(gray: CGFloat(edge) / 255, alpha: 1); c.fill(CGRect(x: 0, y: 0, width: 480, height: 160)); c.interpolationQuality = .high
  let h = 100.0, w = h * r.width / r.height; for k in 0..<3 { c.draw(cut, in: CGRect(x: 160 + 72 * Double(k) - w / 2, y: 30, width: w, height: h)) } // three times: a row is read better than one character
  guard let m = c.makeImage(), let t = try? recognize(m, CGSize(width: 480, height: 160)) else { return s }
  let all = Array(t.map(\.text).joined().filter { !$0.isWhitespace }), n = all.count / 3
  guard n > 0, n <= 2, all.count == 3 * n, all[0..<n] == all[n..<2 * n], all[0..<n] == all[2 * n..<3 * n], all[0..<n].allSatisfy({ $0.isASCII }) else { return s } // all three must agree; symbols are often taken for some rare character
  return Spot(kind: "text", text: String(all[0..<n]), r: s.r, conf: 0.6)
}
/// A small grey copy, to tell whether a picture changed. 0 to 255 from the last one that was kept.
var lastThumb: [UInt8]?
func change(_ i: CGImage) -> (Double, [UInt8]) {
  let t = grey(i, 48, 27); guard let l = lastThumb else { return (255, t) }
  return (Double(zip(l, t).reduce(0) { $0 + abs(Int($1.0) - Int($1.1)) }) / Double(t.count), t)
}
var films: [String: (AVAssetImageGenerator, Double)] = [:]
func film(_ path: String) throws -> (AVAssetImageGenerator, Double) {
  if let f = films[path] { return f }
  guard FileManager.default.fileExists(atPath: path) else { throw Oops(msg: "no such file") }
  let a = AVURLAsset(url: URL(fileURLWithPath: path)), d = CMTimeGetSeconds(a.duration)
  guard !a.tracks(withMediaType: .video).isEmpty, d.isFinite, d > 0 else { throw Oops(msg: "this computer cannot open this video") }
  let g = AVAssetImageGenerator(asset: a); g.appliesPreferredTrackTransform = true; g.maximumSize = CGSize(width: 1920, height: 1920)
  g.requestedTimeToleranceBefore = CMTime(seconds: 0.3, preferredTimescale: 600); g.requestedTimeToleranceAfter = CMTime(seconds: 0.3, preferredTimescale: 600)
  films[path] = (g, d); return (g, d)
}
/// How much the picture differs at each of these seconds from the one before. Small pictures only, so it is quick.
var lastSmall: [UInt8]?
func scan(_ path: String, _ at: [Double]) throws -> [Double] {
  let d = try film(path).1, g = AVAssetImageGenerator(asset: try film(path).0.asset); g.appliesPreferredTrackTransform = true; g.maximumSize = CGSize(width: 192, height: 192)
  g.requestedTimeToleranceBefore = CMTime(seconds: 0.5, preferredTimescale: 600); g.requestedTimeToleranceAfter = CMTime(seconds: 0.5, preferredTimescale: 600)
  return at.map { t in
    guard let i = try? g.copyCGImage(at: CMTime(seconds: max(0, min(t, d - 0.05)), preferredTimescale: 600), actualTime: nil) else { return 0 }
    let n = grey(i, 48, 27); defer { lastSmall = n }; guard let l = lastSmall else { return 0 }
    return Double(zip(l, n).reduce(0) { $0 + abs(Int($1.0) - Int($1.1)) }) / Double(n.count)
  }
}
/// One picture of a video. When it looks like the last kept one, only that is said.
func still(_ path: String, _ at: Double, _ keep: Double) throws -> J {
  let (g, d) = try film(path)
  guard let i = try? g.copyCGImage(at: CMTime(seconds: max(0, min(at, d - 0.05)), preferredTimescale: 600), actualTime: nil) else { throw Oops(msg: "no picture at this time") }
  let (c, t) = change(i); if c < keep { return ["same": true, "change": c] }
  lastThumb = t; let size = CGSize(width: i.width, height: i.height)
  shot = i; shotFrame = CGRect(origin: .zero, size: size); shotWindow = 0; spots = Array(try recognize(i, size).prefix(300))
  return ["same": false, "change": c, "w": i.width, "h": i.height, "items": spots.map { ["kind": "text", "text": $0.text, "x": Int($0.r.minX), "y": Int($0.r.minY), "w": Int($0.r.width), "h": Int($0.r.height), "conf": $0.conf] as J }]
}
func see(_ file: String?) throws -> J {
  if let file { // a picture instead of a window, for tests; tap refuses it because no window matches
    guard let d = NSImage(contentsOfFile: file), let i = d.cgImage(forProposedRect: nil, context: nil, hints: nil) else { throw Oops(msg: "no such picture") }
    return try study(i, CGRect(x: 0, y: 0, width: i.width / 2, height: i.height / 2), 0, "")
  }
  guard let a = app, !a.isTerminated else { throw Oops(msg: "the app is not running") }
  if NEVER.contains((a.bundleIdentifier ?? "").lowercased()) { throw Oops(msg: "this app must never be automated") }
  spots = []; shot = nil
  guard CGPreflightScreenCaptureAccess() else { throw Oops(msg: "no screen recording permission") }
  // Stage Manager keeps other windows as thumbnails, and a hidden one is not on screen at all: neither can be read.
  let real = (elem(attr(root, "AXFocusedWindow")) ?? windows().first).flatMap(rect)
  func whole() -> Bool { guard let (_, r, _) = frontWindow() else { return false }; return real == nil || r.width > real!.width * 0.8 }
  if !whole() { try toFront(); for _ in 0..<20 where !whole() { pause(60) }; pause(250) } // the window grows with an animation
  guard let (id, r, title) = frontWindow() else { throw Oops(msg: "the window cannot be captured") }
  return try study(try capture(id, r.size), r, id, title)
}
func study(_ i: CGImage, _ r: CGRect, _ id: CGWindowID, _ title: String) throws -> J {
  var t = try recognize(i, r.size)
  let odd = t.filter { $0.text.count <= 2 && $0.conf < 0.5 }; t.removeAll { x in odd.contains { $0.r == x.r } } // often a picture taken for a character
  let small = icons(i, r.size, t).map { closer(i, r.size, $0) }
  shot = i; shotFrame = r; shotWindow = id
  spots = Array((Array(t.prefix(240)) + small).sorted { abs($0.r.midY - $1.r.midY) > 8 ? $0.r.midY < $1.r.midY : $0.r.minX < $1.r.minX })
  let (c, thumb) = change(i); lastThumb = thumb
  return ["change": c, "w": Int(r.width), "h": Int(r.height), "title": title, "items": spots.map { ["kind": $0.kind, "text": $0.text, "x": Int($0.r.minX), "y": Int($0.r.minY), "w": Int($0.r.width), "h": Int($0.r.height), "conf": ($0.conf * 100).rounded() / 100] as J }]
}
func picture(_ hide: [Int], _ tags: [String: Int], _ jpeg: Bool, _ most: Int) throws -> String {
  guard let i = shot else { throw Oops(msg: "use see first") }
  let k = min(1, CGFloat(max(200, most)) / max(shotFrame.width, shotFrame.height)) , w = Int(shotFrame.width * k), h = Int(shotFrame.height * k)
  guard let c = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { throw Oops(msg: "the window cannot be captured") }
  c.interpolationQuality = .high; c.draw(i, in: CGRect(x: 0, y: 0, width: w, height: h))
  func flip(_ r: CGRect) -> CGRect { CGRect(x: r.minX * k, y: CGFloat(h) - r.maxY * k, width: r.width * k, height: r.height * k) }
  c.setFillColor(CGColor(red: 0, green: 0, blue: 0, alpha: 1)); for n in hide { guard spots.indices.contains(n) else { throw Oops(msg: "no such element") }; c.fill(flip(spots[n].r.insetBy(dx: -3, dy: -3))) }
  let red = CGColor(red: 0.85, green: 0, blue: 0.1, alpha: 1), font = CTFontCreateWithName("Helvetica-Bold" as CFString, 10, nil)
  for (n, s) in spots.enumerated() { guard let number = tags["\(n)"] else { continue }
    let r = flip(s.r.insetBy(dx: -2, dy: -2)); c.setStrokeColor(red); c.setLineWidth(1); c.stroke(r)
    let l = CTLineCreateWithAttributedString(NSAttributedString(string: "\(number)", attributes: [.font: font, .foregroundColor: NSColor.white])), tw = CTLineGetTypographicBounds(l, nil, nil, nil)
    let tag = CGRect(x: min(max(0, r.minX - 4), CGFloat(w) - CGFloat(tw) - 4), y: min(r.maxY - 4, CGFloat(h) - 12), width: CGFloat(tw) + 4, height: 12)
    c.setFillColor(red); c.fill(tag); c.textPosition = CGPoint(x: tag.minX + 2, y: tag.minY + 2.5); CTLineDraw(l, c)
  }
  guard let out = c.makeImage(), let d = NSBitmapImageRep(cgImage: out).representation(using: jpeg ? .jpeg : .png, properties: jpeg ? [.compressionFactor: 0.75] : [:]) else { throw Oops(msg: "the window cannot be captured") }
  return d.base64EncodedString()
}
func tap(_ i: Any?, _ count: Int, _ right: Bool, _ climb: Bool) throws -> String {
  guard let i = i as? Int, spots.indices.contains(i), let old = shot else { throw Oops(msg: "no such element") }
  let s = spots[i]; try toFront()
  guard let (id, r, _) = frontWindow(), id == shotWindow, r == shotFrame else { throw Oops(msg: "stale") }
  let new = try capture(id, r.size), w = Int(r.width), h = Int(r.height), a = grey(old, w, h), b = grey(new, w, h)
  let q = s.r.intersection(CGRect(x: 0, y: 0, width: w, height: h)); var sum = 0, n = 0
  if !q.isNull { for y in Int(q.minY)..<Int(q.maxY) { for x in Int(q.minX)..<Int(q.maxX) { sum += abs(Int(a[y * w + x]) - Int(b[y * w + x])); n += 1 } } }
  if n == 0 || sum / n > 12 { throw Oops(msg: "stale") }
  let p = CGPoint(x: r.minX + s.r.midX, y: r.minY + s.r.midY); var hit: AXUIElement?, owner: pid_t = 0
  let top = (CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []).first { w in
    (w[kCGWindowAlpha as String] as? Double ?? 1) > 0 && (w[kCGWindowBounds as String] as? NSDictionary).flatMap { CGRect(dictionaryRepresentation: $0) }?.contains(p) == true && (w[kCGWindowOwnerName as String] as? String) != "Window Server" }
  guard (top?[kCGWindowNumber as String] as? CGWindowID) == id else { throw Oops(msg: "something else covers it") }
  if AXUIElementCopyElementAtPosition(AXUIElementCreateSystemWide(), Float(p.x), Float(p.y), &hit) == .success, let hit, AXUIElementGetPid(hit, &owner) == .success {
    if owner != pid { throw Oops(msg: "something else covers it") }
    if text(attr(hit, "AXSubrole")) == "AXSecureTextField" { throw Oops(msg: "password field; the user must fill it") }
    if !climb { var e: AXUIElement? = hit // the name the system knows counts as well as the one that was read
      for _ in 0..<4 { guard let x = e else { break }
        if ["AXWindow", "AXWebArea", "AXApplication"].contains(text(attr(x, "AXRole"))) { break }
        if actions(x).contains("AXPress"), !labelOf(fetch(x)).isEmpty { throw Oops(msg: "inside", via: describe(x)) }
        e = elem(attr(x, "AXParent")) } }
  }
  let was = CGEvent(source: nil)?.location, src = CGEventSource(stateID: .hidSystemState)
  for n in 1...max(1, min(2, count)) { for t in right ? [CGEventType.rightMouseDown, .rightMouseUp] : [.leftMouseDown, .leftMouseUp] {
    let ev = CGEvent(mouseEventSource: src, mouseType: t, mouseCursorPosition: p, mouseButton: right ? .right : .left); ev?.setIntegerValueField(.mouseEventClickState, value: Int64(n)); ev?.post(tap: .cghidEventTap); pause(30) } }
  if let was { CGWarpMouseCursorPosition(was) }
  return "clicked"
}

// MARK: keyboard
let source = CGEventSource(stateID: .hidSystemState)
let keys: [String: Int] = {
  var k = ["return": kVK_Return, "enter": kVK_Return, "tab": kVK_Tab, "space": kVK_Space, "delete": kVK_Delete, "backspace": kVK_Delete, "forwarddelete": kVK_ForwardDelete,
    "escape": kVK_Escape, "esc": kVK_Escape, "left": kVK_LeftArrow, "right": kVK_RightArrow, "up": kVK_UpArrow, "down": kVK_DownArrow, "home": kVK_Home, "end": kVK_End,
    "pageup": kVK_PageUp, "pagedown": kVK_PageDown, "-": kVK_ANSI_Minus, "=": kVK_ANSI_Equal, "[": kVK_ANSI_LeftBracket, "]": kVK_ANSI_RightBracket, ",": kVK_ANSI_Comma,
    ".": kVK_ANSI_Period, "/": kVK_ANSI_Slash, ";": kVK_ANSI_Semicolon, "'": kVK_ANSI_Quote, "`": kVK_ANSI_Grave, "\\": kVK_ANSI_Backslash]
  for (c, v) in zip("abcdefghijklmnopqrstuvwxyz", [0, 11, 8, 2, 14, 3, 5, 4, 34, 38, 40, 37, 46, 45, 31, 35, 12, 15, 1, 17, 32, 9, 13, 7, 16, 6]) { k[String(c)] = v }
  for (c, v) in zip("0123456789", [29, 18, 19, 20, 21, 23, 22, 26, 28, 25]) { k[String(c)] = v }
  for (i, v) in [122, 120, 99, 118, 96, 97, 98, 100, 101, 109, 103, 111].enumerated() { k["f\(i + 1)"] = v }
  return k
}()
let shifted: [Character: Character] = Dictionary(uniqueKeysWithValues: zip("!@#$%^&*()_+{}|:\"<>?~", "1234567890-=[]\\;',./`"))
func frontPID() -> pid_t? { // window order is fresher than NSWorkspace
  let l = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []
  return l.first { ($0[kCGWindowLayer as String] as? Int) == 0 && ($0[kCGWindowOwnerName as String] as? String) != "WindowManager" && ($0[kCGWindowAlpha as String] as? Double ?? 1) > 0
    && (($0[kCGWindowBounds as String] as? [String: Double])?["Width"] ?? 0) > 40 }?[kCGWindowOwnerPID as String] as? pid_t
}
func stroke(_ code: Int, _ f: CGEventFlags = [], _ u: [UInt16]? = nil) {
  for d in [true, false] { guard let e = CGEvent(keyboardEventSource: source, virtualKey: CGKeyCode(code), keyDown: d) else { return }
    e.flags = f; if let u { e.keyboardSetUnicodeString(stringLength: u.count, unicodeString: u) }; e.post(tap: .cghidEventTap); pause(u == nil ? 12 : 5) }
}
/// Input methods such as Pinyin are switched off meanwhile.
func keyboard(_ body: () throws -> Void) throws {
  try toFront()
  if IsSecureEventInputEnabled() { throw Oops(msg: "a password field is active; the user must type it") }
  let old = TISCopyCurrentKeyboardInputSource()?.takeRetainedValue()
  if let ascii = TISCopyCurrentASCIICapableKeyboardLayoutInputSource()?.takeRetainedValue(), let old, !CFEqual(ascii, old) {
    TISSelectInputSource(ascii); pause(150); defer { pause(200); TISSelectInputSource(old) }; try body()
  } else { try body() }
}
func type(_ t: String) throws {
  let chars = Array(t.replacingOccurrences(of: "\r\n", with: "\n"))
  try keyboard { for (i, ch) in chars.enumerated() { // one event per character: some apps read only the first of an event
    if i % 8 == 0 && frontPID() != pid { throw Oops(msg: "another window came to the front; stopped after \(i) of \(chars.count) characters") }
    if ch == "\n" { stroke(kVK_Return); continue }; if ch == "\t" { stroke(kVK_Tab); continue }
    let base = shifted[ch] ?? Character(ch.lowercased().count == 1 ? ch.lowercased() : String(ch)), code = keys[String(base)]
    stroke(code ?? 0, code != nil && (shifted[ch] != nil || (ch.isASCII && ch.isUppercase)) ? .maskShift : [], Array(String(ch).utf16))
  } }
}
func key(_ s: String) throws {
  let t: [String: CGEventFlags] = ["cmd": .maskCommand, "command": .maskCommand, "shift": .maskShift, "alt": .maskAlternate, "option": .maskAlternate, "ctrl": .maskControl, "control": .maskControl]
  var parts = s.lowercased().split(separator: "+").map { $0.trimmingCharacters(in: .whitespaces) }, f: CGEventFlags = []
  guard let last = parts.popLast(), let code = keys[last] else { throw Oops(msg: "unknown key \(s)") }
  for p in parts { guard let x = t[p] else { throw Oops(msg: "unknown key \(p)") }; f.insert(x) }
  try keyboard { stroke(code, f) }; pause(50)
}

// MARK: loop
setbuf(stdout, nil)
while let l = readLine() {
  guard let q = (try? JSONSerialization.jsonObject(with: Data(l.utf8))) as? J, let op = q["op"] as? String else { continue }
  var r: J = ["ok": true]
  do {
    switch op {
    case "trusted": r["trusted"] = AXIsProcessTrusted(); r["sees"] = CGPreflightScreenCaptureAccess()
    case "resolve": r.merge(try resolve(q["name"] as? String ?? "")) { $1 }
    case "browser": r["path"] = defaultBrowser() ?? ""
    case "open": r.merge(try open(q["path"] as? String ?? "", q["url"] as? String)) { $1 }
    case "look": r.merge(try look((q["find"] as? String)?.lowercased(), q["limit"] as? Int ?? 260, q["settle"] as? Int ?? 0)) { $1 }
    case "press": r["out"] = try press(try node(q["n"]), q["climb"] as? Bool ?? false)
    case "double": try click(try node(q["n"]).e, 2); r["out"] = "double-clicked"
    case "context": let n = try node(q["n"]); if !act(n.e, "AXShowMenu") { throw Oops(msg: "it has no context menu") }; r["out"] = "menu opened"
    case "set": try set(try node(q["n"]), q["text"] as? String ?? ""); r["out"] = "set"
    case "focus": AXUIElementSetAttributeValue(try node(q["n"]).e, "AXFocused" as CFString, kCFBooleanTrue)
    case "insert": r["done"] = try insert(try node(q["n"]), q["text"] as? String ?? "")
    case "front": try toFront()
    case "type": try type(q["text"] as? String ?? ""); r["out"] = "typed"
    case "key": try key(q["text"] as? String ?? ""); r["out"] = "pressed"
    case "menu": r["out"] = try menu(q["path"] as? [String] ?? [])
    case "scroll": r["out"] = try scroll(q["dir"] as? String ?? "down", q["n"] == nil ? nil : try node(q["n"]))
    case "see": r.merge(try see(q["file"] as? String)) { $1 }
    case "picture": let jpeg = q["jpeg"] as? Bool ?? false; r[jpeg ? "jpg" : "png"] = try picture(q["hide"] as? [Int] ?? [], q["tags"] as? [String: Int] ?? [:], jpeg, q["max"] as? Int ?? 1400)
    case "video": r["duration"] = try film(q["file"] as? String ?? "").1; lastThumb = nil; lastSmall = nil
    case "scan": r["changes"] = try scan(q["file"] as? String ?? "", (q["at"] as? [NSNumber] ?? []).map(\.doubleValue))
    case "still": r.merge(try still(q["file"] as? String ?? "", (q["at"] as? NSNumber)?.doubleValue ?? 0, (q["keep"] as? NSNumber)?.doubleValue ?? 0)) { $1 }
    case "tap": r["out"] = try tap(q["i"], q["count"] as? Int ?? 1, q["right"] as? Bool ?? false, q["climb"] as? Bool ?? false)
    default: throw Oops(msg: "unknown op")
    }
  } catch let e as Oops { r = ["ok": false, "out": e.msg]; if let v = e.via { r["via"] = v } } catch { r = ["ok": false, "out": "\(error)"] }
  print(String(decoding: (try? JSONSerialization.data(withJSONObject: r)) ?? Data("{\"ok\":false}".utf8), as: UTF8.self))
}
