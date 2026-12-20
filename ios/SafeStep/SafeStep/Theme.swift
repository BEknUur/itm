import SwiftUI

enum AppTheme: String {
    case dark, light

    var next: AppTheme { self == .dark ? .light : .dark }
    var toggleLabel: String { self == .dark ? "Светлая" : "Тёмная" }
}

struct Palette {
    let background: Color
    let surface: Color
    let surface2: Color
    let text: Color
    let secondary: Color
    let muted: Color
    let border: Color
    let brand: Color
    let brandInk: Color
    let danger: Color
    let warn: Color
    let ok: Color
    let cyan: Color

    static let dark = Palette(
        background: Color(red: 0.031, green: 0.047, blue: 0.063),
        surface: Color(red: 0.063, green: 0.082, blue: 0.118),
        surface2: Color(red: 0.086, green: 0.118, blue: 0.169),
        text: Color(red: 0.941, green: 0.957, blue: 0.973),
        secondary: Color(red: 0.580, green: 0.639, blue: 0.722),
        muted: Color(red: 0.392, green: 0.455, blue: 0.545),
        border: Color.white.opacity(0.08),
        brand: Color(red: 0.000, green: 0.824, blue: 0.522),
        brandInk: Color(red: 0.016, green: 0.102, blue: 0.075),
        danger: Color(red: 1.000, green: 0.302, blue: 0.302),
        warn: Color(red: 0.961, green: 0.620, blue: 0.043),
        ok: Color(red: 0.063, green: 0.725, blue: 0.506),
        cyan: Color(red: 0.000, green: 0.824, blue: 1.000)
    )

    static let light = Palette(
        background: Color(red: 0.961, green: 0.973, blue: 0.980),
        surface: Color.white,
        surface2: Color(red: 0.929, green: 0.953, blue: 0.941),
        text: Color(red: 0.059, green: 0.090, blue: 0.165),
        secondary: Color(red: 0.200, green: 0.255, blue: 0.333),
        muted: Color(red: 0.392, green: 0.455, blue: 0.545),
        border: Color.black.opacity(0.08),
        brand: Color(red: 0.000, green: 0.529, blue: 0.353),
        brandInk: Color.white,
        danger: Color(red: 0.863, green: 0.149, blue: 0.149),
        warn: Color(red: 0.851, green: 0.467, blue: 0.024),
        ok: Color(red: 0.020, green: 0.588, blue: 0.412),
        cyan: Color(red: 0.008, green: 0.518, blue: 0.780)
    )

    static func of(_ theme: AppTheme) -> Palette {
        theme == .dark ? .dark : .light
    }
}

private struct PaletteKey: EnvironmentKey {
    static let defaultValue = Palette.dark
}

extension EnvironmentValues {
    var palette: Palette {
        get { self[PaletteKey.self] }
        set { self[PaletteKey.self] = newValue }
    }
}

struct BrandButton: ButtonStyle {
    @Environment(\.palette) private var palette
    var destructive = false

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.headline)
            .frame(maxWidth: .infinity)
            .padding(.vertical, 14)
            .foregroundStyle(destructive ? Color.white : palette.brandInk)
            .background(destructive ? palette.danger : palette.brand)
            .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
            .opacity(configuration.isPressed ? 0.82 : 1)
    }
}

struct Card<Content: View>: View {
    @Environment(\.palette) private var palette
    @ViewBuilder var content: Content

    var body: some View {
        content
            .padding(16)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(palette.surface)
            .overlay(
                RoundedRectangle(cornerRadius: 20, style: .continuous)
                    .stroke(palette.border, lineWidth: 1)
            )
            .clipShape(RoundedRectangle(cornerRadius: 20, style: .continuous))
    }
}

struct FieldBackground: ViewModifier {
    @Environment(\.palette) private var palette

    func body(content: Content) -> some View {
        content
            .padding(12)
            .background(palette.surface2)
            .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
            .foregroundStyle(palette.text)
    }
}
