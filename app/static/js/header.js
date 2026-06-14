document.addEventListener("DOMContentLoaded", () => {
    const advSearchToggle = document.getElementById("adv-search-toggle");
    const advSearchDiv = document.getElementById("adv-search-div");
    const searchBar = document.getElementById("search-bar");
    const countrySelect = document.getElementById("result-country");
    const timePeriodSelect = document.getElementById("result-time-period");
    const arrowKeys = [37, 38, 39, 40];
    let searchValue = searchBar.value;

    countrySelect.onchange = () => {
        let str = window.location.href;
        n = str.lastIndexOf("/search");
        if (n > 0) {
            str = str.substring(0, n) + `/search?q=${searchBar.value}`;
            str = tackOnParams(str);
            window.location.href = str;
        }
    }

    timePeriodSelect.onchange = () => {
        let str = window.location.href;
        n = str.lastIndexOf("/search");
        if (n > 0) {
            str = str.substring(0, n) + `/search?q=${searchBar.value}`;
            str = tackOnParams(str);
            window.location.href = str;
        }
    }

    function tackOnParams(str) {
        if (timePeriodSelect.value != "") {
            str = str + `&tbs=${timePeriodSelect.value}`;
        }
        if (countrySelect.value != "") {
            str = str + `&country=${countrySelect.value}`;
        }
        return str;
    }

    const toggleAdvancedSearch = on => {
        if (on) {
            advSearchDiv.style.maxHeight = "70px";
        } else {
            advSearchDiv.style.maxHeight = "0px";
        }
        localStorage.advSearchToggled = on;
    }

    try {
        toggleAdvancedSearch(JSON.parse(localStorage.advSearchToggled));
    } catch (error) {
        console.warn("Did not recover advanced search toggle state");
    }

    advSearchToggle.onclick = () => {
        toggleAdvancedSearch(advSearchToggle.checked);
    }

    searchBar.addEventListener("keyup", function(event) {
        if (event.keyCode === 13) {
            document.getElementById("search-form").submit();
        } else if (searchBar.value !== searchValue && !arrowKeys.includes(event.keyCode)) {
            searchValue = searchBar.value;
            handleUserInput();
        }
    });
});

document.addEventListener("DOMContentLoaded", () => {
    const copyLinkBtn = document.getElementById("copy-link-btn");
    if (!copyLinkBtn) {
        return;
    }

    let toastTimeout = null;

    const showToast = (message) => {
        let toast = document.getElementById("copy-link-toast");
        if (!toast) {
            toast = document.createElement("div");
            toast.id = "copy-link-toast";
            toast.className = "copy-toast";
            toast.setAttribute("role", "status");
            toast.setAttribute("aria-live", "polite");
            document.body.appendChild(toast);
        }

        toast.textContent = message;

        // Position the toast just below the button, clamped to the viewport
        const rect = copyLinkBtn.getBoundingClientRect();
        const toastWidth = toast.offsetWidth;
        let left = rect.left + (rect.width / 2) - (toastWidth / 2);
        left = Math.max(8, Math.min(left, window.innerWidth - toastWidth - 8));
        toast.style.left = `${left}px`;
        toast.style.top = `${rect.bottom + 8}px`;

        requestAnimationFrame(() => toast.classList.add("visible"));

        if (toastTimeout) {
            clearTimeout(toastTimeout);
        }
        toastTimeout = setTimeout(() => {
            toast.classList.remove("visible");
        }, 1600);
    };

    // Fallback for insecure (HTTP) contexts and browsers that lack the
    // async Clipboard API.
    const legacyCopy = (text) => {
        const textarea = document.createElement("textarea");
        textarea.value = text;
        textarea.setAttribute("readonly", "");
        textarea.style.position = "fixed";
        textarea.style.top = "-9999px";
        textarea.style.left = "-9999px";
        document.body.appendChild(textarea);

        const selection = document.getSelection();
        const previousRange = selection && selection.rangeCount > 0
            ? selection.getRangeAt(0)
            : null;

        textarea.select();
        textarea.setSelectionRange(0, textarea.value.length);

        let succeeded = false;
        try {
            succeeded = document.execCommand("copy");
        } catch (err) {
            succeeded = false;
        }

        document.body.removeChild(textarea);

        // Restore any text selection the user had before copying
        if (previousRange && selection) {
            selection.removeAllRanges();
            selection.addRange(previousRange);
        }

        return succeeded;
    };

    const copyCurrentLink = () => {
        const url = window.location.href;
        const copiedText = copyLinkBtn.dataset.copiedText || "Copied";
        const failedText = copyLinkBtn.dataset.failedText || "Copy failed";

        if (navigator.clipboard && window.isSecureContext) {
            navigator.clipboard.writeText(url)
                .then(() => showToast(copiedText))
                .catch(() => showToast(legacyCopy(url) ? copiedText : failedText));
        } else {
            showToast(legacyCopy(url) ? copiedText : failedText);
        }
    };

    copyLinkBtn.addEventListener("click", copyCurrentLink);
});
