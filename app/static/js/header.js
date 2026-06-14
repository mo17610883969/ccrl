document.addEventListener("DOMContentLoaded", () => {
    const advSearchToggle = document.getElementById("adv-search-toggle");
    const advSearchDiv = document.getElementById("adv-search-div");
    const searchBar = document.getElementById("search-bar");
    const countrySelect = document.getElementById("result-country");
    const timePeriodSelect = document.getElementById("result-time-period");
    const arrowKeys = [37, 38, 39, 40];
    let searchValue = searchBar.value;

    // ── Copy search link button ──
    const copyLinkBtn = document.getElementById("copy-link-btn");
    const copyToast = document.getElementById("copy-toast");
    let toastTimer = null;

    function showToast(message) {
        if (!copyToast) return;
        copyToast.textContent = message || "Copied!";
        copyToast.classList.add("show");
        if (toastTimer) clearTimeout(toastTimer);
        toastTimer = setTimeout(() => {
            copyToast.classList.remove("show");
        }, 1500);
    }

    function fallbackCopy(text) {
        const textarea = document.createElement("textarea");
        textarea.value = text;
        // Prevent scrolling to bottom
        textarea.style.position = "fixed";
        textarea.style.left = "-9999px";
        textarea.style.top = "-9999px";
        textarea.style.opacity = "0";
        document.body.appendChild(textarea);
        textarea.focus();
        textarea.select();
        try {
            document.execCommand("copy");
            showToast("Copied!");
        } catch (err) {
            showToast("Copy failed");
        }
        document.body.removeChild(textarea);
    }

    function copyCurrentUrl() {
        const url = window.location.href;
        // Modern Clipboard API (requires HTTPS + user gesture in most browsers)
        if (navigator.clipboard && window.isSecureContext) {
            navigator.clipboard.writeText(url).then(
                () => showToast("Copied!"),
                () => fallbackCopy(url)
            );
        } else {
            // Fallback for HTTP or older browsers
            fallbackCopy(url);
        }
    }

    if (copyLinkBtn) {
        copyLinkBtn.addEventListener("click", copyCurrentUrl);
    }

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
