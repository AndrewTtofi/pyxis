// Renders the Pyxis Ingot app icon (1024 x 1024 PNG) from the same SVG path as web/app/icon.svg.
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

// SVG space is 64 x 64 with y down; the mark sits at translate(14 14) scale(0.5625) as in icon.svg.
let unit = CGFloat(size) / 64
ctx.translateBy(x: 0, y: CGFloat(size))
ctx.scaleBy(x: unit, y: -unit)
ctx.translateBy(x: 14, y: 14)
ctx.scaleBy(x: 0.5625, y: 0.5625)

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

let image = ctx.makeImage()!
let rep = NSBitmapImageRep(cgImage: image)
let data = rep.representation(using: .png, properties: [:])!
try! data.write(to: URL(fileURLWithPath: out))
print("wrote \(out)")
