// SPDX-License-Identifier: AGPL-3.0-only
(() => {
    // Change only what you need. Empty URLs preserve original links.
    const options = {
        germanText: false,
        hideHelp: false,
        terms: "",
        privacy: "",
        bluesky: "",
        github: ""
    };
    const translations = {
        "Welcome back": "Willkommen zurück",
        "Log in to pick up right where you left off.": "Melde dich an, um dort weiterzumachen, wo du aufgehört hast.",
        "New to Stoat?": "Neu bei uns?",
        "Create account": "Konto erstellen",
        "Forgot password?": "Passwort vergessen?",
        "Log in": "Anmelden",
        "Help": "Hilfe",
        "Privatsphäre": "Datenschutz",
        "Bestätigung erneut abschicken": "Bestätigung erneut senden",
        "Join Stoat": "Konto erstellen",
        "We'll email you a secure link to choose a new password.": "Du erhältst per E-Mail einen Link zum Zurücksetzen deines Passworts.",
        "Set up your account and make yourself at home.": "Richte dein Konto ein und mach es dir gemütlich.",
        "Enter your email and we'll send you a new link.": "Gib deine E-Mail-Adresse ein und wir senden dir einen neuen Link.",
        "Enter your email and we'll send you a fresh link.": "Gib deine E-Mail-Adresse ein und wir senden dir einen neuen Link.",
        "Do you already have an account?": "Du hast bereits ein Konto?",
        "Already have an account?": "Du hast bereits ein Konto?"
    };
    function customize() {
        if (!document.querySelector(".bAVtRN")) return;
        const root = document.getElementById("root");
        if (!root) return;
        if (options.germanText) {
            const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
            while (walker.nextNode()) {
                const node = walker.currentNode;
                const text = node.nodeValue.trim();
                if (Object.hasOwn(translations, text)) {
                    node.nodeValue = translations[text];
                }
            }
        }
        root.querySelectorAll("a[href]").forEach(link => {
            if (options.hideHelp && ["Help", "Hilfe"].includes(link.textContent.trim())) {
                link.style.display = "none";
                return;
            }
            const href = link.getAttribute("href") || "";
            let url;
            try { url = new URL(link.href); } catch { return; }
            let target = "";
            if (url.href === "https://stoat.chat/terms") target = options.terms;
            else if (url.href === "https://stoat.chat/privacy") target = options.privacy;
            else if (url.hostname === "bsky.app") target = options.bluesky;
            else if (url.hostname === "github.com") target = options.github;
            if (target && href !== target && /^https:\/\//i.test(target)) {
                link.setAttribute("href", target);
            }
        });
    }
    const observer = new MutationObserver(customize);
    observer.observe(document.body, {
        childList: true, subtree: true, attributes: true, attributeFilter: ["href"]
    });
    customize();
})();
