// NOTE (28 Nov 2026): the shipped app icon is mark E2, copied from docs/brand/icon-e2-1024.png; this script still draws the earlier D1 mark.
// Renders the Pyxis app icon (1024 x 1024 PNG) from docs/brand/icon-d.svg: the copper-light ingot with
// β, α, γ Pyxidis cut out as three four-point stars, on ink.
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

// Ink background, full bleed (iOS applies its own mask).
ctx.setFillColor(rgb(0x0B2A30))
ctx.fill(CGRect(x: 0, y: 0, width: size, height: size))

// SVG space is 64 x 64 with y down; the mark sits at translate(10 10) scale(0.6875) as in icon-d.svg.
let unit = CGFloat(size) / 64
ctx.translateBy(x: 0, y: CGFloat(size))
ctx.scaleBy(x: unit, y: -unit)
ctx.translateBy(x: 10, y: 10)
ctx.scaleBy(x: 0.6875, y: 0.6875)

// M7 14 Q32 23 57 14 Q50 32 57 50 Q32 41 7 50 Q14 32 7 14Z
let p = CGMutablePath()
p.move(to: CGPoint(x: 7, y: 14))
p.addQuadCurve(to: CGPoint(x: 57, y: 14), control: CGPoint(x: 32, y: 23))
p.addQuadCurve(to: CGPoint(x: 57, y: 50), control: CGPoint(x: 50, y: 32))
p.addQuadCurve(to: CGPoint(x: 7, y: 50), control: CGPoint(x: 32, y: 41))
p.addQuadCurve(to: CGPoint(x: 7, y: 14), control: CGPoint(x: 14, y: 32))
p.closeSubpath()

let copper = rgb(0xE39B67)
ctx.addPath(p)
ctx.setFillColor(copper)
ctx.fillPath()
ctx.addPath(p)
ctx.setStrokeColor(copper)
ctx.setLineWidth(5)
ctx.setLineJoin(.round)
ctx.strokePath()

// The star cut-outs (the SVG's mask): on a solid ink background, painting them ink is the same.
let stars: [[(CGFloat, CGFloat)]] = [
    [(19.50, 33.30), (20.82, 37.18), (24.70, 38.50), (20.82, 39.82), (19.50, 43.70), (18.18, 39.82), (14.30, 38.50), (18.18, 37.18)],
    [(32.00, 23.60), (33.88, 29.12), (39.40, 31.00), (33.88, 32.88), (32.00, 38.40), (30.12, 32.88), (24.60, 31.00), (30.12, 29.12)],
    [(44.50, 18.50), (45.77, 22.23), (49.50, 23.50), (45.77, 24.77), (44.50, 28.50), (43.23, 24.77), (39.50, 23.50), (43.23, 22.23)],
]
let cut = CGMutablePath()
for star in stars {
    cut.move(to: CGPoint(x: star[0].0, y: star[0].1))
    for pt in star.dropFirst() { cut.addLine(to: CGPoint(x: pt.0, y: pt.1)) }
    cut.closeSubpath()
}
ctx.addPath(cut)
ctx.setFillColor(rgb(0x0B2A30))
ctx.fillPath()

let image = ctx.makeImage()!
let rep = NSBitmapImageRep(cgImage: image)
let data = rep.representation(using: .png, properties: [:])!
try! data.write(to: URL(fileURLWithPath: out))
print("wrote \(out)")
