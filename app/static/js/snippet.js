// Collapse long result snippets on small screens and add a toggle to expand
// or collapse them. This only affects mobile-width viewports (<= 768px); the
// desktop layout is left unchanged.
(function () {
    // Let CSS know JavaScript is available so the snippet clamp can apply.
    // Without this, snippets are never clamped, keeping the full summary
    // visible for users with JavaScript disabled.
    document.documentElement.classList.add("whoogle-js");

    const MOBILE_QUERY = "(max-width: 768px)";
    const EXPANDED_CLASS = "is-expanded";
    const TOGGLE_CLASS = "whoogle-snippet-toggle";
    const LABEL_EXPAND = "展开";
    const LABEL_COLLAPSE = "收起";

    const isMobile = () => window.matchMedia(MOBILE_QUERY).matches;

    // Whether the snippet is currently taller than its clamped height. Only
    // meaningful while collapsed (clamped); when expanded we keep the toggle
    // visible regardless.
    const isClipped = snippet => snippet.scrollHeight - snippet.clientHeight > 1;

    const setLabel = (toggle, expanded) => {
        toggle.textContent = expanded ? LABEL_COLLAPSE : LABEL_EXPAND;
        toggle.setAttribute("aria-expanded", expanded ? "true" : "false");
        toggle.setAttribute(
            "aria-label", expanded ? "收起摘要" : "展开摘要");
    };

    const createToggle = snippet => {
        const toggle = document.createElement("span");
        toggle.className = TOGGLE_CLASS;
        toggle.setAttribute("role", "button");
        toggle.setAttribute("tabindex", "0");
        setLabel(toggle, snippet.classList.contains(EXPANDED_CLASS));

        const toggleSnippet = event => {
            // Never let the toggle trigger the surrounding result link.
            event.preventDefault();
            event.stopPropagation();
            const expanded = snippet.classList.toggle(EXPANDED_CLASS);
            setLabel(toggle, expanded);
        };

        toggle.addEventListener("click", toggleSnippet);
        toggle.addEventListener("keydown", event => {
            if (event.key === "Enter" || event.key === " " ||
                event.keyCode === 13 || event.keyCode === 32) {
                toggleSnippet(event);
            }
        });

        // Place the toggle right after the summary so it sits beside it.
        snippet.insertAdjacentElement("afterend", toggle);
        return toggle;
    };

    const getToggle = snippet => {
        const next = snippet.nextElementSibling;
        if (next && next.classList && next.classList.contains(TOGGLE_CLASS)) {
            return next;
        }
        return createToggle(snippet);
    };

    const refresh = () => {
        const snippets = document.querySelectorAll(".whoogle-snippet");
        const mobile = isMobile();

        snippets.forEach(snippet => {
            const toggle = getToggle(snippet);

            if (!mobile) {
                // Restore the original (desktop) appearance.
                snippet.classList.remove(EXPANDED_CLASS);
                setLabel(toggle, false);
                toggle.hidden = true;
                return;
            }

            // On mobile, only surface the toggle when the summary is actually
            // clipped, or when the user has already expanded it.
            const expanded = snippet.classList.contains(EXPANDED_CLASS);
            toggle.hidden = !(expanded || isClipped(snippet));
        });
    };

    const debounce = (fn, wait) => {
        let timer;
        return () => {
            clearTimeout(timer);
            timer = setTimeout(fn, wait);
        };
    };

    document.addEventListener("DOMContentLoaded", () => {
        if (!document.querySelector(".whoogle-snippet")) {
            return;
        }

        refresh();

        const mq = window.matchMedia(MOBILE_QUERY);
        if (mq.addEventListener) {
            mq.addEventListener("change", refresh);
        } else if (mq.addListener) {
            // Safari < 14
            mq.addListener(refresh);
        }
        window.addEventListener("resize", debounce(refresh, 150));
        window.addEventListener("orientationchange", refresh);
    });
}());
