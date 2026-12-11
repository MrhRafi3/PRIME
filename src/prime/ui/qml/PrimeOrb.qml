import QtQuick
import QtQuick.Layouts

/// PrimeOrb — Holographic orb signature for PRIME AI.
///
/// A living, state-reactive holographic energy sphere built with native Qt Quick
/// items and GPU-friendly animations. No static PNG; all visuals are procedural.
///
/// Properties:
///   stateName        — AssistantState string (standby, listening, transcribing,
///                      thinking, speaking, error, idle)
///   micLevel         — 0.0–1.0 microphone RMS during listening
///   isSpeaking       — true when TTS is active
///   brightness       — 0.0–1.0 overall brightness (user setting)
///   animationIntensity — 0.0–1.0 animation strength (user setting)
///   particleVisibility — show/hide floating particles (user setting)
///   animationSpeed   — 0.5–2.0 animation speed multiplier (user setting)
///   glowIntensity    — 0.0–1.0 glow strength (user setting)
Item {
    id: orbRoot

    // ------------------------------------------------------------------
    // Public properties
    // ------------------------------------------------------------------
    property string stateName: "idle"
    property real micLevel: 0.0
    property bool isSpeaking: false
    property real brightness: 1.0
    property real animationIntensity: 1.0
    property bool particleVisibility: true
    property real animationSpeed: 1.0
    property real glowIntensity: 1.0

    // ------------------------------------------------------------------
    // Derived geometry
    // ------------------------------------------------------------------
    property real orbSize: Math.min(width, height) * 0.5
    property real cx: width / 2
    property real cy: height / 2

    // Internal QML state mapped from AssistantState
    property string orbState: "standby"

    onStateNameChanged: updateOrbState()
    Component.onCompleted: updateOrbState()

    function updateOrbState() {
        var s = stateName.toLowerCase()
        if (s === "standby" || s === "idle" || s === "") orbState = "standby"
        else if (s === "listening") orbState = "listening"
        else if (s === "transcribing") orbState = "transcribing"
        else if (s === "thinking") orbState = "thinking"
        else if (s === "speaking") orbState = "speaking"
        else if (s === "error" || s === "permission_denied" || s === "microphone_unavailable") orbState = "error"
        else if (s === "suspended" || s === "cancelled") orbState = "standby"
        else orbState = "standby"
    }

    // ------------------------------------------------------------------
    // Palette (light holographic theme)
    // ------------------------------------------------------------------
    readonly property color cCore: "#FFFFFF"
    readonly property color cMain: "#22D3EE"
    readonly property color cMint: "#6EE7B7"
    readonly property color cLavender: "#A78BFA"
    readonly property color cParticle: "#7DD3FC"
    readonly property color cBg: "#F0FDFF"

    // ------------------------------------------------------------------
    // Outer ambient glow (largest, softest)
    // ------------------------------------------------------------------
    Item {
        id: outerGlowLayer
        x: cx - orbSize * 0.95
        y: cy - orbSize * 0.95
        width: orbSize * 1.9
        height: orbSize * 1.9

        Rectangle {
            anchors.fill: parent
            radius: width / 2
            color: cMain
            opacity: 0.10 * glowIntensity * brightness

            Behavior on opacity { NumberAnimation { duration: 1800 } }
        }
    }

    // ------------------------------------------------------------------
    // Mid glow layer — pulses with state
    // ------------------------------------------------------------------
    Item {
        id: midGlowLayer
        x: cx - orbSize * 0.65
        y: cy - orbSize * 0.65
        width: orbSize * 1.3
        height: orbSize * 1.3

        Rectangle {
            anchors.fill: parent
            radius: width / 2
            color: cMain
            opacity: 0.25 * glowIntensity * brightness

            Behavior on opacity { NumberAnimation { duration: 1200 } }
        }
    }

    // ------------------------------------------------------------------
    // Inner glow — reactive ring
    // ------------------------------------------------------------------
    Item {
        id: innerGlowLayer
        x: cx - orbSize * 0.42
        y: cy - orbSize * 0.42
        width: orbSize * 0.84
        height: orbSize * 0.84

        Rectangle {
            anchors.fill: parent
            radius: width / 2
            color: cMint
            opacity: 0.35 * glowIntensity * brightness

            Behavior on opacity { NumberAnimation { duration: 900 } }
        }
    }

    // ------------------------------------------------------------------
    // Core group — bright white center with breathing/pulse
    // ------------------------------------------------------------------
    Item {
        id: coreGroup
        x: cx - orbSize * 0.22
        y: cy - orbSize * 0.22
        width: orbSize * 0.44
        height: orbSize * 0.44
        transformOrigin: Item.Center

        Rectangle {
            id: coreCircle
            anchors.fill: parent
            radius: width / 2
            color: cCore
            opacity: 0.9 * brightness

            Behavior on opacity { NumberAnimation { duration: 600 } }
            Behavior on scale { NumberAnimation { duration: 500; easing.type: Easing.InOutQuad } }
        }

        // Subtle inner highlight ring
        Rectangle {
            id: coreHighlight
            x: parent.width * 0.25
            y: parent.height * 0.25
            width: parent.width * 0.5
            height: parent.height * 0.5
            radius: width / 2
            color: "#FFFFFF"
            opacity: 0.5 * brightness
            Behavior on opacity { NumberAnimation { duration: 700 } }
        }
    }

    // ------------------------------------------------------------------
    // Floating particles (orbital, organic)
    // ------------------------------------------------------------------
    Item {
        id: particleLayer
        anchors.fill: parent
        visible: particleVisibility

        Repeater {
            model: 12
            Rectangle {
                id: particle
                width: 4 * brightness
                height: 4 * brightness
                radius: 2 * brightness
                color: cParticle
                opacity: 0.0

                // Randomized orbital position per particle
                property real orbitX: (Math.random() - 0.5) * orbSize * 0.8
                property real orbitY: (Math.random() - 0.5) * orbSize * 0.8
                property real orbitSpeed: 0.5 + Math.random() * 1.0
                property real orbitRadius: 1.0 + Math.random() * 1.5

                x: cx + orbitX - width / 2
                y: cy + orbitY - height / 2

                // Floating animation (up/down + side-to-side)
                NumberAnimation on y {
                    from: cy + orbitY - height / 2
                    to: cy + orbitY + (orbitRadius * 8) - height / 2
                    duration: (3000 + Math.random() * 2000) / animationSpeed
                    easing.type: Easing.InOutSine
                    loops: Animation.Infinite
                    running: orbState !== "error" && particleVisibility
                }

                NumberAnimation on opacity {
                    from: 0.15 * brightness
                    to: 0.7 * brightness
                    duration: (2000 + Math.random() * 1500) / animationSpeed
                    easing.type: Easing.InOutSine
                    loops: Animation.Infinite
                    running: orbState !== "error" && particleVisibility
                }
            }
        }
    }

    // ------------------------------------------------------------------
    // State-driven animation controllers
    // ------------------------------------------------------------------

    // --- STANDBY: slow breathing + gentle float ---
    NumberAnimation {
        target: coreGroup
        property: "scale"
        from: 1.0
        to: 1.06 * animationIntensity
        duration: (4500 / animationSpeed)
        easing.type: Easing.InOutSine
        loops: Animation.Infinite
        running: orbState === "standby"
    }

    NumberAnimation {
        target: coreGroup
        property: "y"
        from: cy - orbSize * 0.22
        to: cy - orbSize * 0.22 - (6 * animationIntensity)
        duration: (5200 / animationSpeed)
        easing.type: Easing.InOutSine
        loops: Animation.Infinite
        running: orbState === "standby"
    }

    // --- LISTENING: cyan pulse reacting to micLevel ---
    NumberAnimation {
        target: midGlowLayer
        property: "scale"
        from: 1.0
        to: 1.0 + (micLevel * 0.35 * animationIntensity)
        duration: 150
        running: orbState === "listening"
    }

    NumberAnimation {
        target: innerGlowLayer
        property: "opacity"
        from: 0.25 * glowIntensity * brightness
        to: 0.65 * glowIntensity * brightness
        duration: 200
        running: orbState === "listening"
    }

    // Listening outer ring breathes faster
    NumberAnimation {
        target: outerGlowLayer
        property: "opacity"
        from: 0.08 * glowIntensity * brightness
        to: 0.25 * glowIntensity * brightness
        duration: (900 / animationSpeed)
        easing.type: Easing.InOutSine
        loops: Animation.Infinite
        running: orbState === "listening"
    }

    // --- TRANSCRIBING: soft rotating particle swirl ---
    NumberAnimation {
        target: particleLayer
        property: "rotation"
        from: 0
        to: 360
        duration: (10000 / animationSpeed)
        easing.type: Easing.Linear
        loops: Animation.Infinite
        running: orbState === "transcribing"
    }

    NumberAnimation {
        target: coreGroup
        property: "scale"
        from: 1.0
        to: 1.04 * animationIntensity
        duration: (1800 / animationSpeed)
        easing.type: Easing.InOutSine
        loops: Animation.Infinite
        running: orbState === "transcribing"
    }

    // --- THINKING: fluid internal movement, lavender/cyan transition ---
    NumberAnimation {
        target: innerGlowLayer
        property: "color"
        from: cMint
        to: cLavender
        duration: (2400 / animationSpeed)
        easing.type: Easing.InOutSine
        loops: Animation.Infinite
        running: orbState === "thinking"
    }

    NumberAnimation {
        target: coreGroup
        property: "scale"
        from: 1.0
        to: 1.10 * animationIntensity
        duration: (1600 / animationSpeed)
        easing.type: Easing.InOutQuad
        loops: Animation.Infinite
        running: orbState === "thinking"
    }

    // --- SPEAKING: dynamic expansion/contraction (envelope) ---
    // Lightweight audio-envelope: sine-based pulsing when isSpeaking.
    NumberAnimation {
        target: coreGroup
        property: "scale"
        from: 1.0
        to: 1.18 * animationIntensity
        duration: (450 / animationSpeed)
        easing.type: Easing.InOutQuad
        loops: Animation.Infinite
        running: orbState === "speaking" && isSpeaking
    }

    NumberAnimation {
        target: innerGlowLayer
        property: "opacity"
        from: 0.35 * glowIntensity * brightness
        to: 0.85 * glowIntensity * brightness
        duration: (400 / animationSpeed)
        easing.type: Easing.InOutQuad
        loops: Animation.Infinite
        running: orbState === "speaking" && isSpeaking
    }

    NumberAnimation {
        target: midGlowLayer
        property: "color"
        from: cMain
        to: cLavender
        duration: (1500 / animationSpeed)
        easing.type: Easing.InOutSine
        loops: Animation.Infinite
        running: orbState === "speaking" && isSpeaking
    }

    // --- ERROR: subtle warning pulse without disturbing design ---
    NumberAnimation {
        target: outerGlowLayer
        property: "opacity"
        from: 0.10 * glowIntensity * brightness
        to: 0.30 * glowIntensity * brightness
        duration: (1100 / animationSpeed)
        easing.type: Easing.InOutSine
        loops: Animation.Infinite
        running: orbState === "error"
    }

    NumberAnimation {
        target: coreCircle
        property: "opacity"
        from: 0.9 * brightness
        to: 0.55 * brightness
        duration: (700 / animationSpeed)
        easing.type: Easing.InOutSine
        loops: Animation.Infinite
        running: orbState === "error"
    }

    // --- Global float (all non-error states) ---
    NumberAnimation {
        target: orbRoot
        property: "y"
        from: 0
        to: -4 * animationIntensity
        duration: (6000 / animationSpeed)
        easing.type: Easing.InOutSine
        loops: Animation.Infinite
        running: orbState !== "error"
    }
}
