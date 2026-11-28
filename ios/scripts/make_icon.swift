// Renders the Pyxis app icon (1024 x 1024 PNG, RGB, no alpha): logo F1 · Copper compass, the copper-bright coin
// with a white-over-ink needle on bearing 016.5° (β→γ Pyxidis), full-bleed on sea-ink (iOS applies its own mask).
// Same drawing as docs/brand/logo-v3/f1-icon.svg / f1-icon-1024.png (geometry: docs/brand/logo-v3/brief.md §4, §7).
// The shipped icon is a copy of f1-icon-1024.png; this script reproduces it without the SVG toolchain.
// Usage: swift ios/scripts/make_icon.swift ios/Pyxis/Resources/Assets.xcassets/AppIcon.appiconset/AppIcon-1024.png
// Licence: CC BY-SA 4.0.
import AppKit
import CoreGraphics

let out = CommandLine.arguments.dropFirst().first ?? "AppIcon-1024.png"
let size = 1024
let space = CGColorSpace(name: CGColorSpace.sRGB)!
let ctx = CGContext(data: nil, width: size, height: size, bitsPerComponent: 8, bytesPerRow: 0,
                    space: space, bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!

func rgb(_ hex: Int) -> CGColor {
    CGColor(srgbRed: CGFloat((hex >> 16) & 0xFF) / 255, green: CGFloat((hex >> 8) & 0xFF) / 255,
            blue: CGFloat(hex & 0xFF) / 255, alpha: 1)
}

// Sea-ink background, full bleed.
ctx.setFillColor(rgb(0x0B2A30))
ctx.fill(CGRect(x: 0, y: 0, width: size, height: size))

// SVG space (64-unit box, y down), as in f1-icon.svg: translate(512 512) scale(10.6) translate(-32 -32).
ctx.translateBy(x: 0, y: CGFloat(size))
ctx.scaleBy(x: 1, y: -1)
ctx.translateBy(x: 512, y: 512)
ctx.scaleBy(x: 10.6, y: 10.6)
ctx.translateBy(x: -32, y: -32)

func disc(_ r: CGFloat) -> CGRect { CGRect(x: 32 - r, y: 32 - r, width: 2 * r, height: 2 * r) }
func triangle(_ pts: [(CGFloat, CGFloat)], _ color: CGColor) {
    ctx.move(to: CGPoint(x: pts[0].0, y: pts[0].1))
    for p in pts.dropFirst() { ctx.addLine(to: CGPoint(x: p.0, y: p.1)) }
    ctx.closePath()
    ctx.setFillColor(color)
    ctx.fillPath()
}

let coin = rgb(0xC0692D)  // copper-bright: the coin on sea-ink
ctx.setFillColor(coin)
ctx.fillEllipse(in: disc(29))
// Rim: the annulus r 26.1 to 27 in copper-deep (the dark-surface rim colour).
ctx.addEllipse(in: disc(27))
ctx.addEllipse(in: disc(26.1))
ctx.setFillColor(rgb(0x8C4A1E))
ctx.fillPath(using: .evenOdd)
triangle([(38.82, 8.99), (40.63, 34.56), (23.37, 29.44)], rgb(0xFFFFFF))  // north
triangle([(25.18, 55.01), (23.37, 29.44), (40.63, 34.56)], rgb(0x0B2A30))  // south
ctx.setFillColor(coin)
ctx.fillEllipse(in: disc(2))  // pivot

let image = ctx.makeImage()!
let rep = NSBitmapImageRep(cgImage: image)
let data = rep.representation(using: .png, properties: [:])!
try! data.write(to: URL(fileURLWithPath: out))
print("wrote \(out)")
