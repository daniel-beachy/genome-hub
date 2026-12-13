// Genome Hub.app: a Mac window around the local dashboard, like the other hubs' apps.
//
// The bundle carries the Go launcher (`genome-dashboard`, which serves the viewer and the releases) next to this
// app's own executable. On launch the app starts it on a fixed port, waits until it answers, and shows it in a
// WKWebView (Safari's engine). Quitting the app stops it. Built by `pixi run build-dashboard`.
//
// `GenomeHub --make-icon <dir.iconset>` draws the app icon instead.

import AppKit
import WebKit

struct Config {
  let server: String
  let data: String?
  let repo: String?
  let workspace: String?
  let pixi: String?
  let port: Int
  let log: String

  static func load() -> Config {
    let info = Bundle.main.infoDictionary ?? [:]
    func value(_ key: String) -> String? {
      guard let s = info[key] as? String, !s.isEmpty else { return nil }
      return s
    }
    return Config(
      server: Bundle.main.path(forAuxiliaryExecutable: "genome-dashboard") ?? "",
      data: value("GHData"),
      repo: value("GHRepo"),
      workspace: value("GHWorkspace"),
      pixi: value("GHPixi"),
      port: Int(value("GHPort") ?? "") ?? 5220,
      log: value("GHLog") ?? NSHomeDirectory() + "/Library/Logs/genome-hub-app.log"
    )
  }
}

/// Is our server answering? Anything else on the port doesn't count.
func serverReady(_ base: URL) async -> Bool {
  var request = URLRequest(url: base.appendingPathComponent("api/ping"))
  request.timeoutInterval = 1
  request.cachePolicy = .reloadIgnoringLocalCacheData
  guard let (data, response) = try? await URLSession.shared.data(for: request),
    (response as? HTTPURLResponse)?.statusCode == 200
  else { return false }
  return String(decoding: data, as: UTF8.self).hasPrefix("genome-dashboard")
}

func isLocal(_ url: URL) -> Bool {
  ["127.0.0.1", "localhost"].contains(url.host ?? "")
}

@MainActor
final class AppDelegate: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate {
  let config = Config.load()
  var window: NSWindow!
  var webView: WKWebView!
  var server: Process?
  var popups: [NSWindow] = []
  var showingMessage = false
  lazy var home = URL(string: "http://127.0.0.1:\(config.port)/")!

  /// The address the launcher last said it serves. It moves to a free port when another copy holding different
  /// data (the public demo, say) already has ours.
  func servedURL() -> URL? {
    guard let text = try? String(contentsOfFile: config.log, encoding: .utf8),
      let line = text.split(separator: "\n").last(where: { $0.contains("serving http://127.0.0.1:") }),
      let range = line.range(of: "http://")
    else { return nil }
    return URL(string: String(line[range.lowerBound...]).trimmingCharacters(in: .whitespaces))
  }

  func applicationDidFinishLaunching(_ notification: Notification) {
    buildMenu()
    let configuration = WKWebViewConfiguration()
    configuration.websiteDataStore = .default()
    // Tell the page it is inside the app, so it can drop the page scroll bar.
    configuration.userContentController.addUserScript(
      WKUserScript(
        source: "document.documentElement.dataset.shell = 'mac';",
        injectionTime: .atDocumentStart, forMainFrameOnly: true))
    webView = WKWebView(frame: .zero, configuration: configuration)
    webView.navigationDelegate = self
    webView.uiDelegate = self
    webView.allowsBackForwardNavigationGestures = true
    webView.allowsMagnification = true

    window = NSWindow(
      contentRect: NSRect(x: 0, y: 0, width: 1280, height: 860),
      styleMask: [.titled, .closable, .miniaturizable, .resizable],
      backing: .buffered, defer: false)
    window.title = "Genome Hub"
    window.minSize = NSSize(width: 380, height: 480)
    window.tabbingMode = .disallowed
    window.backgroundColor = NSColor(srgbRed: 0x0e / 255, green: 0x10 / 255, blue: 0x13 / 255, alpha: 1)
    window.contentView = webView
    window.center()
    window.setFrameAutosaveName("GenomeHubMain")
    window.makeKeyAndOrderFront(nil)
    NSApp.activate(ignoringOtherApps: true)

    showMessage("Starting Genome Hub…", nil)
    Task { await start() }
  }

  func start() async {
    if await serverReady(home) {
      openHome()
      return
    }
    if server?.isRunning != true {
      do {
        try launchServer()
      } catch {
        showMessage("Couldn't start Genome Hub", "\(error.localizedDescription). The log is at \(config.log).")
        return
      }
    }
    for _ in 0..<120 {
      if await serverReady(home) {
        openHome()
        return
      }
      if let url = servedURL(), url != home, await serverReady(url) {
        home = url
        openHome()
        return
      }
      if let s = server, !s.isRunning { break }
      try? await Task.sleep(nanoseconds: 250_000_000)
    }
    showMessage(
      "Genome Hub didn't start",
      "The details are in \(config.log). If another program is using port \(config.port), quit it, then press ⌘R.")
  }

  func launchServer() throws {
    let fm = FileManager.default
    let logURL = URL(fileURLWithPath: config.log)
    try fm.createDirectory(at: logURL.deletingLastPathComponent(), withIntermediateDirectories: true)
    // Keep the log small: start over once it passes a megabyte.
    let size = (try? fm.attributesOfItem(atPath: config.log)[.size] as? Int) ?? 0
    if size > 1_000_000 || !fm.fileExists(atPath: config.log) {
      fm.createFile(atPath: config.log, contents: nil, attributes: [.posixPermissions: 0o600])
    }
    let log = try FileHandle(forWritingTo: logURL)
    log.seekToEndOfFile()
    log.write(Data("\n--- \(Date()) starting genome-dashboard\n".utf8))

    let process = Process()
    process.executableURL = URL(fileURLWithPath: config.server)
    process.arguments = ["-port", String(config.port), "-no-browser", "-idle", "0"]
      + (config.data.map { ["-data", $0] } ?? [])
      + (config.repo.map { ["-repo", $0] } ?? [])
      + (config.workspace.map { ["-workspace", $0] } ?? [])
      + (config.pixi.map { ["-pixi", $0] } ?? [])
    process.currentDirectoryURL = URL(fileURLWithPath: NSHomeDirectory())
    process.standardOutput = log
    process.standardError = log
    try process.run()
    server = process
  }

  func openHome() {
    showingMessage = false
    webView.load(URLRequest(url: home))
  }

  func showMessage(_ title: String, _ detail: String?) {
    showingMessage = true
    func esc(_ s: String) -> String {
      s.replacingOccurrences(of: "&", with: "&amp;").replacingOccurrences(of: "<", with: "&lt;")
    }
    let html = """
      <!doctype html><meta charset="utf-8"><style>
      body{margin:0;height:100vh;display:grid;place-items:center;background:#0e1013;color:#e9eaee;
      font:14px -apple-system,system-ui,sans-serif;-webkit-user-select:text}
      h1{font-size:17px;font-weight:600;text-align:center;margin:0 0 8px}
      p{max-width:34em;text-align:center;color:#99a0ac;line-height:1.5;margin:0 auto}
      </style><div><h1>\(esc(title))</h1>\(detail.map { "<p>\(esc($0))</p>" } ?? "")</div>
      """
    webView.loadHTMLString(html, baseURL: nil)
  }

  func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

  func applicationWillTerminate(_ notification: Notification) {
    // Stop only the server this app started; one run from a terminal stays.
    if let s = server, s.isRunning {
      s.terminate()
      s.waitUntilExit()
    }
  }

  // MARK: Navigation

  func webView(
    _ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
    decisionHandler: @escaping @MainActor (WKNavigationActionPolicy) -> Void
  ) {
    // Popups (a bank's sign-in during linking) go wherever they need to.
    guard webView === self.webView, action.targetFrame?.isMainFrame ?? true, let url = action.request.url else {
      decisionHandler(.allow)
      return
    }
    if isLocal(url) || url.scheme == "about" || url.scheme == "data" {
      decisionHandler(.allow)
      return
    }
    // Any other site opens in the default browser, never in this window.
    if ["http", "https", "mailto"].contains(url.scheme ?? "") { NSWorkspace.shared.open(url) }
    decisionHandler(.cancel)
  }

  func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
    guard webView === self.webView, !showingMessage else { return }
    if (error as NSError).code == NSURLErrorCancelled { return }
    showMessage("Genome Hub isn't answering", "Press ⌘R to try again. The log is at \(config.log).")
  }

  func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
    webView.reload()
  }

  // MARK: Windows and dialogs the page asks for

  func webView(
    _ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
    for action: WKNavigationAction, windowFeatures: WKWindowFeatures
  ) -> WKWebView? {
    popups.removeAll { !$0.isVisible }
    let popup = NSWindow(
      contentRect: NSRect(x: 0, y: 0, width: 520, height: 720),
      styleMask: [.titled, .closable, .resizable, .miniaturizable],
      backing: .buffered, defer: false)
    popup.isReleasedWhenClosed = false
    popup.title = "Genome Hub"
    let child = WKWebView(frame: .zero, configuration: configuration)
    child.uiDelegate = self
    popup.contentView = child
    popup.center()
    popup.makeKeyAndOrderFront(nil)
    popups.append(popup)
    return child
  }

  func webViewDidClose(_ webView: WKWebView) {
    guard let w = webView.window, w !== window else { return }
    w.close()
    popups.removeAll { $0 === w }
  }

  func webView(
    _ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String,
    initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping @MainActor () -> Void
  ) {
    let alert = NSAlert()
    alert.messageText = message
    alert.addButton(withTitle: "OK")
    alert.beginSheetModal(for: webView.window ?? window) { _ in completionHandler() }
  }

  func webView(
    _ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String,
    initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping @MainActor (Bool) -> Void
  ) {
    let alert = NSAlert()
    alert.messageText = message
    alert.addButton(withTitle: "OK")
    alert.addButton(withTitle: "Cancel")
    alert.beginSheetModal(for: webView.window ?? window) { completionHandler($0 == .alertFirstButtonReturn) }
  }

  func webView(
    _ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters,
    initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping @MainActor ([URL]?) -> Void
  ) {
    let panel = NSOpenPanel()
    panel.allowsMultipleSelection = parameters.allowsMultipleSelection
    panel.canChooseDirectories = false
    panel.beginSheetModal(for: webView.window ?? window) { completionHandler($0 == .OK ? panel.urls : nil) }
  }

  // MARK: Menu

  @objc func reloadPage(_ sender: Any?) {
    if showingMessage {
      showMessage("Starting Genome Hub…", nil)
      Task { await start() }
    } else {
      webView.reload()
    }
  }

  @objc func goBack(_ sender: Any?) { webView.goBack() }
  @objc func goForward(_ sender: Any?) { webView.goForward() }
  @objc func actualSize(_ sender: Any?) { webView.pageZoom = 1 }
  @objc func zoomIn(_ sender: Any?) { webView.pageZoom = min(webView.pageZoom + 0.1, 3) }
  @objc func zoomOut(_ sender: Any?) { webView.pageZoom = max(webView.pageZoom - 0.1, 0.5) }

  @objc func openInBrowser(_ sender: Any?) {
    let url = webView.url.flatMap { isLocal($0) ? $0 : nil } ?? home
    NSWorkspace.shared.open(url)
  }

  func buildMenu() {
    let bar = NSMenu()
    func menu(_ title: String, _ items: [NSMenuItem]) -> NSMenu {
      let m = NSMenu(title: title)
      for i in items { m.addItem(i) }
      let top = NSMenuItem()
      top.submenu = m
      bar.addItem(top)
      return m
    }
    func item(_ title: String, _ action: Selector?, _ key: String = "", _ mods: NSEvent.ModifierFlags = .command)
      -> NSMenuItem
    {
      let i = NSMenuItem(title: title, action: action, keyEquivalent: key)
      i.keyEquivalentModifierMask = mods
      return i
    }
    _ = menu("Genome Hub", [
      item("About Genome Hub", #selector(NSApplication.orderFrontStandardAboutPanel(_:))),
      .separator(),
      item("Hide Genome Hub", #selector(NSApplication.hide(_:)), "h"),
      item("Hide Others", #selector(NSApplication.hideOtherApplications(_:)), "h", [.command, .option]),
      item("Show All", #selector(NSApplication.unhideAllApplications(_:))),
      .separator(),
      item("Quit Genome Hub", #selector(NSApplication.terminate(_:)), "q"),
    ])
    _ = menu("Edit", [
      item("Undo", Selector(("undo:")), "z"),
      item("Redo", Selector(("redo:")), "z", [.command, .shift]),
      .separator(),
      item("Cut", #selector(NSText.cut(_:)), "x"),
      item("Copy", #selector(NSText.copy(_:)), "c"),
      item("Paste", #selector(NSText.paste(_:)), "v"),
      item("Select All", #selector(NSText.selectAll(_:)), "a"),
    ])
    _ = menu("View", [
      item("Reload", #selector(reloadPage(_:)), "r"),
      item("Back", #selector(goBack(_:)), "["),
      item("Forward", #selector(goForward(_:)), "]"),
      .separator(),
      item("Actual Size", #selector(actualSize(_:)), "0"),
      item("Zoom In", #selector(zoomIn(_:)), "="),
      item("Zoom Out", #selector(zoomOut(_:)), "-"),
      .separator(),
      item("Open in Browser", #selector(openInBrowser(_:)), "o", [.command, .option]),
    ])
    let windowMenu = menu("Window", [
      item("Minimize", #selector(NSWindow.performMiniaturize(_:)), "m"),
      item("Zoom", #selector(NSWindow.performZoom(_:))),
      item("Close", #selector(NSWindow.performClose(_:)), "w"),
    ])
    NSApp.mainMenu = bar
    NSApp.windowsMenu = windowMenu
  }
}

// MARK: Icon

func drawIcon(_ size: CGFloat) {
  // The macOS icon grid: an 824-point body centered on a 1024 canvas.
  let inset = size * 100 / 1024
  let body = NSRect(x: inset, y: inset, width: size - 2 * inset, height: size - 2 * inset)
  let radius = body.width * 0.225
  let shape = NSBezierPath(roundedRect: body, xRadius: radius, yRadius: radius)
  NSGraphicsContext.saveGraphicsState()
  let shadow = NSShadow()
  shadow.shadowColor = NSColor.black.withAlphaComponent(0.3)
  shadow.shadowBlurRadius = size * 0.02
  shadow.shadowOffset = NSSize(width: 0, height: -size * 0.008)
  shadow.set()
  NSColor(srgbRed: 0x0e / 255, green: 0x10 / 255, blue: 0x13 / 255, alpha: 1).setFill()
  shape.fill()
  NSGraphicsContext.restoreGraphicsState()
  NSGradient(
    starting: NSColor(srgbRed: 0x0e / 255, green: 0x10 / 255, blue: 0x13 / 255, alpha: 1),
    ending: NSColor(srgbRed: 0x1c / 255, green: 0x20 / 255, blue: 0x27 / 255, alpha: 1))!
    .draw(in: shape, angle: 90)

  // A minimal double helix (Dan's pick, option A9 of 2026-12-12): one turn, open ends, tilted -30°, a bright and a
  // dim strand in the hub accent, each passing over the other in turn with a small gap where they cross.
  let pink = NSColor(srgbRed: 0xf4 / 255, green: 0x72 / 255, blue: 0xb6 / 255, alpha: 1)
  let dimPink = NSColor(srgbRed: 0x7a / 255, green: 0x3d / 255, blue: 0x61 / 255, alpha: 1)
  let gap = NSColor(srgbRed: 0x16 / 255, green: 0x19 / 255, blue: 0x1e / 255, alpha: 1)  // the background's middle
  let w = body.width
  // Drawn on a 100-unit grid with y down, centered on the body.
  func p(_ x: CGFloat, _ y: CGFloat) -> NSPoint {
    NSPoint(x: body.minX + x * w / 100, y: body.maxY - y * w / 100)
  }
  let top: CGFloat = 22, bottom: CGFloat = 78, amp: CGFloat = 15, turns: CGFloat = 1, width: CGFloat = 7.5
  func angle(_ y: CGFloat) -> CGFloat { (y - top) / (bottom - top) * turns * 2 * .pi + .pi / 2 }
  func strand(_ phase: CGFloat, _ y0: CGFloat, _ y1: CGFloat) -> NSBezierPath {
    let path = NSBezierPath()
    var y = y0
    path.move(to: p(50 + amp * sin(angle(y) + phase), y))
    while y < y1 {
      y = min(y + 0.25, y1)
      path.line(to: p(50 + amp * sin(angle(y) + phase), y))
    }
    path.lineJoinStyle = .round
    return path
  }
  NSGraphicsContext.saveGraphicsState()
  let tilt = NSAffineTransform()
  tilt.translateX(by: body.midX, yBy: body.midY)
  tilt.rotate(byDegrees: -30)
  tilt.translateX(by: -body.midX, yBy: -body.midY)
  tilt.concat()
  let colors = [pink, dimPink]
  for (i, phase) in [CGFloat(0), .pi].enumerated() {
    let path = strand(phase, top, bottom)
    path.lineWidth = width * w / 100
    path.lineCapStyle = .round
    colors[i].setStroke()
    path.stroke()
  }
  // The strands cross where sin(angle) = 0; the strand on top alternates from one crossing to the next.
  let span = (bottom - top) / (turns * 2) * 0.32
  var k = 1
  while true {
    let y = top + (CGFloat(k) * .pi - .pi / 2) / (turns * 2 * .pi) * (bottom - top)
    if y > bottom { break }
    let over = k % 2, phase: CGFloat = over == 0 ? 0 : .pi
    let piece = strand(phase, max(top, y - span), min(bottom, y + span))
    piece.lineWidth = (width + 4.5) * w / 100
    piece.lineCapStyle = .butt
    gap.setStroke()
    piece.stroke()
    piece.lineWidth = width * w / 100
    piece.lineCapStyle = .round
    colors[over].setStroke()
    piece.stroke()
    k += 1
  }
  NSGraphicsContext.restoreGraphicsState()
}

func makeIcon(_ dir: String) -> Int32 {
  let sizes: [(String, Int)] = [
    ("16x16", 16), ("16x16@2x", 32), ("32x32", 32), ("32x32@2x", 64), ("128x128", 128),
    ("128x128@2x", 256), ("256x256", 256), ("256x256@2x", 512), ("512x512", 512), ("512x512@2x", 1024),
  ]
  do {
    try FileManager.default.createDirectory(atPath: dir, withIntermediateDirectories: true)
    for (name, px) in sizes {
      guard
        let rep = NSBitmapImageRep(
          bitmapDataPlanes: nil, pixelsWide: px, pixelsHigh: px, bitsPerSample: 8, samplesPerPixel: 4,
          hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)
      else { return 1 }
      NSGraphicsContext.saveGraphicsState()
      NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
      drawIcon(CGFloat(px))
      NSGraphicsContext.restoreGraphicsState()
      guard let png = rep.representation(using: .png, properties: [:]) else { return 1 }
      try png.write(to: URL(fileURLWithPath: "\(dir)/icon_\(name).png"))
    }
    return 0
  } catch {
    FileHandle.standardError.write(Data("\(error)\n".utf8))
    return 1
  }
}

// MARK: Main

let args = CommandLine.arguments
if args.count >= 3 && args[1] == "--make-icon" {
  exit(makeIcon(args[2]))
}

let app = NSApplication.shared
let delegate = MainActor.assumeIsolated { AppDelegate() }
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
