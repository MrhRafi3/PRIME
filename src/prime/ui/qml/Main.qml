import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window {
    id: mainWindow
    width: 1180
    height: 780
    minimumWidth: 640
    minimumHeight: 560
    visible: true
    title: "Prime — Personal AI Assistant"
    color: "#F0FDFF"

    // ------------------------------------------------------------------
    // Responsive sizing helpers
    // ------------------------------------------------------------------
    property bool isMobile: width < 768
    property real orbDisplaySize: isMobile ? Math.min(width, height) * 0.42 : Math.min(width, height) * 0.45

    SettingsDialog {
        id: settingsDialog
    }

    // ------------------------------------------------------------------
    // Background: light gradient (morning sky)
    // ------------------------------------------------------------------
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#F0FDFF" }
            GradientStop { position: 0.5; color: "#E0F2FE" }
            GradientStop { position: 1.0; color: "#ECFDF5" }
        }
    }

    // ------------------------------------------------------------------
    // Global keyboard shortcut: Push-to-Talk
    // ------------------------------------------------------------------
    Shortcut {
        sequence: primeBridge.pttShortcut
        onActivated: primeBridge.togglePushToTalk()
    }

    // ------------------------------------------------------------------
    // Main content: single column (mobile) or row (desktop)
    // ------------------------------------------------------------------
    ColumnLayout {
        id: rootLayout
        anchors.fill: parent
        anchors.margins: isMobile ? 12 : 24
        spacing: isMobile ? 10 : 18

        // ==================== TOP BAR ====================
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: isMobile ? 56 : 64
            color: "#FFFFFF"
            radius: isMobile ? 16 : 20
            border.color: "#E2E8F0"
            border.width: 1

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: isMobile ? 16 : 24
                anchors.rightMargin: isMobile ? 16 : 24
                spacing: 12

                // Prime logo / name
                RowLayout {
                    spacing: 10
                    Rectangle {
                        width: isMobile ? 30 : 36
                        height: isMobile ? 30 : 36
                        radius: width / 2
                        color: "#22D3EE"
                        border.color: "#FFFFFF"
                        border.width: 2
                        Text {
                            anchors.centerIn: parent
                            text: "P"
                            color: "#0F172A"
                            font.pixelSize: isMobile ? 16 : 18
                            font.weight: Font.Bold
                        }
                    }
                    ColumnLayout {
                        spacing: 0
                        Text {
                            text: primeBridge.appName
                            color: "#0F172A"
                            font.pixelSize: isMobile ? 17 : 19
                            font.weight: Font.Bold
                            font.letterSpacing: 0.5
                        }
                        Text {
                            text: "LOCAL AI COMPANION"
                            color: "#64748B"
                            font.pixelSize: isMobile ? 9 : 10
                            font.letterSpacing: 1.2
                        }
                    }
                }

                Item { Layout.fillWidth: true }

                // Model selector (compact)
                RowLayout {
                    spacing: 6
                    Text {
                        text: "Model"
                        color: "#64748B"
                        font.pixelSize: isMobile ? 10 : 11
                        font.weight: Font.Medium
                    }
                    ComboBox {
                        id: modelCombo
                        model: primeBridge.availableModels
                        textRole: "display"
                        font.pixelSize: isMobile ? 11 : 12
                        width: isMobile ? 150 : 200
                        onActivated: primeBridge.selectModel(modelCombo.model[index].slug)
                        Component.onCompleted: {
                            for (var i = 0; i < model.count; i++) {
                                if (model.get(i).slug === primeBridge.selectedModelSlug) {
                                    currentIndex = i
                                    break
                                }
                            }
                        }
                        delegate: ItemDelegate {
                            text: modelData
                            font.pixelSize: isMobile ? 10 : 11
                            height: 32
                            contentItem: Text {
                                text: display
                                font.pixelSize: isMobile ? 10 : 11
                                color: "#0F172A"
                                elide: Text.ElideRight
                            }
                        }
                        background: Rectangle {
                            color: "#F8FAFC"
                            radius: 8
                            border.color: "#E2E8F0"
                            border.width: 1
                        }
                        popup: Popup {
                            background: Rectangle {
                                color: "#FFFFFF"
                                border.color: "#E2E8F0"
                                radius: 10
                            }
                            width: modelCombo.width
                            implicitHeight: contentItem.implicitHeight + 16
                            contentItem: ListView {
                                clip: true
                                currentIndex: modelCombo.currentIndex
                                model: modelCombo.model
                                delegate: ItemDelegate {
                                    text: modelData
                                    font.pixelSize: isMobile ? 11 : 12
                                    height: 40
                                    contentItem: Text {
                                        text: display
                                        font.pixelSize: isMobile ? 11 : 12
                                        color: "#0F172A"
                                        elide: Text.ElideRight
                                    }
                                    background: Rectangle {
                                        color: "transparent"
                                        border.color: "#E2E8F0"
                                        border.width: 1
                                    }
                                    highlighted: ListView.isCurrentItem
                                    onClicked: {
                                        modelCombo.currentIndex = index
                                        modelCombo.accepted()
                                    }
                                }
                            }
                        }
                    }

                    // Settings icon (top-right)
                    Button {
                        width: isMobile ? 36 : 40
                        height: isMobile ? 36 : 40
                        icon.source: "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'><path fill='%2364748B' d='M3 5v2h18V5H3zm16 14H5V8h14v11zM7 7a3 3 0 1 0 0 6 3 3 0 0 0 0-6z'/></svg>"
                        icon.width: 18
                        icon.height: 18
                        background: Rectangle {
                            color: parent.hovered ? "#E2E8F0" : "transparent"
                            radius: 10
                        }
                        onClicked: settingsDialog.open()
                    }
                }
            }
        }

        // ==================== CENTER: HERO ORB + STATUS ====================
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            ColumnLayout {
                anchors.centerIn: parent
                spacing: 16

                // Holographic orb
                PrimeOrb {
                    id: primeOrb
                    width: orbDisplaySize
                    height: orbDisplaySize
                    stateName: primeBridge.assistantState
                    micLevel: primeBridge.micLevel
                    isSpeaking: primeBridge.isSpeaking
                    brightness: primeBridge.orbBrightness
                    animationIntensity: primeBridge.orbAnimationIntensity
                    particleVisibility: primeBridge.orbParticleVisibility
                    animationSpeed: primeBridge.orbAnimationSpeed
                    glowIntensity: primeBridge.orbGlowIntensity
                }

                // Greeting / status text
                Column {
                    anchors.horizontalCenter: parent.horizontalCenter
                    spacing: 4

                    Text {
                        text: "Hello, I'm Prime."
                        color: "#0F172A"
                        font.pixelSize: isMobile ? 24 : 28
                        font.weight: Font.DemiBold
                        font.letterSpacing: 0.2
                    }

                    Text {
                        text: {
                            if (primeBridge.assistantState === "standby") return "Ready to assist"
                            if (primeBridge.assistantState === "listening") return "Listening…"
                            if (primeBridge.assistantState === "transcribing") return "Transcribing…"
                            if (primeBridge.assistantState === "thinking") return "Thinking…"
                            if (primeBridge.assistantState === "speaking") return "Speaking…"
                            if (primeBridge.assistantState === "error") return "Something went wrong"
                            return "Ready to assist"
                        }
                        color: "#64748B"
                        font.pixelSize: isMobile ? 13 : 15
                        font.weight: Font.Medium
                    }
                }
            }
        }

        // ==================== BOTTOM: INPUT + CONTROLS ====================
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: isMobile ? 64 : 72
            color: "#FFFFFF"
            radius: isMobile ? 20 : 24
            border.color: "#E2E8F0"
            border.width: 1

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: isMobile ? 18 : 24
                anchors.rightMargin: isMobile ? 12 : 24
                spacing: 10

                // Microphone / Voice Chat button
                Button {
                    id: micButton
                    width: isMobile ? 44 : 48
                    height: isMobile ? 44 : 48
                    text: primeBridge.isRecording ? "Stop" : "Mic"
                    font.pixelSize: isMobile ? 12 : 13
                    font.weight: Font.DemiBold
                    background: Rectangle {
                        color: primeBridge.isRecording ? "#FEE2E2" : "#F8FAFC"
                        radius: 12
                        border.color: "#E2E8F0"
                        border.width: 1
                    }
                    contentItem: Text {
                        text: primeBridge.isRecording ? "Stop" : "Mic"
                        color: primeBridge.isRecording ? "#EF4444" : "#0F172A"
                        font.pixelSize: isMobile ? 12 : 13
                        font.weight: Font.DemiBold
                    }
                    onClicked: {
                        if (primeBridge.isRecording) primeBridge.releasePushToTalk()
                        else primeBridge.startPushToTalk()
                    }
                }

                // Text input
                TextField {
                    id: promptInput
                    Layout.fillWidth: true
                    Layout.preferredHeight: isMobile ? 44 : 48
                    placeholderText: primeBridge.isGenerating ? "Generating…" : "Type a message (Bangla / English)…"
                    placeholderTextColor: "#94A3B8"
                    color: "#0F172A"
                    font.pixelSize: isMobile ? 14 : 15
                    leftPadding: 16
                    rightPadding: 12
                    background: Rectangle {
                        color: "#F8FAFC"
                        radius: 12
                        border.color: promptInput.activeFocus ? "#22D3EE" : "#E2E8F0"
                        border.width: 1
                    }
                    onAccepted: {
                        if (text.trim().length > 0) {
                            primeBridge.sendMessage(text)
                            text = ""
                        }
                    }
                }

                // Send button
                Button {
                    id: sendBtn
                    width: isMobile ? 44 : 96
                    height: isMobile ? 44 : 48
                    text: primeBridge.isGenerating ? "Stop" : (isMobile ? "Send" : "Send Message")
                    font.pixelSize: isMobile ? 12 : 13
                    font.weight: Font.DemiBold
                    enabled: primeBridge.isGenerating || promptInput.text.trim().length > 0
                    background: Rectangle {
                        color: primeBridge.isGenerating
                            ? "#FEE2E2"
                            : (sendBtn.enabled ? "#22D3EE" : "#E2E8F0")
                        radius: 12
                        border.color: primeBridge.isGenerating ? "#FCA5A5" : (sendBtn.enabled ? "#22D3EE" : "#E2E8F0")
                        border.width: 1
                    }
                    onClicked: {
                        if (primeBridge.isGenerating) {
                            primeBridge.cancelGeneration()
                        } else if (promptInput.text.trim().length > 0) {
                            primeBridge.sendMessage(promptInput.text)
                            promptInput.text = ""
                        }
                    }
                    contentItem: Text {
                        text: parent.text
                        color: sendBtn.enabled ? "#FFFFFF" : "#94A3B8"
                        font.pixelSize: isMobile ? 12 : 13
                        font.weight: Font.DemiBold
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                }
            }
        }

        // ==================== EXPANDABLE CHAT VIEW (hidden by default) ====================
        Rectangle {
            id: chatPanel
            visible: primeBridge.showChat
            opacity: primeBridge.showChat ? 1 : 0
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: "#FFFFFF"
            radius: 20
            border.color: "#E2E8F0"
            border.width: 1

            Behavior on visible { NumberAnimation { duration: 250 } }
            Behavior on opacity { NumberAnimation { duration: 250 } }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 12

                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        text: "Conversation"
                        color: "#0F172A"
                        font.pixelSize: isMobile ? 16 : 18
                        font.weight: Font.Semibold
                        Layout.fillWidth: true
                    }
                    Button {
                        text: "Close"
                        font.pixelSize: isMobile ? 12 : 13
                        background: Rectangle { color: "transparent"; radius: 8 }
                        onClicked: primeBridge.showChat = false
                    }
                }

                ListView {
                    id: messageList
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    spacing: 10
                    clip: true
                    model: primeBridge.messagesModel

                    delegate: Item {
                        width: messageList.width
                        implicitHeight: msgCol.implicitHeight + 24

                        ColumnLayout {
                            id: msgCol
                            anchors.horizontalCenter: msgKind === "user" ? parent.horizontalCenter : undefined
                            anchors.right: msgKind === "user" ? parent.right : undefined
                            anchors.left: msgKind !== "user" ? parent.left : undefined
                            spacing: 4

                            RowLayout {
                                Layout.fillWidth: true
                                Text {
                                    text: msgRole.toUpperCase()
                                    color: msgKind === "notice" ? "#F59E0B" : "#22D3EE"
                                    font.pixelSize: 10
                                    font.weight: Font.Bold
                                    font.letterSpacing: 1.0
                                    Layout.fillWidth: true
                                }
                                Text {
                                    text: msgTime
                                    color: "#94A3B8"
                                    font.pixelSize: 9
                                    font.family: "Menlo"
                                }
                            }

                            Rectangle {
                                Layout.fillWidth: true
                                radius: 12
                                color: msgKind === "user" ? "#E0F2FE" : (msgKind === "notice" ? "#FEF3C7" : "#F8FAFC")
                                border.color: msgKind === "user" ? "#22D3EE" : "#E2E8F0"
                                border.width: 1

                                Text {
                                    anchors.fill: parent
                                    anchors.margins: 12
                                    text: msgText
                                    color: "#0F172A"
                                    font.pixelSize: 13
                                    wrapMode: Text.WordWrap
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
