import QtQuick

QtObject {
    id: theme

    // Core surfaces
    readonly property color bgPrimary: "#F8F8FC"
    readonly property color bgSecondary: "#F3F3FA"
    readonly property color bgSurface: "#FFFFFF"
    readonly property color bgSurfaceMuted: "#F8F8FC"
    readonly property color bgHover: "#F2F0FF"

    // Violet primary accent
    readonly property color accent: "#6254E8"
    readonly property color accentHover: "#5143D6"
    readonly property color accentSoft: "#EFEDFF"
    readonly property color accentText: "#FFFFFF"

    // Typography
    readonly property color textPrimary: "#17172B"
    readonly property color textSecondary: "#77778F"
    readonly property color textMuted: "#9595AC"

    // Borders
    readonly property color borderSubtle: "#E8E7F1"
    readonly property color borderStrong: "#D6D4E5"

    // Semantic status
    readonly property color success: "#16A36A"
    readonly property color successSoft: "#E8F8F0"
    readonly property color warning: "#D97706"
    readonly property color warningSoft: "#FEF3C7"
    readonly property color danger: "#E11D48"
    readonly property color dangerSoft: "#FFE4E6"
}
