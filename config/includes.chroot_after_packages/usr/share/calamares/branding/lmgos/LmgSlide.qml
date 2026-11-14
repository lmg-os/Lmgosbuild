import QtQuick 2.0
import calamares.slideshow 1.0

// One slide of the LMG OS slideshow: a dark gradient, a soft neon glow, a big title and a line of text.
// Everything fades and glides in when the slide becomes visible.
Slide {
    id: slide
    property string title: ""
    property string text: ""
    property string tag: ""
    property color accent: "#00d0ff"
    property real shown: visible ? 1 : 0
    Behavior on shown { NumberAnimation { duration: 700; easing.type: Easing.OutCubic } }

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#0a1a3a" }
            GradientStop { position: 1.0; color: "#050914" }
        }
    }
    Rectangle {                       // glow
        width: 420; height: 420; radius: 210; color: slide.accent
        opacity: 0.10 * slide.shown
        x: parent.width * 0.5 - 210 + (1 - slide.shown) * 80; y: 20
    }
    Rectangle {                       // thin ring
        width: 300; height: 300; radius: 150; color: "transparent"; border.color: slide.accent; border.width: 2
        opacity: 0.35 * slide.shown
        x: parent.width * 0.5 - 150; y: 80 - (1 - slide.shown) * 30
    }
    Image {
        source: "lmg-logo.png"; width: 120; height: 120; fillMode: Image.PreserveAspectFit
        x: parent.width * 0.5 - 60; y: 170
        opacity: slide.shown
    }
    Text {
        text: slide.tag; color: slide.accent; font.pixelSize: 14; font.letterSpacing: 4; font.bold: true
        anchors.horizontalCenter: parent.horizontalCenter; y: 322; opacity: slide.shown
    }
    Text {
        text: slide.title; color: "#ffffff"; font.pixelSize: 36; font.bold: true
        anchors.horizontalCenter: parent.horizontalCenter; y: 350 + (1 - slide.shown) * 24; opacity: slide.shown
    }
    Text {
        text: slide.text; color: "#b9d2f5"; font.pixelSize: 17; width: parent.width - 180; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
        anchors.horizontalCenter: parent.horizontalCenter; y: 408 + (1 - slide.shown) * 24; opacity: slide.shown
    }
}
