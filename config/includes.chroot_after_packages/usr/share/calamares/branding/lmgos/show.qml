import QtQuick 2.0
import calamares.slideshow 1.0

Presentation {
    id: presentation

    Timer {
        interval: 6500
        running: true
        repeat: true
        onTriggered: presentation.goToNextSlide()
    }

    LmgSlide { tag: "WELCOME"; title: "Welcome to LMG OS 2.0"; text: "Logic Mind Grid. Light, secure and yours. Built by Minesword Team." }
    LmgSlide { tag: "LIGHT"; accent: "#34e0a1"; title: "Light and fast"; text: "A tuned XFCE desktop that idles well under 1 GB of RAM. Turn on Light mode in Settings to switch effects off completely." }
    LmgSlide { tag: "SECURE"; accent: "#ff8a5b"; title: "Secure by default"; text: "Firewall on, AppArmor enabled and Ultimate Security one key away: press Alt+F3. Full disk encryption is available in the installer." }
    LmgSlide { tag: "YOUR APPS"; accent: "#b58cff"; title: "Runs your apps"; text: "Linux apps natively and Windows apps through Wine and Bottles. Install more from the LMG Store." }
    LmgSlide { tag: "SAFE UPDATES"; accent: "#00d0ff"; title: "Updates that cannot surprise you"; text: "LMG Update downloads first, installs only when you say so, and keeps a way back if something goes wrong." }
    LmgSlide { tag: "ALMOST THERE"; accent: "#ffd45b"; title: "Almost there"; text: "When the installer finishes it restarts the computer. Remove the USB drive when the screen goes dark." }

    function onActivate() { }
    function onLeave() { }
}
