import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window {
    id: mainWindow
    width: 1240
    height: 780
    minimumWidth: 860
    minimumHeight: 600
    visible: true
    title: "PRIME"
    color: theme.bgPrimary

    Theme { id: theme }

    property bool voicePanelOpen: width >= 1060
    property bool memoryViewOpen: false

    SettingsDialog {
        id: settingsDialog
        theme: theme
    }

    Shortcut {
        sequence: primeBridge.pttShortcut
        onActivated: primeBridge.togglePushToTalk()
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        // ==================== LEFT SIDEBAR ====================
        Rectangle {
            id: leftSidebar
            Layout.preferredWidth: 244
            Layout.fillHeight: true
            color: theme.bgPrimary

            Rectangle {
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                anchors.right: parent.right
                width: 1
                color: theme.borderSubtle
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 14

                // Brand Header
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    Rectangle {
                        width: 36
                        height: 36
                        radius: 10
                        color: theme.accent

                        Text {
                            anchors.centerIn: parent
                            text: "P"
                            color: theme.accentText
                            font.pixelSize: 18
                            font.weight: Font.Bold
                        }
                    }

                    ColumnLayout {
                        spacing: 1
                        Layout.fillWidth: true
                        Text {
                            text: primeBridge.appName
                            color: theme.textPrimary
                            font.pixelSize: 15
                            font.weight: Font.Bold
                        }
                        RowLayout {
                            spacing: 5
                            Text {
                                text: "LOCAL AI"
                                color: theme.textSecondary
                                font.pixelSize: 10
                                font.weight: Font.DemiBold
                                font.letterSpacing: 0.6
                            }
                            Rectangle {
                                width: 6
                                height: 6
                                radius: 3
                                color: theme.success
                            }
                        }
                    }
                }

                // + New Chat button
                Button {
                    Layout.fillWidth: true
                    implicitHeight: 40
                    text: "+ New Chat"
                    background: Rectangle {
                        color: parent.hovered ? theme.accentHover : theme.accent
                        radius: 10
                    }
                    contentItem: Text {
                        text: "+ New Chat"
                        color: theme.accentText
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                    onClicked: {
                        mainWindow.memoryViewOpen = false
                        primeBridge.newConversation()
                    }
                }

                // Navigation Items
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    // Chats
                    Button {
                        Layout.fillWidth: true
                        implicitHeight: 36
                        background: Rectangle {
                            color: !mainWindow.memoryViewOpen
                                ? theme.accentSoft
                                : (parent.hovered ? theme.bgHover : "transparent")
                            radius: 9
                        }
                        contentItem: RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 12
                            anchors.rightMargin: 10
                            Text {
                                text: "Chats"
                                color: !mainWindow.memoryViewOpen ? theme.accent : theme.textPrimary
                                font.pixelSize: 13
                                font.weight: Font.DemiBold
                                Layout.fillWidth: true
                            }
                            Rectangle {
                                visible: primeBridge.conversationCount > 0
                                implicitWidth: Math.max(22, countLabel.implicitWidth + 10)
                                implicitHeight: 20
                                radius: 10
                                color: !mainWindow.memoryViewOpen ? "#DCD7FE" : theme.borderSubtle
                                Text {
                                    id: countLabel
                                    anchors.centerIn: parent
                                    text: primeBridge.conversationCount
                                    color: !mainWindow.memoryViewOpen ? theme.accent : theme.textSecondary
                                    font.pixelSize: 10
                                    font.weight: Font.DemiBold
                                }
                            }
                        }
                        onClicked: mainWindow.memoryViewOpen = false
                    }

                    // Memory
                    Button {
                        Layout.fillWidth: true
                        implicitHeight: 36
                        background: Rectangle {
                            color: mainWindow.memoryViewOpen
                                ? theme.accentSoft
                                : (parent.hovered ? theme.bgHover : "transparent")
                            radius: 9
                        }
                        contentItem: RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 12
                            anchors.rightMargin: 10
                            Text {
                                text: "Memory"
                                color: mainWindow.memoryViewOpen ? theme.accent : theme.textPrimary
                                font.pixelSize: 13
                                font.weight: mainWindow.memoryViewOpen ? Font.DemiBold : Font.Medium
                                Layout.fillWidth: true
                            }
                        }
                        onClicked: mainWindow.memoryViewOpen = !mainWindow.memoryViewOpen
                    }

                    // Voice
                    Button {
                        Layout.fillWidth: true
                        implicitHeight: 36
                        background: Rectangle {
                            color: mainWindow.voicePanelOpen
                                ? theme.bgHover
                                : (parent.hovered ? theme.bgHover : "transparent")
                            radius: 9
                        }
                        contentItem: RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 12
                            anchors.rightMargin: 10
                            Text {
                                text: "Voice"
                                color: theme.textPrimary
                                font.pixelSize: 13
                                font.weight: Font.Medium
                                Layout.fillWidth: true
                            }
                            Rectangle {
                                width: 6
                                height: 6
                                radius: 3
                                color: primeBridge.ttsEnabled ? theme.success : theme.textMuted
                            }
                        }
                        onClicked: mainWindow.voicePanelOpen = !mainWindow.voicePanelOpen
                    }

                    // Settings
                    Button {
                        Layout.fillWidth: true
                        implicitHeight: 36
                        background: Rectangle {
                            color: parent.hovered ? theme.bgHover : "transparent"
                            radius: 9
                        }
                        contentItem: RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 12
                            anchors.rightMargin: 10
                            Text {
                                text: "Settings"
                                color: theme.textPrimary
                                font.pixelSize: 13
                                font.weight: Font.Medium
                                Layout.fillWidth: true
                            }
                        }
                        onClicked: settingsDialog.open()
                    }
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: theme.borderSubtle }

                Text {
                    text: "Recent Conversations"
                    color: theme.textSecondary
                    font.pixelSize: 11
                    font.weight: Font.DemiBold
                }

                // Recent Conversations List
                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    spacing: 4
                    model: primeBridge.conversationsModel

                    delegate: Rectangle {
                        required property int convId
                        required property string convTitle
                        required property string convUpdated

                        width: ListView.view ? ListView.view.width : 210
                        height: 48
                        radius: 10
                        readonly property bool isActive: convId === primeBridge.activeConversationId
                        color: isActive
                            ? theme.accentSoft
                            : (convHover.hovered ? theme.bgSurface : "transparent")
                        border.color: isActive ? "#DDD9FE" : "transparent"
                        border.width: 1

                        HoverHandler { id: convHover }

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 10
                            anchors.rightMargin: 6
                            spacing: 6

                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 2
                                Text {
                                    text: convTitle
                                    color: theme.textPrimary
                                    font.pixelSize: 12
                                    font.weight: isActive ? Font.DemiBold : Font.Medium
                                    elide: Text.ElideRight
                                    Layout.fillWidth: true
                                }
                                Text {
                                    text: convUpdated
                                    color: theme.textSecondary
                                    font.pixelSize: 10
                                }
                            }

                            Button {
                                visible: convHover.hovered || isActive
                                implicitWidth: 22
                                implicitHeight: 22
                                background: Rectangle {
                                    color: parent.hovered ? theme.dangerSoft : "transparent"
                                    radius: 6
                                }
                                contentItem: Text {
                                    text: "×"
                                    color: theme.textSecondary
                                    font.pixelSize: 13
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                }
                                onClicked: primeBridge.deleteConversation(convId)
                            }
                        }

                        MouseArea {
                            anchors.fill: parent
                            anchors.rightMargin: 28
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                mainWindow.memoryViewOpen = false
                                primeBridge.selectConversation(convId)
                            }
                        }
                    }

                    Text {
                        anchors.centerIn: parent
                        visible: parent.count === 0
                        text: "No conversations yet"
                        color: theme.textMuted
                        font.pixelSize: 11
                    }
                }

                // Bottom On-Device Privacy Card
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 42
                    radius: 10
                    color: theme.bgSurface
                    border.color: theme.borderSubtle
                    border.width: 1

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 12
                        anchors.rightMargin: 12
                        spacing: 8

                        Rectangle {
                            width: 8
                            height: 8
                            radius: 4
                            color: theme.success
                        }

                        Text {
                            text: "On-device • Private"
                            color: theme.textPrimary
                            font.pixelSize: 11
                            font.weight: Font.Medium
                            Layout.fillWidth: true
                        }

                        Text {
                            text: "✓"
                            color: theme.success
                            font.pixelSize: 12
                            font.weight: Font.Bold
                        }
                    }
                }
            }
        }

        // ==================== CENTER WORKSPACE ====================
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: theme.bgSurface

            ColumnLayout {
                anchors.fill: parent
                spacing: 0

                // Top Bar
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 58
                    color: theme.bgSurface

                    Rectangle {
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom
                        height: 1
                        color: theme.borderSubtle
                    }

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 20
                        anchors.rightMargin: 20
                        spacing: 10

                        // Local AI Model Selector
                        ComboBox {
                            id: modelCombo
                            Layout.preferredWidth: 255
                            implicitHeight: 34
                            model: primeBridge.availableModels
                            textRole: "display"

                            function syncSelectedIndex() {
                                var items = primeBridge.availableModels
                                for (var i = 0; i < items.length; i++) {
                                    if (items[i].slug === primeBridge.selectedModelSlug) {
                                        currentIndex = i
                                        return
                                    }
                                }
                            }

                            Component.onCompleted: syncSelectedIndex()

                            Connections {
                                target: primeBridge
                                function onRuntimeChanged() { modelCombo.syncSelectedIndex() }
                                function onSettingsChanged() { modelCombo.syncSelectedIndex() }
                            }

                            onActivated: function(idx) {
                                var items = primeBridge.availableModels
                                if (idx >= 0 && idx < items.length) {
                                    primeBridge.selectModel(items[idx].slug)
                                }
                            }

                            background: Rectangle {
                                color: theme.bgSurfaceMuted
                                radius: 10
                                border.color: modelCombo.activeFocus ? theme.accent : theme.borderSubtle
                                border.width: 1
                            }

                            contentItem: Text {
                                leftPadding: 12
                                rightPadding: 24
                                text: modelCombo.displayText
                                color: theme.textPrimary
                                font.pixelSize: 12
                                font.weight: Font.Medium
                                elide: Text.ElideRight
                                verticalAlignment: Text.AlignVCenter
                            }

                            delegate: ItemDelegate {
                                required property var modelData
                                required property int index
                                width: modelCombo.width
                                height: 36
                                highlighted: modelCombo.highlightedIndex === index
                                background: Rectangle {
                                    color: highlighted ? theme.accentSoft : theme.bgSurface
                                }
                                contentItem: Text {
                                    text: modelData.display
                                    color: theme.textPrimary
                                    font.pixelSize: 12
                                    elide: Text.ElideRight
                                    verticalAlignment: Text.AlignVCenter
                                }
                            }

                            popup: Popup {
                                y: modelCombo.height + 4
                                width: modelCombo.width
                                implicitHeight: Math.min(200, contentItem.implicitHeight + 8)
                                padding: 4
                                background: Rectangle {
                                    color: theme.bgSurface
                                    border.color: theme.borderStrong
                                    radius: 10
                                }
                                contentItem: ListView {
                                    clip: true
                                    implicitHeight: contentHeight
                                    model: modelCombo.popup.visible ? modelCombo.delegateModel : null
                                    currentIndex: modelCombo.highlightedIndex
                                }
                            }
                        }

                        // Load / Unload Model button
                        Button {
                            implicitHeight: 34
                            enabled: !primeBridge.isModelLoading && (primeBridge.aiBackendConnected || primeBridge.isSelectedModelInstalled)
                            text: {
                                if (primeBridge.isModelLoading) return "Loading…"
                                if (primeBridge.aiBackendConnected) return "Unload"
                                if (primeBridge.isSelectedModelInstalled) return "Load Model"
                                return "Not Installed"
                            }
                            background: Rectangle {
                                color: primeBridge.aiBackendConnected
                                    ? theme.bgSurfaceMuted
                                    : (parent.enabled ? theme.accentSoft : theme.bgSurfaceMuted)
                                radius: 10
                                border.color: primeBridge.aiBackendConnected
                                    ? theme.borderSubtle
                                    : (parent.enabled ? "#D6D0FE" : theme.borderSubtle)
                                border.width: 1
                            }
                            contentItem: Text {
                                text: parent.text
                                leftPadding: 12
                                rightPadding: 12
                                color: primeBridge.aiBackendConnected
                                    ? theme.textSecondary
                                    : (parent.enabled ? theme.accent : theme.textMuted)
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                            }
                            onClicked: {
                                if (primeBridge.aiBackendConnected) primeBridge.unloadModel()
                                else primeBridge.loadModel()
                            }
                        }

                        // Status Pill
                        Rectangle {
                            implicitHeight: 28
                            implicitWidth: statusPillRow.implicitWidth + 20
                            radius: 14
                            color: {
                                var s = primeBridge.assistantState
                                if (s === "thinking" || s === "transcribing" || primeBridge.isModelLoading) return theme.warningSoft
                                if (s === "error" || s === "permission_denied" || s === "microphone_unavailable" || s === "suspended") return theme.dangerSoft
                                if (s === "listening" || s === "speaking") return theme.accentSoft
                                return theme.successSoft
                            }

                            RowLayout {
                                id: statusPillRow
                                anchors.centerIn: parent
                                spacing: 6

                                Rectangle {
                                    width: 7
                                    height: 7
                                    radius: 4
                                    color: {
                                        var s = primeBridge.assistantState
                                        if (s === "thinking" || s === "transcribing" || primeBridge.isModelLoading) return theme.warning
                                        if (s === "error" || s === "permission_denied" || s === "microphone_unavailable" || s === "suspended") return theme.danger
                                        if (s === "listening" || s === "speaking") return theme.accent
                                        return theme.success
                                    }
                                }

                                Text {
                                    text: {
                                        if (primeBridge.isModelLoading) return "Loading"
                                        if (primeBridge.assistantState === "idle")
                                            return primeBridge.aiBackendConnected ? "Ready" : "Standby"
                                        return primeBridge.assistantStateLabel
                                    }
                                    color: {
                                        var s = primeBridge.assistantState
                                        if (s === "thinking" || s === "transcribing" || primeBridge.isModelLoading) return theme.warning
                                        if (s === "error" || s === "permission_denied" || s === "microphone_unavailable" || s === "suspended") return theme.danger
                                        if (s === "listening" || s === "speaking") return theme.accent
                                        return theme.success
                                    }
                                    font.pixelSize: 11
                                    font.weight: Font.DemiBold
                                }
                            }
                        }

                        Item { Layout.fillWidth: true }

                        // Voice Panel Toggle
                        Button {
                            implicitHeight: 34
                            text: mainWindow.voicePanelOpen ? "Hide Voice" : "Voice Output"
                            background: Rectangle {
                                color: mainWindow.voicePanelOpen ? theme.accentSoft : theme.bgSurfaceMuted
                                radius: 10
                                border.color: mainWindow.voicePanelOpen ? "#D6D0FE" : theme.borderSubtle
                                border.width: 1
                            }
                            contentItem: Text {
                                text: parent.text
                                leftPadding: 12
                                rightPadding: 12
                                color: mainWindow.voicePanelOpen ? theme.accent : theme.textPrimary
                                font.pixelSize: 12
                                font.weight: Font.Medium
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                            }
                            onClicked: mainWindow.voicePanelOpen = !mainWindow.voicePanelOpen
                        }

                        // Settings icon button
                        Button {
                            implicitWidth: 34
                            implicitHeight: 34
                            text: "⚙"
                            background: Rectangle {
                                color: parent.hovered ? theme.bgHover : theme.bgSurfaceMuted
                                radius: 10
                                border.color: theme.borderSubtle
                                border.width: 1
                            }
                            contentItem: Text {
                                text: "⚙"
                                color: theme.textSecondary
                                font.pixelSize: 14
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                            }
                            onClicked: settingsDialog.open()
                        }
                    }
                }

                // Center Content Area
                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    // ---- MEMORY VIEW ----
                    ColumnLayout {
                        visible: mainWindow.memoryViewOpen
                        anchors.fill: parent
                        anchors.margins: 28
                        spacing: 16

                        RowLayout {
                            Layout.fillWidth: true
                            ColumnLayout {
                                spacing: 2
                                Layout.fillWidth: true
                                Text {
                                    text: "Local Memory"
                                    color: theme.textPrimary
                                    font.pixelSize: 20
                                    font.weight: Font.DemiBold
                                }
                                Text {
                                    text: "Facts and preferences stored privately in local SQLite."
                                    color: theme.textSecondary
                                    font.pixelSize: 12
                                }
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 10

                            TextField {
                                id: memKeyField
                                Layout.preferredWidth: 180
                                Layout.preferredHeight: 38
                                placeholderText: "Key (e.g. role)"
                                placeholderTextColor: theme.textMuted
                                color: theme.textPrimary
                                font.pixelSize: 12
                                background: Rectangle {
                                    color: theme.bgSurfaceMuted
                                    radius: 10
                                    border.color: theme.borderSubtle
                                }
                            }
                            TextField {
                                id: memValField
                                Layout.fillWidth: true
                                Layout.preferredHeight: 38
                                placeholderText: "Remember something about you or your work…"
                                placeholderTextColor: theme.textMuted
                                color: theme.textPrimary
                                font.pixelSize: 12
                                background: Rectangle {
                                    color: theme.bgSurfaceMuted
                                    radius: 10
                                    border.color: theme.borderSubtle
                                }
                            }
                            Button {
                                implicitWidth: 100
                                implicitHeight: 38
                                enabled: memKeyField.text.trim().length > 0 && memValField.text.trim().length > 0
                                text: "Save Note"
                                background: Rectangle {
                                    color: parent.enabled ? theme.accent : theme.borderSubtle
                                    radius: 10
                                }
                                contentItem: Text {
                                    text: "Save Note"
                                    color: theme.accentText
                                    font.pixelSize: 12
                                    font.weight: Font.DemiBold
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                }
                                onClicked: {
                                    primeBridge.saveMemoryNote("user", memKeyField.text, memValField.text)
                                    memKeyField.text = ""
                                    memValField.text = ""
                                }
                            }
                        }

                        ListView {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            clip: true
                            spacing: 8
                            model: primeBridge.memoriesModel

                            delegate: Rectangle {
                                required property string memCategory
                                required property string memKey
                                required property string memContent
                                required property string memUpdated

                                width: ListView.view ? ListView.view.width : 500
                                implicitHeight: memRow.implicitHeight + 20
                                radius: 12
                                color: theme.bgSurfaceMuted
                                border.color: theme.borderSubtle
                                border.width: 1

                                RowLayout {
                                    id: memRow
                                    anchors.fill: parent
                                    anchors.margins: 12
                                    spacing: 12

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 3
                                        Text {
                                            text: memKey
                                            color: theme.accent
                                            font.pixelSize: 12
                                            font.weight: Font.DemiBold
                                        }
                                        Text {
                                            text: memContent
                                            color: theme.textPrimary
                                            font.pixelSize: 13
                                            wrapMode: Text.WordWrap
                                            Layout.fillWidth: true
                                        }
                                    }

                                    Text {
                                        text: memUpdated
                                        color: theme.textMuted
                                        font.pixelSize: 11
                                    }

                                    Button {
                                        implicitWidth: 28
                                        implicitHeight: 28
                                        background: Rectangle {
                                            color: parent.hovered ? theme.dangerSoft : "transparent"
                                            radius: 6
                                        }
                                        contentItem: Text {
                                            text: "×"
                                            color: theme.textSecondary
                                            font.pixelSize: 14
                                            horizontalAlignment: Text.AlignHCenter
                                            verticalAlignment: Text.AlignVCenter
                                        }
                                        onClicked: primeBridge.deleteMemoryNote(memCategory, memKey)
                                    }
                                }
                            }

                            Text {
                                anchors.centerIn: parent
                                visible: parent.count === 0
                                text: "No memory notes saved yet."
                                color: theme.textMuted
                                font.pixelSize: 13
                            }
                        }
                    }

                    // ---- WELCOME HERO (no messages) ----
                    ColumnLayout {
                        visible: !mainWindow.memoryViewOpen && !primeBridge.hasMessages
                        anchors.centerIn: parent
                        width: Math.min(parent.width - 56, 620)
                        spacing: 18

                        // Soft lavender halo + violet P emblem
                        Item {
                            Layout.alignment: Qt.AlignHCenter
                            width: 100
                            height: 82

                            Rectangle {
                                anchors.centerIn: parent
                                width: 92
                                height: 70
                                radius: 35
                                color: theme.accentSoft
                                opacity: 0.9
                            }

                            Rectangle {
                                anchors.centerIn: parent
                                width: 56
                                height: 56
                                radius: 16
                                color: theme.accent

                                Text {
                                    anchors.centerIn: parent
                                    text: "P"
                                    color: theme.accentText
                                    font.pixelSize: 28
                                    font.weight: Font.Bold
                                }
                            }
                        }

                        ColumnLayout {
                            Layout.alignment: Qt.AlignHCenter
                            spacing: 6

                            Text {
                                Layout.alignment: Qt.AlignHCenter
                                text: primeBridge.greetingText
                                color: theme.textPrimary
                                font.pixelSize: 26
                                font.weight: Font.DemiBold
                            }

                            Text {
                                Layout.alignment: Qt.AlignHCenter
                                text: primeBridge.aiBackendConnected
                                    ? "Your assistant, running privately on this Mac."
                                    : (primeBridge.isSelectedModelInstalled
                                        ? "Your assistant, running privately on this Mac. Click 'Load Model' above to start."
                                        : "No local model installed in the Models folder.")
                                color: theme.textSecondary
                                font.pixelSize: 13
                                horizontalAlignment: Text.AlignHCenter
                                wrapMode: Text.WordWrap
                            }
                        }

                        // 3 English Starter Cards
                        RowLayout {
                            Layout.fillWidth: true
                            Layout.topMargin: 6
                            spacing: 12

                            Repeater {
                                model: [
                                    { title: "Summarize a document", prompt: "Help me summarize key points from a document." },
                                    { title: "Help me write", prompt: "Help me write a clear and concise email." },
                                    { title: "Plan my day", prompt: "Can you help me plan my day with 4 practical priorities?" }
                                ]
                                delegate: Button {
                                    required property var modelData
                                    Layout.fillWidth: true
                                    implicitHeight: 54
                                    background: Rectangle {
                                        color: parent.hovered ? theme.accentSoft : theme.bgSurface
                                        radius: 12
                                        border.color: parent.hovered ? "#D6D0FE" : theme.borderSubtle
                                        border.width: 1
                                    }
                                    contentItem: Text {
                                        text: modelData.title
                                        color: theme.textPrimary
                                        font.pixelSize: 12
                                        font.weight: Font.Medium
                                        horizontalAlignment: Text.AlignHCenter
                                        verticalAlignment: Text.AlignVCenter
                                        wrapMode: Text.WordWrap
                                    }
                                    onClicked: primeBridge.sendMessage(modelData.prompt)
                                }
                            }
                        }
                    }

                    // ---- CONVERSATION FEED ----
                    ListView {
                        id: messageList
                        visible: !mainWindow.memoryViewOpen && primeBridge.hasMessages
                        anchors.fill: parent
                        anchors.margins: 24
                        spacing: 16
                        clip: true
                        model: primeBridge.messagesModel

                        onCountChanged: {
                            Qt.callLater(function() {
                                if (messageList.count > 0) messageList.positionViewAtEnd()
                            })
                        }

                        delegate: Item {
                            required property string msgRole
                            required property string msgText
                            required property string msgTime
                            required property string msgKind

                            width: messageList.width
                            implicitHeight: msgWrapper.implicitHeight

                            ColumnLayout {
                                id: msgWrapper
                                width: parent.width
                                spacing: 4

                                // User message (right aligned lavender pill)
                                RowLayout {
                                    visible: msgKind === "user"
                                    Layout.fillWidth: true
                                    spacing: 8

                                    Item { Layout.fillWidth: true }

                                    ColumnLayout {
                                        spacing: 4
                                        Layout.maximumWidth: Math.min(messageList.width * 0.72, 560)

                                        Rectangle {
                                            Layout.fillWidth: true
                                            implicitWidth: userText.implicitWidth + 28
                                            implicitHeight: userText.implicitHeight + 20
                                            radius: 16
                                            color: theme.accentSoft

                                            TextEdit {
                                                id: userText
                                                anchors.fill: parent
                                                anchors.leftMargin: 14
                                                anchors.rightMargin: 14
                                                anchors.topMargin: 10
                                                anchors.bottomMargin: 10
                                                text: msgText
                                                color: theme.textPrimary
                                                font.pixelSize: 13
                                                wrapMode: TextEdit.Wrap
                                                readOnly: true
                                                selectByMouse: true
                                            }
                                        }

                                        Text {
                                            Layout.alignment: Qt.AlignRight
                                            text: msgTime
                                            color: theme.textMuted
                                            font.pixelSize: 10
                                        }
                                    }
                                }

                                // Assistant / Notice message (left aligned card)
                                RowLayout {
                                    visible: msgKind !== "user"
                                    Layout.fillWidth: true
                                    Layout.maximumWidth: Math.min(messageList.width * 0.82, 660)
                                    spacing: 10

                                    Rectangle {
                                        Layout.alignment: Qt.AlignTop
                                        width: 28
                                        height: 28
                                        radius: 8
                                        color: msgKind === "notice" ? theme.warningSoft : theme.accent

                                        Text {
                                            anchors.centerIn: parent
                                            text: msgKind === "notice" ? "!" : "P"
                                            color: msgKind === "notice" ? theme.warning : theme.accentText
                                            font.pixelSize: 13
                                            font.weight: Font.Bold
                                        }
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 4

                                        Rectangle {
                                            Layout.fillWidth: true
                                            implicitHeight: replyText.implicitHeight + 24
                                            radius: 14
                                            color: msgKind === "notice" ? theme.warningSoft : theme.bgSurfaceMuted
                                            border.color: msgKind === "notice" ? "#FCD34D" : theme.borderSubtle
                                            border.width: 1

                                            Text {
                                                id: replyText
                                                anchors.fill: parent
                                                anchors.margins: 12
                                                text: msgText.length > 0 ? msgText : "Thinking…"
                                                textFormat: msgKind === "assistant" ? Text.MarkdownText : Text.PlainText
                                                color: theme.textPrimary
                                                font.pixelSize: 13
                                                lineHeight: 1.35
                                                wrapMode: Text.WordWrap
                                            }
                                        }

                                        RowLayout {
                                            Layout.fillWidth: true
                                            spacing: 10

                                            Text {
                                                text: msgTime
                                                color: theme.textMuted
                                                font.pixelSize: 10
                                            }

                                            Button {
                                                visible: msgKind === "assistant" && msgText.length > 0
                                                implicitHeight: 22
                                                background: Rectangle {
                                                    color: parent.hovered ? theme.bgHover : "transparent"
                                                    radius: 6
                                                }
                                                contentItem: Text {
                                                    text: "Copy"
                                                    leftPadding: 6
                                                    rightPadding: 6
                                                    color: theme.textSecondary
                                                    font.pixelSize: 10
                                                    font.weight: Font.Medium
                                                    horizontalAlignment: Text.AlignHCenter
                                                    verticalAlignment: Text.AlignVCenter
                                                }
                                                onClicked: primeBridge.copyToClipboard(msgText)
                                            }

                                            Button {
                                                visible: msgKind === "assistant" && msgText.length > 0 && primeBridge.ttsEnabled
                                                implicitHeight: 22
                                                background: Rectangle {
                                                    color: parent.hovered ? theme.accentSoft : "transparent"
                                                    radius: 6
                                                }
                                                contentItem: Text {
                                                    text: primeBridge.isSpeaking ? "Stop" : "Speak"
                                                    leftPadding: 6
                                                    rightPadding: 6
                                                    color: primeBridge.isSpeaking ? theme.danger : theme.accent
                                                    font.pixelSize: 10
                                                    font.weight: Font.DemiBold
                                                    horizontalAlignment: Text.AlignHCenter
                                                    verticalAlignment: Text.AlignVCenter
                                                }
                                                onClicked: {
                                                    if (primeBridge.isSpeaking) primeBridge.stopSpeaking()
                                                    else primeBridge.speakMessage(msgText)
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // Inline Voice Recording / Error Banner
                Rectangle {
                    visible: primeBridge.isRecording || primeBridge.isTranscribing || primeBridge.voiceErrorText.length > 0 || primeBridge.transcriptionPreview.length > 0
                    Layout.fillWidth: true
                    Layout.leftMargin: 24
                    Layout.rightMargin: 24
                    Layout.bottomMargin: 8
                    Layout.preferredHeight: 36
                    radius: 10
                    color: primeBridge.voiceErrorText.length > 0 ? theme.dangerSoft : theme.accentSoft
                    border.color: primeBridge.voiceErrorText.length > 0 ? theme.danger : "#DDD9FE"
                    border.width: 1

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 12
                        anchors.rightMargin: 10
                        spacing: 10

                        Rectangle {
                            visible: primeBridge.isRecording
                            Layout.preferredWidth: 72
                            height: 6
                            radius: 3
                            color: theme.borderSubtle
                            Rectangle {
                                width: parent.width * Math.min(1.0, primeBridge.micLevel * 2.5)
                                height: parent.height
                                radius: 3
                                color: theme.accent
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            text: primeBridge.voiceErrorText.length > 0
                                ? primeBridge.voiceErrorText
                                : primeBridge.transcriptionPreview
                            color: primeBridge.voiceErrorText.length > 0 ? theme.danger : theme.textPrimary
                            font.pixelSize: 11
                            elide: Text.ElideRight
                        }

                        Button {
                            visible: primeBridge.isRecording
                            implicitHeight: 24
                            background: Rectangle { color: theme.dangerSoft; radius: 6 }
                            contentItem: Text {
                                text: "Cancel"
                                leftPadding: 8
                                rightPadding: 8
                                color: theme.danger
                                font.pixelSize: 10
                                font.weight: Font.DemiBold
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                            }
                            onClicked: primeBridge.cancelVoiceInput()
                        }

                        Button {
                            visible: primeBridge.voiceErrorText.length > 0 || (!primeBridge.isRecording && primeBridge.transcriptionPreview.length > 0)
                            implicitWidth: 24
                            implicitHeight: 24
                            background: Rectangle { color: "transparent"; radius: 6 }
                            contentItem: Text {
                                text: "×"
                                color: theme.textSecondary
                                font.pixelSize: 13
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                            }
                            onClicked: primeBridge.dismissVoiceError()
                        }
                    }
                }

                // Bottom Composer Dock
                Rectangle {
                    Layout.fillWidth: true
                    Layout.leftMargin: 24
                    Layout.rightMargin: 24
                    Layout.bottomMargin: 20
                    Layout.preferredHeight: 54
                    radius: 27
                    color: theme.bgSurface
                    border.color: promptInput.activeFocus ? theme.accent : theme.borderSubtle
                    border.width: 1

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 16
                        anchors.rightMargin: 8
                        spacing: 8

                        TextField {
                            id: promptInput
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            placeholderText: primeBridge.isGenerating
                                ? "Generating response locally…"
                                : "Message PRIME…"
                            placeholderTextColor: theme.textMuted
                            color: theme.textPrimary
                            font.pixelSize: 13
                            verticalAlignment: TextInput.AlignVCenter
                            background: Rectangle { color: "transparent" }
                            onAccepted: {
                                if (text.trim().length > 0 && !primeBridge.isGenerating) {
                                    mainWindow.memoryViewOpen = false
                                    primeBridge.sendMessage(text)
                                    text = ""
                                }
                            }
                        }

                        // Microphone button
                        Button {
                            implicitWidth: primeBridge.isRecording ? 76 : 38
                            implicitHeight: 38
                            background: Rectangle {
                                color: primeBridge.isRecording
                                    ? theme.dangerSoft
                                    : (parent.hovered ? theme.accentSoft : theme.bgSurfaceMuted)
                                radius: 19
                                border.color: primeBridge.isRecording ? theme.danger : theme.borderSubtle
                                border.width: 1
                            }
                            contentItem: Text {
                                text: primeBridge.isRecording ? ("Stop " + primeBridge.recordingDurationText) : "Mic"
                                color: primeBridge.isRecording ? theme.danger : theme.accent
                                font.pixelSize: 11
                                font.weight: Font.DemiBold
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                            }
                            onClicked: {
                                if (primeBridge.isRecording) primeBridge.releasePushToTalk()
                                else primeBridge.startPushToTalk()
                            }
                        }

                        // Send / Stop button
                        Button {
                            implicitWidth: 38
                            implicitHeight: 38
                            enabled: primeBridge.isGenerating || promptInput.text.trim().length > 0
                            background: Rectangle {
                                color: primeBridge.isGenerating
                                    ? theme.danger
                                    : (parent.enabled ? theme.accent : theme.borderSubtle)
                                radius: 19
                            }
                            contentItem: Text {
                                text: primeBridge.isGenerating ? "■" : "➤"
                                color: theme.accentText
                                font.pixelSize: 13
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                            }
                            onClicked: {
                                if (primeBridge.isGenerating) {
                                    primeBridge.cancelGeneration()
                                } else if (promptInput.text.trim().length > 0) {
                                    mainWindow.memoryViewOpen = false
                                    primeBridge.sendMessage(promptInput.text)
                                    promptInput.text = ""
                                }
                            }
                        }
                    }
                }
            }
        }

        // ==================== RIGHT VOICE OUTPUT PANEL ====================
        Rectangle {
            id: voicePanel
            visible: mainWindow.voicePanelOpen
            Layout.preferredWidth: 280
            Layout.fillHeight: true
            color: theme.bgSurface

            Rectangle {
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                anchors.left: parent.left
                width: 1
                color: theme.borderSubtle
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 18
                spacing: 16

                // Header
                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        text: "Voice Output"
                        color: theme.textPrimary
                        font.pixelSize: 14
                        font.weight: Font.DemiBold
                        Layout.fillWidth: true
                    }
                    Button {
                        implicitWidth: 26
                        implicitHeight: 26
                        background: Rectangle {
                            color: parent.hovered ? theme.bgHover : "transparent"
                            radius: 6
                        }
                        contentItem: Text {
                            text: "×"
                            color: theme.textSecondary
                            font.pixelSize: 15
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                        }
                        onClicked: mainWindow.voicePanelOpen = false
                    }
                }

                // Voice Output ON/OFF
                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        text: "Voice Output"
                        color: theme.textPrimary
                        font.pixelSize: 13
                        font.weight: Font.Medium
                        Layout.fillWidth: true
                    }
                    Switch {
                        checked: primeBridge.ttsEnabled
                        onToggled: primeBridge.setTtsEnabled(checked)
                    }
                }

                // English Indicator
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    Text {
                        text: "Language"
                        color: theme.textSecondary
                        font.pixelSize: 11
                        font.weight: Font.Medium
                    }
                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: 36
                        radius: 10
                        color: theme.bgSurfaceMuted
                        border.color: theme.borderSubtle
                        border.width: 1

                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.leftMargin: 12
                            text: "English (Local Only)"
                            color: theme.textPrimary
                            font.pixelSize: 12
                            font.weight: Font.Medium
                        }
                    }
                }

                // TTS Model selector
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    Text {
                        text: "TTS Model"
                        color: theme.textSecondary
                        font.pixelSize: 11
                        font.weight: Font.Medium
                    }
                    ComboBox {
                        id: ttsEngineCombo
                        Layout.fillWidth: true
                        implicitHeight: 36
                        model: primeBridge.availableTtsEngines
                        textRole: "display"

                        function syncEngine() {
                            var items = primeBridge.availableTtsEngines
                            for (var i = 0; i < items.length; i++) {
                                if (items[i].id === primeBridge.ttsEngine) {
                                    currentIndex = i
                                    return
                                }
                            }
                        }

                        Component.onCompleted: syncEngine()
                        Connections {
                            target: primeBridge
                            function onSettingsChanged() { ttsEngineCombo.syncEngine() }
                        }

                        onActivated: function(idx) {
                            var items = primeBridge.availableTtsEngines
                            if (idx >= 0 && idx < items.length && items[idx].available) {
                                primeBridge.setTtsEngine(items[idx].id)
                            } else {
                                syncEngine()
                            }
                        }

                        background: Rectangle {
                            color: theme.bgSurfaceMuted
                            radius: 10
                            border.color: theme.borderSubtle
                            border.width: 1
                        }
                        contentItem: Text {
                            leftPadding: 12
                            rightPadding: 24
                            text: ttsEngineCombo.displayText
                            color: theme.textPrimary
                            font.pixelSize: 12
                            elide: Text.ElideRight
                            verticalAlignment: Text.AlignVCenter
                        }
                        delegate: ItemDelegate {
                            required property var modelData
                            required property int index
                            width: ttsEngineCombo.width
                            height: 34
                            enabled: modelData.available
                            highlighted: ttsEngineCombo.highlightedIndex === index
                            background: Rectangle {
                                color: highlighted ? theme.accentSoft : theme.bgSurface
                            }
                            contentItem: Text {
                                text: modelData.display
                                color: modelData.available ? theme.textPrimary : theme.textMuted
                                font.pixelSize: 12
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                    }
                }

                // Gender Segmented Control (Male / Female)
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    Text {
                        text: "Gender"
                        color: theme.textSecondary
                        font.pixelSize: 11
                        font.weight: Font.Medium
                    }
                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: 38
                        radius: 10
                        color: theme.bgSurfaceMuted
                        border.color: theme.borderSubtle
                        border.width: 1

                        RowLayout {
                            anchors.fill: parent
                            anchors.margins: 3
                            spacing: 4

                            Repeater {
                                model: [
                                    { label: "Male", value: "male" },
                                    { label: "Female", value: "female" }
                                ]
                                delegate: Button {
                                    required property var modelData
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    background: Rectangle {
                                        color: primeBridge.ttsGender === modelData.value
                                            ? theme.accent
                                            : "transparent"
                                        radius: 8
                                    }
                                    contentItem: Text {
                                        text: modelData.label
                                        color: primeBridge.ttsGender === modelData.value
                                            ? theme.accentText
                                            : theme.textSecondary
                                        font.pixelSize: 12
                                        font.weight: Font.DemiBold
                                        horizontalAlignment: Text.AlignHCenter
                                        verticalAlignment: Text.AlignVCenter
                                    }
                                    onClicked: primeBridge.setTtsGender(modelData.value)
                                }
                            }
                        }
                    }
                }

                // Voice selector
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    Text {
                        text: "Voice"
                        color: theme.textSecondary
                        font.pixelSize: 11
                        font.weight: Font.Medium
                    }
                    ComboBox {
                        id: voiceCombo
                        Layout.fillWidth: true
                        implicitHeight: 36
                        model: primeBridge.availableVoices
                        textRole: "display"

                        function syncVoice() {
                            var items = primeBridge.availableVoices
                            for (var i = 0; i < items.length; i++) {
                                if (items[i].id === primeBridge.ttsVoice) {
                                    currentIndex = i
                                    return
                                }
                            }
                            if (items.length > 0) currentIndex = 0
                        }

                        Component.onCompleted: syncVoice()
                        Connections {
                            target: primeBridge
                            function onSettingsChanged() { voiceCombo.syncVoice() }
                        }

                        onActivated: function(idx) {
                            var items = primeBridge.availableVoices
                            if (idx >= 0 && idx < items.length) {
                                primeBridge.setTtsVoice(items[idx].id)
                            }
                        }

                        background: Rectangle {
                            color: theme.bgSurfaceMuted
                            radius: 10
                            border.color: theme.borderSubtle
                            border.width: 1
                        }
                        contentItem: Text {
                            leftPadding: 12
                            rightPadding: 24
                            text: voiceCombo.displayText
                            color: theme.textPrimary
                            font.pixelSize: 12
                            elide: Text.ElideRight
                            verticalAlignment: Text.AlignVCenter
                        }
                        delegate: ItemDelegate {
                            required property var modelData
                            required property int index
                            width: voiceCombo.width
                            height: 34
                            highlighted: voiceCombo.highlightedIndex === index
                            background: Rectangle {
                                color: highlighted ? theme.accentSoft : theme.bgSurface
                            }
                            contentItem: Text {
                                text: modelData.display
                                color: theme.textPrimary
                                font.pixelSize: 12
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                    }
                }

                // Preview & Stop Speaking buttons
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Button {
                        Layout.fillWidth: true
                        implicitHeight: 34
                        enabled: primeBridge.ttsEnabled
                        background: Rectangle {
                            color: parent.enabled
                                ? (parent.hovered ? "#E2DEFF" : theme.accentSoft)
                                : theme.bgSurfaceMuted
                            radius: 9
                        }
                        contentItem: Text {
                            text: "Preview Voice"
                            color: parent.enabled ? theme.accent : theme.textMuted
                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                        }
                        onClicked: primeBridge.previewVoice()
                    }

                    Button {
                        implicitWidth: 68
                        implicitHeight: 34
                        enabled: primeBridge.isSpeaking
                        background: Rectangle {
                            color: parent.enabled ? theme.dangerSoft : theme.bgSurfaceMuted
                            radius: 9
                            border.color: parent.enabled ? theme.danger : theme.borderSubtle
                            border.width: 1
                        }
                        contentItem: Text {
                            text: "Stop"
                            color: parent.enabled ? theme.danger : theme.textMuted
                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                        }
                        onClicked: primeBridge.stopSpeaking()
                    }
                }

                // Speed Slider
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "Speed"; color: theme.textSecondary; font.pixelSize: 11; font.weight: Font.Medium; Layout.fillWidth: true }
                        Text { text: primeBridge.ttsSpeed.toFixed(1) + "x"; color: theme.textPrimary; font.pixelSize: 11; font.weight: Font.DemiBold }
                    }
                    Slider {
                        Layout.fillWidth: true
                        from: 0.6
                        to: 1.6
                        stepSize: 0.1
                        value: primeBridge.ttsSpeed
                        onMoved: primeBridge.setTtsSpeed(value)
                    }
                }

                // Volume Slider
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "Volume"; color: theme.textSecondary; font.pixelSize: 11; font.weight: Font.Medium; Layout.fillWidth: true }
                        Text { text: Math.round(primeBridge.ttsVolume * 100) + "%"; color: theme.textPrimary; font.pixelSize: 11; font.weight: Font.DemiBold }
                    }
                    Slider {
                        Layout.fillWidth: true
                        from: 0.0
                        to: 1.0
                        stepSize: 0.05
                        value: primeBridge.ttsVolume
                        onMoved: primeBridge.setTtsVolume(value)
                    }
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: theme.borderSubtle }

                // Auto-Speak Responses (OFF by default)
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Text {
                            text: "Speak Responses"
                            color: theme.textPrimary
                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                        }
                        Text {
                            text: "Auto-speak AI responses"
                            color: theme.textSecondary
                            font.pixelSize: 10
                        }
                    }
                    Switch {
                        checked: primeBridge.ttsAutoSpeak
                        onToggled: primeBridge.setTtsAutoSpeak(checked)
                    }
                }

                Item { Layout.fillHeight: true }
            }
        }
    }
}
