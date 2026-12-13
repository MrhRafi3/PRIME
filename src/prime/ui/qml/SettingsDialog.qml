import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Popup {
    id: settingsDialog
    modal: true
    focus: true
    anchors.centerIn: parent
    width: Math.min(parent ? parent.width - 48 : 580, 580)
    height: Math.min(parent ? parent.height - 48 : 640, 640)
    padding: 0

    property var theme: null

    readonly property color cSurface: theme ? theme.bgSurface : "#FFFFFF"
    readonly property color cSurfaceAlt: theme ? theme.bgSurfaceMuted : "#F8F8FC"
    readonly property color cBorder: theme ? theme.borderSubtle : "#E8E7F1"
    readonly property color cText: theme ? theme.textPrimary : "#17172B"
    readonly property color cMuted: theme ? theme.textSecondary : "#77778F"
    readonly property color cAccent: theme ? theme.accent : "#6254E8"
    readonly property color cAccentSoft: theme ? theme.accentSoft : "#EFEDFF"
    readonly property color cAccentText: theme ? theme.accentText : "#FFFFFF"

    property string selectedProfile: primeBridge.memoryProfile
    property bool autoLoadChecked: primeBridge.autoLoadModel
    property string selectedModel: primeBridge.selectedModelSlug
    property string selectedStt: primeBridge.sttModelSlug
    property bool clapChecked: primeBridge.doubleClapEnabled
    property bool alwaysOnChecked: primeBridge.alwaysOnOptedIn
    property real selectedWakeThreshold: primeBridge.wakeThreshold
    property int selectedIdleUnload: primeBridge.idleUnloadSeconds
    property bool loginStartupChecked: primeBridge.launchAtLoginEnabled

    onOpened: {
        selectedProfile = primeBridge.memoryProfile
        autoLoadChecked = primeBridge.autoLoadModel
        selectedModel = primeBridge.selectedModelSlug
        selectedStt = primeBridge.sttModelSlug
        clapChecked = primeBridge.doubleClapEnabled
        alwaysOnChecked = primeBridge.alwaysOnOptedIn
        selectedWakeThreshold = primeBridge.wakeThreshold
        selectedIdleUnload = primeBridge.idleUnloadSeconds
        loginStartupChecked = primeBridge.launchAtLoginEnabled
    }

    background: Rectangle {
        color: settingsDialog.cSurface
        radius: 16
        border.color: settingsDialog.cBorder
        border.width: 1
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // Header
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 58
            color: settingsDialog.cSurfaceAlt
            radius: 16

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                height: 16
                color: settingsDialog.cSurfaceAlt
            }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 20
                anchors.rightMargin: 16
                spacing: 12

                ColumnLayout {
                    spacing: 1
                    Layout.fillWidth: true
                    Text {
                        text: "Settings"
                        color: settingsDialog.cText
                        font.pixelSize: 15
                        font.weight: Font.DemiBold
                    }
                    Text {
                        text: "100% Local English AI & Speech Configuration"
                        color: settingsDialog.cMuted
                        font.pixelSize: 11
                    }
                }

                Button {
                    text: "Close"
                    implicitHeight: 30
                    background: Rectangle {
                        color: parent.hovered ? settingsDialog.cBorder : "transparent"
                        radius: 8
                    }
                    contentItem: Text {
                        text: "Close"
                        color: settingsDialog.cMuted
                        font.pixelSize: 12
                        font.weight: Font.Medium
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                    onClicked: settingsDialog.close()
                }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: settingsDialog.cBorder }

        // Scrollable Body
        ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            ScrollBar.vertical.policy: ScrollBar.AsNeeded
            contentWidth: availableWidth

            ColumnLayout {
                width: settingsDialog.width - 40
                x: 20
                spacing: 18

                Item { height: 2 }

                // ============ LOCAL AI MODELS ============
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    Text {
                        text: "Local AI Models"
                        color: settingsDialog.cText
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                    }
                    Text {
                        text: "On-device MLX models and M1 8GB memory management"
                        color: settingsDialog.cMuted
                        font.pixelSize: 11
                    }
                    Rectangle { Layout.fillWidth: true; height: 1; color: settingsDialog.cBorder }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Text {
                        text: "Default Local Model"
                        color: settingsDialog.cText
                        font.pixelSize: 12
                        font.weight: Font.Medium
                    }
                    Flow {
                        Layout.fillWidth: true
                        spacing: 8
                        Repeater {
                            model: primeBridge.availableModels
                            delegate: Button {
                                required property var modelData
                                text: modelData.shortName + (modelData.installed ? " ✓" : "")
                                implicitHeight: 32
                                background: Rectangle {
                                    color: modelData.slug === settingsDialog.selectedModel
                                        ? settingsDialog.cAccentSoft
                                        : settingsDialog.cSurfaceAlt
                                    radius: 8
                                    border.color: modelData.slug === settingsDialog.selectedModel
                                        ? settingsDialog.cAccent
                                        : settingsDialog.cBorder
                                    border.width: 1
                                }
                                contentItem: Text {
                                    text: parent.text
                                    color: modelData.slug === settingsDialog.selectedModel
                                        ? settingsDialog.cAccent
                                        : settingsDialog.cText
                                    font.pixelSize: 11
                                    font.weight: Font.Medium
                                    leftPadding: 10
                                    rightPadding: 10
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                }
                                onClicked: settingsDialog.selectedModel = modelData.slug
                            }
                        }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Auto-Load Model on Startup"
                            color: settingsDialog.cText
                            font.pixelSize: 12
                            font.weight: Font.Medium
                        }
                        Text {
                            text: "Load the selected MLX model in the background when PRIME opens."
                            color: settingsDialog.cMuted
                            font.pixelSize: 10
                            wrapMode: Text.WordWrap
                            Layout.fillWidth: true
                        }
                    }
                    Switch {
                        checked: settingsDialog.autoLoadChecked
                        onToggled: settingsDialog.autoLoadChecked = checked
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Memory Profile (M1 8GB)"
                            color: settingsDialog.cText
                            font.pixelSize: 12
                            font.weight: Font.Medium
                        }
                        Text {
                            text: "RAM budget & context window limit."
                            color: settingsDialog.cMuted
                            font.pixelSize: 10
                        }
                    }
                    Repeater {
                        model: [
                            { label: "Eco (2.2 GB)", value: "eco" },
                            { label: "Balanced (3.2 GB)", value: "balanced" }
                        ]
                        delegate: Button {
                            required property var modelData
                            text: modelData.label
                            implicitHeight: 32
                            implicitWidth: 118
                            background: Rectangle {
                                color: modelData.value === settingsDialog.selectedProfile
                                    ? settingsDialog.cAccentSoft
                                    : settingsDialog.cSurfaceAlt
                                radius: 8
                                border.color: modelData.value === settingsDialog.selectedProfile
                                    ? settingsDialog.cAccent
                                    : settingsDialog.cBorder
                                border.width: 1
                            }
                            contentItem: Text {
                                text: modelData.label
                                color: modelData.value === settingsDialog.selectedProfile
                                    ? settingsDialog.cAccent
                                    : settingsDialog.cText
                                font.pixelSize: 11
                                font.weight: Font.Medium
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                            }
                            onClicked: settingsDialog.selectedProfile = modelData.value
                        }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Idle Model Unload"
                            color: settingsDialog.cText
                            font.pixelSize: 12
                            font.weight: Font.Medium
                        }
                        Text {
                            text: "Unload unused AI & TTS models after inactivity."
                            color: settingsDialog.cMuted
                            font.pixelSize: 10
                        }
                    }
                    Slider {
                        Layout.preferredWidth: 140
                        from: 30
                        to: 600
                        stepSize: 30
                        value: settingsDialog.selectedIdleUnload
                        onMoved: settingsDialog.selectedIdleUnload = Math.round(value)
                    }
                    Text {
                        text: settingsDialog.selectedIdleUnload + "s"
                        color: settingsDialog.cAccent
                        font.pixelSize: 11
                        font.weight: Font.DemiBold
                        Layout.preferredWidth: 38
                        horizontalAlignment: Text.AlignRight
                    }
                }

                // ============ ENGLISH SPEECH INPUT & PRIVACY ============
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    Text {
                        text: "English Speech Input & Privacy"
                        color: settingsDialog.cText
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                    }
                    Text {
                        text: "Offline Whisper transcription, microphone access, and standby"
                        color: settingsDialog.cMuted
                        font.pixelSize: 11
                    }
                    Rectangle { Layout.fillWidth: true; height: 1; color: settingsDialog.cBorder }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Whisper STT Model"
                            color: settingsDialog.cText
                            font.pixelSize: 12
                            font.weight: Font.Medium
                        }
                        Text {
                            text: "English speech-to-text model."
                            color: settingsDialog.cMuted
                            font.pixelSize: 10
                        }
                    }
                    Repeater {
                        model: [
                            { label: "Small (Fast)", value: "whisper-small-q5_1" },
                            { label: "Large-v3 Turbo", value: "whisper-large-v3-turbo-q5_0" }
                        ]
                        delegate: Button {
                            required property var modelData
                            text: modelData.label
                            implicitHeight: 32
                            implicitWidth: 118
                            background: Rectangle {
                                color: modelData.value === settingsDialog.selectedStt
                                    ? settingsDialog.cAccentSoft
                                    : settingsDialog.cSurfaceAlt
                                radius: 8
                                border.color: modelData.value === settingsDialog.selectedStt
                                    ? settingsDialog.cAccent
                                    : settingsDialog.cBorder
                                border.width: 1
                            }
                            contentItem: Text {
                                text: modelData.label
                                color: modelData.value === settingsDialog.selectedStt
                                    ? settingsDialog.cAccent
                                    : settingsDialog.cText
                                font.pixelSize: 11
                                font.weight: Font.Medium
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                            }
                            onClicked: settingsDialog.selectedStt = modelData.value
                        }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Microphone Permission"
                            color: settingsDialog.cText
                            font.pixelSize: 12
                            font.weight: Font.Medium
                        }
                        Text {
                            text: "Status: " + primeBridge.micPermissionText + " • Shortcut: " + primeBridge.pttShortcut
                            color: settingsDialog.cMuted
                            font.pixelSize: 10
                        }
                    }
                    Button {
                        text: "Check Access"
                        implicitHeight: 30
                        background: Rectangle {
                            color: settingsDialog.cSurfaceAlt
                            radius: 8
                            border.color: settingsDialog.cBorder
                            border.width: 1
                        }
                        contentItem: Text {
                            text: "Check Access"
                            color: settingsDialog.cText
                            font.pixelSize: 11
                            font.weight: Font.Medium
                            leftPadding: 10
                            rightPadding: 10
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                        }
                        onClicked: primeBridge.requestMicrophonePermission()
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Always-On Wake Word ('Hey PRIME')"
                            color: settingsDialog.cText
                            font.pixelSize: 12
                            font.weight: Font.Medium
                        }
                        Text {
                            text: "Opt-in offline wake detection."
                            color: settingsDialog.cMuted
                            font.pixelSize: 10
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
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Double-Clap Activation"
                            color: settingsDialog.cText
                            font.pixelSize: 12
                            font.weight: Font.Medium
                        }
                        Text {
                            text: "Opt-in transient hand-clap trigger."
                            color: settingsDialog.cMuted
                            font.pixelSize: 10
                        }
                    }
                    Switch {
                        checked: settingsDialog.clapChecked
                        onToggled: settingsDialog.clapChecked = checked
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Microphone Privacy Mute"
                            color: settingsDialog.cText
                            font.pixelSize: 12
                            font.weight: Font.Medium
                        }
                        Text {
                            text: "Immediately disable all background mic monitoring."
                            color: settingsDialog.cMuted
                            font.pixelSize: 10
                        }
                    }
                    Switch {
                        checked: primeBridge.privacyMuted
                        onToggled: primeBridge.togglePrivacyMute()
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text {
                            text: "Launch at Login"
                            color: settingsDialog.cText
                            font.pixelSize: 12
                            font.weight: Font.Medium
                        }
                        Text {
                            text: "Status: " + primeBridge.launchAgentStatusText
                            color: settingsDialog.cMuted
                            font.pixelSize: 10
                        }
                    }
                    Switch {
                        checked: settingsDialog.loginStartupChecked
                        onToggled: settingsDialog.loginStartupChecked = checked
                    }
                }

                // ============ ABOUT ============
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    Text {
                        text: "About PRIME"
                        color: settingsDialog.cText
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                    }
                    Rectangle { Layout.fillWidth: true; height: 1; color: settingsDialog.cBorder }
                }

                RowLayout {
                    Layout.fillWidth: true
                    Text { text: "Version"; color: settingsDialog.cMuted; font.pixelSize: 12 }
                    Item { Layout.fillWidth: true }
                    Text { text: primeBridge.versionText; color: settingsDialog.cText; font.pixelSize: 12; font.weight: Font.Medium }
                }

                RowLayout {
                    Layout.fillWidth: true
                    Text { text: "Creator"; color: settingsDialog.cMuted; font.pixelSize: 12 }
                    Item { Layout.fillWidth: true }
                    Text { text: "Mrh Rafi"; color: settingsDialog.cText; font.pixelSize: 12; font.weight: Font.DemiBold }
                }

                Item { height: 6 }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: settingsDialog.cBorder }

        // Footer
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 58
            color: settingsDialog.cSurfaceAlt
            radius: 16

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                height: 16
                color: settingsDialog.cSurfaceAlt
            }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 20
                anchors.rightMargin: 20

                Text {
                    text: "System: " + primeBridge.cpuText + " CPU • " + Math.round(primeBridge.memoryRatio * 100) + "% RAM"
                    color: settingsDialog.cMuted
                    font.pixelSize: 11
                    Layout.fillWidth: true
                }

                Button {
                    text: "Save Settings"
                    implicitWidth: 136
                    implicitHeight: 36
                    background: Rectangle {
                        color: parent.hovered ? "#5143D6" : settingsDialog.cAccent
                        radius: 10
                    }
                    contentItem: Text {
                        text: "Save Settings"
                        color: settingsDialog.cAccentText
                        font.pixelSize: 12
                        font.weight: Font.DemiBold
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                    onClicked: {
                        primeBridge.savePhase06Preferences(
                            "en",
                            settingsDialog.selectedProfile,
                            settingsDialog.clapChecked,
                            settingsDialog.selectedModel,
                            settingsDialog.selectedStt,
                            primeBridge.ttsEnabled,
                            primeBridge.ttsVoice,
                            primeBridge.ttsSpeed,
                            primeBridge.ttsVolume,
                            settingsDialog.alwaysOnChecked,
                            settingsDialog.selectedWakeThreshold,
                            settingsDialog.selectedIdleUnload,
                            settingsDialog.loginStartupChecked
                        )
                        primeBridge.saveGeneralSettings(
                            "light",
                            settingsDialog.autoLoadChecked
                        )
                        settingsDialog.close()
                    }
                }
            }
        }
    }
}
