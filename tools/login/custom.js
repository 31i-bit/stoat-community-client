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
    // Optional home page settings. Leave title or a tile URL blank to keep the original.
    // For each replacement tile, set an HTTPS URL, a short label and a description.
    const home = {
        title: "",
        donation: { url: "", label: "", description: "" },
        feedback: { url: "", label: "", description: "" }
    };

    function replaceTile(card, option, icon) {
        if (!option.label.trim() || !option.description.trim()) return;
        let url;
        try { url = new URL(option.url); } catch { return; }
        if (url.protocol !== "https:" || url.username || url.password) return;

        // Cloning preserves styling without carrying over the original click handler.
        const link = card.cloneNode(true);
        const glyph = link.querySelector(symbol);
        const content = glyph?.parentElement?.nextElementSibling;
        if (content?.childElementCount !== 2) return;
        link.removeAttribute("onclick");
        link.href = url.href;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.dataset.customHome = "true";
        link.setAttribute("aria-label", option.label);
        glyph.textContent = icon;
        content.firstElementChild.textContent = option.label;
        content.lastElementChild.textContent = option.description;
        card.replaceWith(link);
    }

    const symbol = 'span[class*="material-symbols-"]';
    const homeEnabled = home.title.trim() || home.donation.url || home.feedback.url;
    function customizeHome(root) {
        // The self-hosted wordmark can have no viewBox. Check the four adjacent actions.
        for (const logo of root.querySelectorAll("svg")) {
            const grid = logo.parentElement.nextElementSibling;
            if (!grid || grid.childElementCount !== 2) continue;
            const cards = [...grid.querySelectorAll(":scope > * > a")];
            if (cards.length !== 4) continue;
            const icons = cards.map(card => card.querySelector(symbol)?.textContent.trim());
            if (icons.join("|") !== "add_circle|payments|rate_review|settings") continue;
            replaceTile(cards[1], home.donation, "info");
            replaceTile(cards[2], home.feedback, "open_in_new");
            if (home.title.trim()) {
                const heading = document.createElement("h1");
                heading.textContent = home.title.trim();
                heading.style.cssText = "margin:0;text-align:center;font:800 clamp(1.5rem,5vw,4rem)/1.2 Inter,sans-serif;color:inherit;overflow-wrap:anywhere";
                logo.replaceWith(heading);
            }
            return;
        }
    }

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
    function customize(records) {
        const root = document.getElementById("root");
        if (!root) return;
        if (!document.querySelector(".bAVtRN")) {
            if (homeEnabled && (!records || records.some(record =>
                [...record.addedNodes].some(node => node.nodeType === 1 &&
                    (node.matches("svg, a, " + symbol) || node.querySelector("svg, a " + symbol)))
            ))) {
                customizeHome(root);
            }
            return;
        }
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
        root.querySelectorAll("a[href]:not([data-custom-home])").forEach(link => {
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
