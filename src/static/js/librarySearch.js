// Navbar quick-search over the current user's own tracked library.
// The matching endpoint only ever returns items owned by the requesting user,
// so this component never exposes other users' libraries.
document.addEventListener("alpine:init", () => {
  Alpine.data("librarySearch", (endpoint) => ({
    endpoint,
    query: "",
    open: false,
    loading: false,
    // Becomes true only after a request resolves, so the "no matches" message
    // is never shown before the user has actually searched.
    searched: false,
    groups: [],
    // Monotonic token used to ignore out-of-order responses: a slow earlier
    // request must never overwrite the results of a newer keystroke.
    requestId: 0,

    search() {
      const query = this.query.trim();

      // Empty (or whitespace-only) input issues no request and clears the menu.
      if (!query) {
        this.requestId += 1;
        this.groups = [];
        this.searched = false;
        this.loading = false;
        this.open = false;
        return;
      }

      const currentRequest = (this.requestId += 1);
      this.loading = true;
      this.open = true;

      fetch(`${this.endpoint}?q=${encodeURIComponent(query)}`, {
        headers: { "X-Requested-With": "XMLHttpRequest" },
      })
        .then((response) => (response.ok ? response.json() : { results: [] }))
        .then((data) => {
          // A newer keystroke already fired; drop this stale response.
          if (currentRequest !== this.requestId) {
            return;
          }
          this.groups = this.groupResults(data.results || []);
          this.searched = true;
          this.loading = false;
        })
        .catch(() => {
          if (currentRequest !== this.requestId) {
            return;
          }
          this.groups = [];
          this.searched = true;
          this.loading = false;
        });
    },

    // Group the flat result list by media type, preserving first-seen order so
    // groups follow the same priority the backend returns them in.
    groupResults(results) {
      const order = [];
      const byType = {};

      for (const result of results) {
        const type = result.media_type;
        if (!byType[type]) {
          byType[type] = [];
          order.push(type);
        }
        byType[type].push({ title: result.title, url: result.url });
      }

      return order.map((type) => {
        const meta = this.lookupType(type);
        return {
          mediaType: type,
          label: meta.label,
          icon: meta.icon,
          items: byType[type],
        };
      });
    },

    // Pull the human label and SVG markup for a media type from the hidden
    // icon map rendered server-side (keeps icon/label logic in one place).
    lookupType(type) {
      const node = this.$refs.iconMap?.querySelector(
        `[data-media-type="${type}"]`,
      );
      if (!node) {
        return { label: type, icon: "" };
      }
      return {
        label: node.getAttribute("data-label") || type,
        icon: node.innerHTML.trim(),
      };
    },
  }));
});
