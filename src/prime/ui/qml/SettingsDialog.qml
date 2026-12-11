import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id: settingsDialog
    modal: true
    focus: true
    anchors.centerIn: parent
    width: 560
    height: 860
    padding: 0

    // ------------------------------------------------------------------
    // Bound properties (must come before child object declarations)
    // ------------------------------------------------------------------
    property string selectedLang: primeBridge.languageMode
    property string selectedProfile: primeBridge.memoryProfile
    property bool clapChecked: primeBridge.doubleClapEnabled
    property string selectedModel: primeBridge.selectedModelSlug
    property string selectedStt: primeBridge.sttModelSlug
    property bool ttsChecked: primeBridge.ttsEnabled
    property string selectedEnglishVoice: primeBridge.ttsEnglishVoice
    property real selectedTtsRate: primeBridge.ttsRate
    property real selectedTtsVolume: primeBridge.ttsVolume
    property bool alwaysOnChecked: primeBridge.alwaysOnOptedIn
    property real selectedWakeThreshold: primeBridge.wakeThreshold
    property int selectedIdleUnload: primeBridge.idleUnloadSeconds
    property bool loginStartupChecked: primeBridge.launchAtLoginEnabled
    property bool cloudChecked: primeBridge.cloudEnabled
    property int cloudCooldown: primeBridge.cloudCooldownSeconds
    property bool cloudApiKeyConfigured: primeBridge.cloudApiKeyConfigured

    // Orb appearance
    property real orbBrightness: primeBridge.orbBrightness
    property real orbAnimationIntensity: primeBridge.orbAnimationIntensity
    property bool orbParticleVisibility: primeBridge.orbParticleVisibility
    property real orbAnimationSpeed: primeBridge.orbAnimationSpeed
    property real orbGlowIntensity: primeBridge.orbGlowIntensity

    onOpened: {
        selectedLang = primeBridge.languageMode
        selectedProfile = primeBridge.memoryProfile
        clapChecked = primeBridge.doubleClapEnabled
        selectedModel = primeBridge.selectedModelSlug
        selectedStt = primeBridge.sttModelSlug
        ttsChecked = primeBridge.ttsEnabled
        selectedEnglishVoice = primeBridge.ttsEnglishVoice
        selectedTtsRate = primeBridge.ttsRate
        selectedTtsVolume = primeBridge.ttsVolume
        alwaysOnChecked = primeBridge.alwaysOnOptedIn
        selectedWakeThreshold = primeBridge.wakeThreshold
        selectedIdleUnload = primeBridge.idleUnloadSeconds
        loginStartupChecked = primeBridge.launchAtLoginEnabled
        cloudChecked = primeBridge.cloudEnabled
        cloudCooldown = primeBridge.cloudCooldownSeconds
        cloudApiKeyConfigured = primeBridge.cloudApiKeyConfigured

        orbBrightness = primeBridge.orbBrightness
        orbAnimationIntensity = primeBridge.orbAnimationIntensity
        orbParticleVisibility = primeBridge.orbParticleVisibility
        orbAnimationSpeed = primeBridge.orbAnimationSpeed
        orbGlowIntensity = primeBridge.orbGlowIntensity
    }

    background: Rectangle {
        color: "#FFFFFF"
        radius: 24
        border.color: "#E2E8F0"
        border.width: 1
    }

    // ------------------------------------------------------------------
    // Header
    // ------------------------------------------------------------------
    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 72
            color: "#F8FAFC"

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 20
                anchors.rightMargin: 20
                spacing: 12

                Text {
                    text: "SETTINGS"
                    color: "#0F172A"
                    font.pixelSize: 15
                    font.weight: Font.Bold
                    font.letterSpacing: 1.5
                    Layout.fillWidth: true
                }

                Button {
                    text: "Done"
                    font.pixelSize: 13
                    font.weight: Font.Medium
                    background: Rectangle { color: "transparent"; radius: 8 }
                    contentItem: Text {
                        text: "Done"
                        color: "#22D3EE"
                        font.pixelSize: 13
                        font.weight: Font.Medium
                    }
                    onClicked: settingsDialog.close()
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            height: 1
            color: "#E2E8F0"
        }

        // ------------------------------------------------------------------
        // Scrollable settings content
        // ------------------------------------------------------------------
        ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            ScrollBar.vertical.policy: ScrollBar.AsNeeded

            ColumnLayout {
                width: settingsDialog.width - 32
                spacing: 24

                // Helper row templates defined inline below
                // Each row: RowLayout with title column + control

                // ============ GENERAL ============
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    Text {
                        text: "General"
                        color: "#0F172A"
                        font.pixelSize: 13
                        font.weight: Font.Semibold
                        font.letterSpacing: 0.5
                        Layout.fillWidth: true
                    }
                    Text {
                        text: "Language, appearance, and core behavior"
                        color: "#64748B"
                        font.pixelSize: 10
                        Layout.fillWidth: true
                    }
                    Rectangle { Layout.fillWidth: true; height: 1; color: "#F1F5F9" }
                }

                // Language Priority
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Language Priority"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Choose Prime's preferred language for responses."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Repeater {
                        model: [
                            { label: "Bangla + English (bn-en)", value: "bn-en" },
                            { label: "English Only (en)", value: "en" }
                        ]
                        delegate: Button {
                            required property var modelData
                            text: modelData.label
                            checked: modelData.value === settingsDialog.selectedLang
                            font.pixelSize: 10
                            font.weight: Font.Medium
                            background: Rectangle {
                                color: modelData.value === settingsDialog.selectedLang ? "#E0F2FE" : "#F8FAFC"
                                radius: 8
                                border.color: modelData.value === settingsDialog.selectedLang ? "#22D3EE" : "#E2E8F0"
                                border.width: 1
                            }
                            onClicked: settingsDialog.selectedLang = modelData.value
                        }
                    }
                }

                // Memory Profile
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Memory Profile"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "RAM budget for local AI models on M1 8GB."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Repeater {
                        model: [
                            { label: "Eco (2200 MB)", value: "eco" },
                            { label: "Balanced (3200 MB)", value: "balanced" }
                        ]
                        delegate: Button {
                            required property var modelData
                            text: modelData.label
                            checked: modelData.value === settingsDialog.selectedProfile
                            font.pixelSize: 10
                            font.weight: Font.Medium
                            background: Rectangle {
                                color: modelData.value === settingsDialog.selectedProfile ? "#E0F2FE" : "#F8FAFC"
                                radius: 8
                                border.color: modelData.value === settingsDialog.selectedProfile ? "#22D3EE" : "#E2E8F0"
                                border.width: 1
                            }
                            onClicked: settingsDialog.selectedProfile = modelData.value
                        }
                    }
                }

                // ============ AI MODELS ============
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    Text {
                        text: "AI Models"
                        color: "#0F172A"
                        font.pixelSize: 13
                        font.weight: Font.Semibold
                        font.letterSpacing: 0.5
                        Layout.fillWidth: true
                    }
                    Text {
                        text: "Local MLX models and optional cloud inference"
                        color: "#64748B"
                        font.pixelSize: 10
                        Layout.fillWidth: true
                    }
                    Rectangle { Layout.fillWidth: true; height: 1; color: "#F1F5F9" }
                }

                // Local Model
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Local Model"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Approved offline MLX model for inference."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Repeater {
                        model: [
                            { label: "Qwen 2.5 1.5B (4-bit)", value: "qwen2.5-1.5b-4bit" },
                            { label: "Qwen 3 1.7B (4-bit)", value: "qwen3-1.7b-4bit" }
                        ]
                        delegate: Button {
                            required property var modelData
                            text: modelData.label
                            checked: modelData.value === settingsDialog.selectedModel
                            font.pixelSize: 10
                            font.weight: Font.Medium
                            background: Rectangle {
                                color: modelData.value === settingsDialog.selectedModel ? "#E0F2FE" : "#F8FAFC"
                                radius: 8
                                border.color: modelData.value === settingsDialog.selectedModel ? "#22D3EE" : "#E2E8F0"
                                border.width: 1
                            }
                            onClicked: settingsDialog.selectedModel = modelData.value
                        }
                    }
                }

                // Offline STT Model
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Offline STT Model"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Whisper model for speech-to-text."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Repeater {
                        model: [
                            { label: "Small q5_1 (fast, English-focused)", value: "whisper-small-q5_1" },
                            { label: "Large-v3-Turbo q5_0 (Bangla-capable)", value: "whisper-large-v3-turbo-q5_0" }
                        ]
                        delegate: Button {
                            required property var modelData
                            text: modelData.label
                            checked: modelData.value === settingsDialog.selectedStt
                            font.pixelSize: 10
                            font.weight: Font.Medium
                            background: Rectangle {
                                color: modelData.value === settingsDialog.selectedStt ? "#E0F2FE" : "#F8FAFC"
                                radius: 8
                                border.color: modelData.value === settingsDialog.selectedStt ? "#22D3EE" : "#E2E8F0"
                                border.width: 1
                            }
                            onClicked: settingsDialog.selectedStt = modelData.value
                        }
                    }
                }

                // ============ VOICE & SPEECH ============
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    Text {
                        text: "Voice & Speech"
                        color: "#0F172A"
                        font.pixelSize: 13
                        font.weight: Font.Semibold
                        font.letterSpacing: 0.5
                        Layout.fillWidth: true
                    }
                    Text {
                        text: "TTS voice, rate, and activation"
                        color: "#64748B"
                        font.pixelSize: 10
                        Layout.fillWidth: true
                    }
                    Rectangle { Layout.fillWidth: true; height: 1; color: "#F1F5F9" }
                }

                // Text-to-Speech toggle
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Text-to-Speech"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Speak AI replies aloud using macOS AVSpeech."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Switch {
                        checked: settingsDialog.ttsChecked
                        onCheckedChanged: settingsDialog.ttsChecked = checked
                    }
                }

                // English Voice
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "English Voice"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "TTS voice for English responses."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Repeater {
                        model: ["Daniel", "Samantha", "Rishi"]
                        delegate: Button {
                            required property string modelData
                            text: modelData
                            checked: modelData === settingsDialog.selectedEnglishVoice
                            font.pixelSize: 10
                            font.weight: Font.Medium
                            background: Rectangle {
                                color: modelData === settingsDialog.selectedEnglishVoice ? "#E0F2FE" : "#F8FAFC"
                                radius: 8
                                border.color: modelData === settingsDialog.selectedEnglishVoice ? "#22D3EE" : "#E2E8F0"
                                border.width: 1
                            }
                            onClicked: settingsDialog.selectedEnglishVoice = modelData
                        }
                    }
                }

                // TTS Rate
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "TTS Rate"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Speech speed multiplier."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Slider {
                        Layout.fillWidth: true
                        from: 0.1
                        to: 1.0
                        stepSize: 0.05
                        value: settingsDialog.selectedTtsRate
                        onValueChanged: settingsDialog.selectedTtsRate = value
                    }
                    Text {
                        text: settingsDialog.selectedTtsRate.toFixed(2)
                        color: "#22D3EE"
                        font.pixelSize: 10
                        font.weight: Font.Medium
                        width: 40
                    }
                }

                // TTS Volume
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "TTS Volume"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Output volume level."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Slider {
                        Layout.fillWidth: true
                        from: 0.0
                        to: 1.0
                        stepSize: 0.05
                        value: settingsDialog.selectedTtsVolume
                        onValueChanged: settingsDialog.selectedTtsVolume = value
                    }
                    Text {
                        text: (settingsDialog.selectedTtsVolume * 100).toFixed(0) + "%"
                        color: "#22D3EE"
                        font.pixelSize: 10
                        font.weight: Font.Medium
                        width: 40
                    }
                }

                // Double-Clap Activation
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Double-Clap Activation"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Opt-in. Detect two sharp hand claps to activate."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Switch {
                        checked: settingsDialog.clapChecked
                        onCheckedChanged: settingsDialog.clapChecked = checked
                    }
                }

                // ============ AVATAR / ORB ============
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    Text {
                        text: "Avatar / Orb"
                        color: "#0F172A"
                        font.pixelSize: 13
                        font.weight: Font.Semibold
                        font.letterSpacing: 0.5
                        Layout.fillWidth: true
                    }
                    Text {
                        text: "Customize Prime's holographic orb appearance"
                        color: "#64748B"
                        font.pixelSize: 10
                        Layout.fillWidth: true
                    }
                    Rectangle { Layout.fillWidth: true; height: 1; color: "#F1F5F9" }
                }

                // Orb Brightness
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Orb Brightness"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Overall brightness of the holographic orb."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Slider {
                        Layout.fillWidth: true
                        from: 0.0
                        to: 2.0
                        stepSize: 0.1
                        value: settingsDialog.orbBrightness
                        onValueChanged: settingsDialog.orbBrightness = value
                    }
                    Text {
                        text: settingsDialog.orbBrightness.toFixed(1)
                        color: "#22D3EE"
                        font.pixelSize: 10
                        font.weight: Font.Medium
                        width: 40
                    }
                }

                // Animation Intensity
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Animation Intensity"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Strength of orb breathing and movement."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Slider {
                        Layout.fillWidth: true
                        from: 0.0
                        to: 2.0
                        stepSize: 0.1
                        value: settingsDialog.orbAnimationIntensity
                        onValueChanged: settingsDialog.orbAnimationIntensity = value
                    }
                    Text {
                        text: settingsDialog.orbAnimationIntensity.toFixed(1)
                        color: "#22D3EE"
                        font.pixelSize: 10
                        font.weight: Font.Medium
                        width: 40
                    }
                }

                // Animation Speed
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Animation Speed"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Speed multiplier for orb animations."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Slider {
                        Layout.fillWidth: true
                        from: 0.1
                        to: 5.0
                        stepSize: 0.1
                        value: settingsDialog.orbAnimationSpeed
                        onValueChanged: settingsDialog.orbAnimationSpeed = value
                    }
                    Text {
                        text: settingsDialog.orbAnimationSpeed.toFixed(1) + "x"
                        color: "#22D3EE"
                        font.pixelSize: 10
                        font.weight: Font.Medium
                        width: 40
                    }
                }

                // Glow Intensity
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Glow Intensity"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Strength of outer glow layers."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Slider {
                        Layout.fillWidth: true
                        from: 0.0
                        to: 2.0
                        stepSize: 0.1
                        value: settingsDialog.orbGlowIntensity
                        onValueChanged: settingsDialog.orbGlowIntensity = value
                    }
                    Text {
                        text: settingsDialog.orbGlowIntensity.toFixed(1)
                        color: "#22D3EE"
                        font.pixelSize: 10
                        font.weight: Font.Medium
                        width: 40
                    }
                }

                // Floating Particles
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Floating Particles"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Show subtle particles orbiting the orb."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Switch {
                        checked: settingsDialog.orbParticleVisibility
                        onCheckedChanged: settingsDialog.orbParticleVisibility = checked
                    }
                }

                // ============ PRIVACY & SECURITY ============
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    Text {
                        text: "Privacy & Security"
                        color: "#0F172A"
                        font.pixelSize: 13
                        font.weight: Font.Semibold
                        font.letterSpacing: 0.5
                        Layout.fillWidth: true
                    }
                    Text {
                        text: "Microphone, wake word, and data"
                        color: "#64748B"
                        font.pixelSize: 10
                        Layout.fillWidth: true
                    }
                    Rectangle { Layout.fillWidth: true; height: 1; color: "#F1F5F9" }
                }

                // Always-On Wake Word
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Always-On Wake Word"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Opt-in. Offline 'Hey PRIME' detection. Requires microphone permission."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Switch {
                        checked: settingsDialog.alwaysOnChecked
                        onCheckedChanged: settingsDialog.alwaysOnChecked = checked
                    }
                }

                // Wake Threshold
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Wake Threshold"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Sensitivity for 'Hey PRIME' detection."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Slider {
                        Layout.fillWidth: true
                        from: 0.10
                        to: 0.50
                        stepSize: 0.02
                        value: settingsDialog.selectedWakeThreshold
                        onValueChanged: settingsDialog.selectedWakeThreshold = value
                    }
                    Text {
                        text: settingsDialog.selectedWakeThreshold.toFixed(2)
                        color: "#22D3EE"
                        font.pixelSize: 10
                        font.weight: Font.Medium
                        width: 40
                    }
                }

                // Launch at Login
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Launch at Login"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Start Prime automatically when you log in to macOS."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Switch {
                        checked: settingsDialog.loginStartupChecked
                        onCheckedChanged: settingsDialog.loginStartupChecked = checked
                    }
                }

                // Privacy Mute
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Privacy Mute"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Instantly disable microphone and stop all audio monitoring."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Switch {
                        checked: primeBridge.privacyMuted
                        onCheckedChanged: primeBridge.togglePrivacyMute()
                    }
                }

                // ============ CLOUD (OPTIONAL) ============
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    Text {
                        text: "Cloud (Optional)"
                        color: "#0F172A"
                        font.pixelSize: 13
                        font.weight: Font.Semibold
                        font.letterSpacing: 0.5
                        Layout.fillWidth: true
                    }
                    Text {
                        text: "Nemotron via LiteLLM — opt-in only"
                        color: "#64748B"
                        font.pixelSize: 10
                        Layout.fillWidth: true
                    }
                    Rectangle { Layout.fillWidth: true; height: 1; color: "#F1F5F9" }
                }

                // Enable Nemotron Cloud
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Enable Nemotron Cloud"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Opt-in only. Falls back to local Qwen MLX on quota/network failure. API key never logged."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Switch {
                        checked: settingsDialog.cloudChecked
                        onCheckedChanged: settingsDialog.cloudChecked = checked
                    }
                }

                // Cloud Provider
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Provider"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Cloud inference endpoint."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Repeater {
                        model: [{ label: "Nemotron (LiteLLM)", value: "nemotron" }]
                        delegate: Button {
                            required property var modelData
                            text: modelData.label
                            checked: modelData.value === primeBridge.cloudProvider
                            font.pixelSize: 10
                            font.weight: Font.Medium
                            background: Rectangle {
                                color: modelData.value === primeBridge.cloudProvider ? "#E0F2FE" : "#F8FAFC"
                                radius: 8
                                border.color: modelData.value === primeBridge.cloudProvider ? "#22D3EE" : "#E2E8F0"
                                border.width: 1
                            }
                            onClicked: {}
                        }
                    }
                }

                // Cloud Cooldown
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Cooldown (seconds)"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Seconds before cloud provider retries after failure."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Slider {
                        Layout.fillWidth: true
                        from: 30
                        to: 600
                        stepSize: 10
                        value: settingsDialog.cloudCooldown
                        onValueChanged: settingsDialog.cloudCooldown = value
                    }
                    Text {
                        text: settingsDialog.cloudCooldown.toFixed(0) + "s"
                        color: "#22D3EE"
                        font.pixelSize: 10
                        font.weight: Font.Medium
                        width: 40
                    }
                }

                // API Key Status
                Text {
                    text: settingsDialog.cloudApiKeyConfigured
                        ? "API key configured in PRIME_NEMOTRON_API_KEY environment variable."
                        : "API key not found. Set PRIME_NEMOTRON_API_KEY to enable cloud inference."
                    color: settingsDialog.cloudApiKeyConfigured ? "#10B981" : "#F59E0B"
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
                }

                // ============ MEMORY ============
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    Text {
                        text: "Memory"
                        color: "#0F172A"
                        font.pixelSize: 13
                        font.weight: Font.Semibold
                        font.letterSpacing: 0.5
                        Layout.fillWidth: true
                    }
                    Text {
                        text: "Conversation memory and idle unload"
                        color: "#64748B"
                        font.pixelSize: 10
                        Layout.fillWidth: true
                    }
                    Rectangle { Layout.fillWidth: true; height: 1; color: "#F1F5F9" }
                }

                // Idle Unload
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Idle Unload (seconds)"
                            color: "#0F172A"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Local models unload from memory after this many seconds of inactivity."
                            color: "#64748B"
                            font.pixelSize: 9
                            Layout.fillWidth: true
                        }
                    }
                    Slider {
                        Layout.fillWidth: true
                        from: 30
                        to: 600
                        stepSize: 10
                        value: settingsDialog.selectedIdleUnload
                        onValueChanged: settingsDialog.selectedIdleUnload = value
                    }
                    Text {
                        text: settingsDialog.selectedIdleUnload.toFixed(0) + "s"
                        color: "#22D3EE"
                        font.pixelSize: 10
                        font.weight: Font.Medium
                        width: 40
                    }
                }

                // ============ ABOUT ============
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    Text {
                        text: "About Prime"
                        color: "#0F172A"
                        font.pixelSize: 13
                        font.weight: Font.Semibold
                        font.letterSpacing: 0.5
                        Layout.fillWidth: true
                    }
                    Text {
                        text: "Version and creator information"
                        color: "#64748B"
                        font.pixelSize: 10
                        Layout.fillWidth: true
                    }
                    Rectangle { Layout.fillWidth: true; height: 1; color: "#F1F5F9" }
                }

                // Version
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    Text {
                        text: "Version"
                        color: "#64748B"
                        font.pixelSize: 12
                        font.weight: Font.Medium
                    }
                    Item { Layout.fillWidth: true }
                    Text {
                        text: "v" + primeBridge.versionText
                        color: "#0F172A"
                        font.pixelSize: 12
                        font.weight: Font.Medium
                    }
                }

                // Creator
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    Text {
                        text: "Creator"
                        color: "#64748B"
                        font.pixelSize: 12
                        font.weight: Font.Medium
                    }
                    Item { Layout.fillWidth: true }
                    Text {
                        text: "Mrh Rafi"
                        color: "#0F172A"
                        font.pixelSize: 12
                        font.weight: Font.Bold
                    }
                }

                Item { Layout.fillHeight: true }
            }
        }

        // ------------------------------------------------------------------
        // Footer: Save button
        // ------------------------------------------------------------------
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 64
            color: "#F8FAFC"

            Button {
                anchors.centerIn: parent
                text: "Save Settings"
                font.pixelSize: 14
                font.weight: Font.Semibold
                width: 200
                height: 44
                background: Rectangle {
                    color: parent.hovered ? "#0F9EDD" : "#22D3EE"
                    radius: 12
                }
                contentItem: Text {
                    text: "Save Settings"
                    color: "#FFFFFF"
                    font.pixelSize: 14
                    font.weight: Font.Semibold
                }
                onClicked: {
                    primeBridge.savePhase06Preferences(
                        selectedLang,
                        selectedProfile,
                        clapChecked,
                        selectedModel,
                        selectedStt,
                        ttsChecked,
                        selectedEnglishVoice,
                        selectedTtsRate,
                        selectedTtsVolume,
                        alwaysOnChecked,
                        selectedWakeThreshold,
                        selectedIdleUnload,
                        loginStartupChecked,
                        cloudChecked
                    )
                    // Persist orb settings
                    primeBridge._app.update_settings(
                        orb_brightness=orbBrightness,
                        orb_animation_intensity=orbAnimationIntensity,
                        orb_particle_visibility=orbParticleVisibility,
                        orb_animation_speed=orbAnimationSpeed,
                        orb_glow_intensity=orbGlowIntensity,
                        persist=True,
                    )
                    primeBridge.settingsChanged.emit()
                    settingsDialog.close()
                }
            }
        }
    }
}
