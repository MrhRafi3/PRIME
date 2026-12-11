import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id: settingsDialog
    modal: true
    focus: true
    anchors.centerIn: parent
    width: 520
    height: 640
    padding: 20

    background: Rectangle {
        color: "#0A1424"
        radius: 14
        border.color: "#1E3A5F"
        border.width: 1
    }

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
    property bool cloudApiKeyConfigured: primeBridge.cloudApiKeyConfigured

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
        cloudApiKeyConfigured = primeBridge.cloudApiKeyConfigured
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            Text {
                text: "PRIME SETTINGS"
                color: "#E2F1FF"
                font.pixelSize: 15
                font.weight: Font.DemiBold
                font.letterSpacing: 2.5
                Layout.fillWidth: true
            }
            Button {
                text: "Close"
                onClicked: settingsDialog.close()
                background: Rectangle {
                    color: parent.hovered ? "#172A45" : "#0F1D32"
                    radius: 6
                    border.color: "#274B7A"
                    border.width: 1
                }
                contentItem: Text {
                    text: parent.text
                    color: "#94B8DB"
                    font.pixelSize: 12
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: "#15263E" }

        ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            ScrollBar.vertical.policy: ScrollBar.AsNeeded

            ColumnLayout {
                width: settingsDialog.width - 56
                spacing: 12

                // Always-On "Hey PRIME" Standby Opt-In
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 12
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2
                            Text {
                                text: "Always-On Wake Word ('Hey PRIME', Opt-In)"
                                color: "#DCEBFF"
                                font.pixelSize: 13
                                font.weight: Font.Medium
                            }
                            Text {
                                text: "Disabled by default. Offline sherpa-onnx + Silero VAD in RAM only; zero cloud audio."
                                color: "#6B86A8"
                                font.pixelSize: 11
                                wrapMode: Text.WordWrap
                                Layout.fillWidth: true
                            }
                        }
                        Switch {
                            checked: settingsDialog.alwaysOnChecked
                            onToggled: settingsDialog.alwaysOnChecked = checked
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        Text {
                            text: "Wake Threshold " + settingsDialog.selectedWakeThreshold.toFixed(2)
                            color: "#8FA9C9"
                            font.pixelSize: 11
                        }
                        Slider {
                            from: 0.10
                            to: 0.50
                            stepSize: 0.02
                            value: settingsDialog.selectedWakeThreshold
                            onMoved: settingsDialog.selectedWakeThreshold = value
                            Layout.fillWidth: true
                        }
                    }
                }

                // Double-Clap Opt-In
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Text {
                            text: "Double-Clap Activation (Opt-In)"
                            color: "#DCEBFF"
                            font.pixelSize: 13
                            font.weight: Font.Medium
                        }
                        Text {
                            text: "Disabled by default. Local transient analysis only; zero audio saved."
                            color: "#6B86A8"
                            font.pixelSize: 11
                            wrapMode: Text.WordWrap
                            Layout.fillWidth: true
                        }
                    }
                    Switch {
                        checked: settingsDialog.clapChecked
                        onToggled: settingsDialog.clapChecked = checked
                    }
                }

                // macOS Login LaunchAgent Opt-In
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Text {
                            text: "Start PRIME at macOS Login (User LaunchAgent)"
                            color: "#DCEBFF"
                            font.pixelSize: 13
                            font.weight: Font.Medium
                        }
                        Text {
                            text: "Status: " + primeBridge.launchAgentStatusText + " • User Aqua session only (no root)."
                            color: "#6B86A8"
                            font.pixelSize: 11
                            wrapMode: Text.WordWrap
                            Layout.fillWidth: true
                        }
                    }
                    Switch {
                        checked: settingsDialog.loginStartupChecked
                        onToggled: settingsDialog.loginStartupChecked = checked
                    }
                }

                // Language Priority
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    Text {
                        text: "Language Priority"
                        color: "#DCEBFF"
                        font.pixelSize: 13
                        font.weight: Font.Medium
                    }
                    RowLayout {
                        spacing: 8
                        Repeater {
                            model: [
                                { label: "Bangla + English (bn-en)", value: "bn-en" },
                                { label: "English Only (en)", value: "en" }
                            ]
                            delegate: Button {
                                required property var modelData
                                text: modelData.label
                                onClicked: settingsDialog.selectedLang = modelData.value
                                background: Rectangle {
                                    color: settingsDialog.selectedLang === modelData.value ? "#0E3352" : "#0E1A2B"
                                    radius: 6
                                    border.color: settingsDialog.selectedLang === modelData.value ? "#38BDF8" : "#1E3352"
                                    border.width: 1
                                }
                                contentItem: Text {
                                    text: parent.text
                                    color: settingsDialog.selectedLang === modelData.value ? "#E2F1FF" : "#8FA9C9"
                                    font.pixelSize: 11
                                    leftPadding: 8
                                    rightPadding: 8
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                }
                            }
                        }
                    }
                }

                // Offline STT Model Selection
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    Text {
                        text: "Offline Whisper STT Model"
                        color: "#DCEBFF"
                        font.pixelSize: 13
                        font.weight: Font.Medium
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Repeater {
                            model: [
                                { label: "Small q5_1 (181 MB)", value: "whisper-small-q5_1" },
                                { label: "Large-v3-Turbo q5_0 (547 MB)", value: "whisper-large-v3-turbo-q5_0" }
                            ]
                            delegate: Button {
                                required property var modelData
                                Layout.fillWidth: true
                                text: modelData.label
                                onClicked: settingsDialog.selectedStt = modelData.value
                                background: Rectangle {
                                    color: settingsDialog.selectedStt === modelData.value ? "#0E3352" : "#0E1A2B"
                                    radius: 6
                                    border.color: settingsDialog.selectedStt === modelData.value ? "#38BDF8" : "#1E3352"
                                    border.width: 1
                                }
                                contentItem: Text {
                                    text: parent.text
                                    color: settingsDialog.selectedStt === modelData.value ? "#E2F1FF" : "#8FA9C9"
                                    font.pixelSize: 11
                                    leftPadding: 8
                                    rightPadding: 8
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                }
                            }
                        }
                    }
                }

                // Offline TTS Controls
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            text: "Offline Voice Output (AVSpeechSynthesizer)"
                            color: "#DCEBFF"
                            font.pixelSize: 13
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }
                        Switch {
                            checked: settingsDialog.ttsChecked
                            onToggled: settingsDialog.ttsChecked = checked
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        Text { text: "English Voice:"; color: "#8FA9C9"; font.pixelSize: 11 }
                        Repeater {
                            model: ["Daniel", "Samantha", "Rishi"]
                            delegate: Button {
                                required property string modelData
                                text: modelData
                                onClicked: settingsDialog.selectedEnglishVoice = modelData
                                background: Rectangle {
                                    color: settingsDialog.selectedEnglishVoice === modelData ? "#0E3352" : "#0E1A2B"
                                    radius: 5
                                    border.color: settingsDialog.selectedEnglishVoice === modelData ? "#38BDF8" : "#1E3352"
                                    border.width: 1
                                }
                                contentItem: Text {
                                    text: parent.text
                                    color: settingsDialog.selectedEnglishVoice === modelData ? "#E2F1FF" : "#8FA9C9"
                                    font.pixelSize: 11
                                    leftPadding: 8
                                    rightPadding: 8
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                }
                            }
                        }
                        Item { Layout.fillWidth: true }
                        Text { text: "Bangla: Piya"; color: "#57B894"; font.pixelSize: 11 }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 12
                        Text { text: "Rate " + settingsDialog.selectedTtsRate.toFixed(2); color: "#8FA9C9"; font.pixelSize: 11 }
                        Slider {
                            from: 0.2
                            to: 0.85
                            value: settingsDialog.selectedTtsRate
                            onMoved: settingsDialog.selectedTtsRate = value
                            Layout.fillWidth: true
                        }
                        Text { text: "Vol " + Math.round(settingsDialog.selectedTtsVolume * 100) + "%"; color: "#8FA9C9"; font.pixelSize: 11 }
                        Slider {
                            from: 0.0
                            to: 1.0
                            value: settingsDialog.selectedTtsVolume
                            onMoved: settingsDialog.selectedTtsVolume = value
                            Layout.fillWidth: true
                        }
                    }
                }

                // Local MLX LLM & Memory Auto-Unload
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    Text {
                        text: "Local MLX LLM & M1 Memory Budget"
                        color: "#DCEBFF"
                        font.pixelSize: 13
                        font.weight: Font.Medium
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Repeater {
                            model: [
                                { label: "Qwen 2.5 1.5B (4-bit)", value: "qwen2.5-1.5b-4bit" },
                                { label: "Qwen 3 1.7B (4-bit)", value: "qwen3-1.7b-4bit" }
                            ]
                            delegate: Button {
                                required property var modelData
                                Layout.fillWidth: true
                                text: modelData.label
                                onClicked: settingsDialog.selectedModel = modelData.value
                                background: Rectangle {
                                    color: settingsDialog.selectedModel === modelData.value ? "#0E3352" : "#0E1A2B"
                                    radius: 6
                                    border.color: settingsDialog.selectedModel === modelData.value ? "#38BDF8" : "#1E3352"
                                    border.width: 1
                                }
                                contentItem: Text {
                                    text: parent.text
                                    color: settingsDialog.selectedModel === modelData.value ? "#E2F1FF" : "#8FA9C9"
                                    font.pixelSize: 11
                                    leftPadding: 8
                                    rightPadding: 8
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                }
                            }
                        }
                    }
                    RowLayout {
                        spacing: 8
                        Repeater {
                            model: [
                                { label: "Eco (2200 MB)", value: "eco" },
                                { label: "Balanced (3200 MB)", value: "balanced" }
                            ]
                            delegate: Button {
                                required property var modelData
                                text: modelData.label
                                onClicked: settingsDialog.selectedProfile = modelData.value
                                background: Rectangle {
                                    color: settingsDialog.selectedProfile === modelData.value ? "#0E3352" : "#0E1A2B"
                                    radius: 6
                                    border.color: settingsDialog.selectedProfile === modelData.value ? "#38BDF8" : "#1E3352"
                                    border.width: 1
                                }
                                contentItem: Text {
                                    text: parent.text
                                    color: settingsDialog.selectedProfile === modelData.value ? "#E2F1FF" : "#8FA9C9"
                                    font.pixelSize: 11
                                    leftPadding: 8
                                    rightPadding: 8
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                }
                            }
                        }
                        Item { Layout.fillWidth: true }
                        Text { text: "Idle Unload:"; color: "#8FA9C9"; font.pixelSize: 11 }
                        Repeater {
                            model: [
                                { label: "2m", value: 120 },
                                { label: "5m", value: 300 }
                            ]
                            delegate: Button {
                                required property var modelData
                                text: modelData.label
                                onClicked: settingsDialog.selectedIdleUnload = modelData.value
                                background: Rectangle {
                                    color: settingsDialog.selectedIdleUnload === modelData.value ? "#0E3352" : "#0E1A2B"
                                    radius: 6
                                    border.color: settingsDialog.selectedIdleUnload === modelData.value ? "#38BDF8" : "#1E3352"
                                    border.width: 1
                                }
                                contentItem: Text {
                                    text: parent.text
                                    color: settingsDialog.selectedIdleUnload === modelData.value ? "#E2F1FF" : "#8FA9C9"
                                    font.pixelSize: 11
                                    leftPadding: 8
                                    rightPadding: 8
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                }
                            }
                        }
                    }
                }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: "#15263E" }

        // Hybrid cloud opt-in (Nemotron via LiteLLM)
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 6
            Text {
                text: "Hybrid Cloud Inference (Opt-In)"
                color: "#DCEBFF"
                font.pixelSize: 13
                font.weight: Font.Medium
            }
            Text {
                text: {
                    if (!cloudApiKeyConfigured)
                        return "API key not found in PRIME_NEMOTRON_API_KEY environment variable. Set it to enable cloud inference."
                    return "API key configured in environment. Local Qwen MLX models remain the offline fallback."
                }
                color: cloudApiKeyConfigured ? "#57B894" : "#F59E0B"
                font.pixelSize: 11
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 12
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Text {
                        text: "Enable Nemotron Cloud (LiteLLM)"
                        color: "#DCEBFF"
                        font.pixelSize: 13
                        font.weight: Font.Medium
                    }
                    Text {
                        text: "Opt-in only. Automatic fallback to local Qwen MLX on quota/network failure. API key never logged."
                        color: "#6B86A8"
                        font.pixelSize: 11
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }
                }
                Switch {
                    checked: settingsDialog.cloudChecked
                    onToggled: settingsDialog.cloudChecked = checked
                }
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 10
                Text {
                    text: "Provider: " + primeBridge.cloudProvider + "  •  Cooldown: " + primeBridge.cloudCooldownSeconds + "s"
                    color: "#8FA9C9"
                    font.pixelSize: 11
                    Layout.fillWidth: true
                }
                Text {
                    text: primeBridge.cloudInCooldown ? "IN COOLDOWN" : "READY"
                    color: primeBridge.cloudInCooldown ? "#F59E0B" : "#34D399"
                    font.pixelSize: 11
                    font.weight: Font.DemiBold
                }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: "#15263E" }

        RowLayout {
            Layout.fillWidth: true
            Text {
                text: "100% local processing. No cloud STT/TTS."
                color: "#57B894"
                font.pixelSize: 11
                Layout.fillWidth: true
            }
            Button {
                text: "Save Local Config"
                onClicked: {
                    primeBridge.savePhase06Preferences(
                        settingsDialog.selectedLang,
                        settingsDialog.selectedProfile,
                        settingsDialog.clapChecked,
                        settingsDialog.selectedModel,
                        settingsDialog.selectedStt,
                        settingsDialog.ttsChecked,
                        settingsDialog.selectedEnglishVoice,
                        settingsDialog.selectedTtsRate,
                        settingsDialog.selectedTtsVolume,
                        settingsDialog.alwaysOnChecked,
                        settingsDialog.selectedWakeThreshold,
                        settingsDialog.selectedIdleUnload,
                        settingsDialog.loginStartupChecked,
                        settingsDialog.cloudChecked
                    )
                    settingsDialog.close()
                }
                background: Rectangle {
                    color: parent.hovered ? "#0284C7" : "#0369A1"
                    radius: 7
                }
                contentItem: Text {
                    text: parent.text
                    color: "#FFFFFF"
                    font.pixelSize: 12
                    font.weight: Font.Medium
                    leftPadding: 14
                    rightPadding: 14
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }
        }
    }
}
