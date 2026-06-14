import Chart from 'chart.js/auto';
import {SankeyController, Flow} from 'chartjs-chart-sankey';

Chart.register(SankeyController, Flow);
window.Chart = Chart;

// ============================================================
// Theme-aware chart system
// ============================================================
// Keeps every Chart.js instance in sync with the active DaisyUI
// theme (set via <html data-theme="…">).  A Chart.js plugin
// resolves CSS custom-property colour strings (e.g.
// 'var(--color-error)') at draw-time so that a single
// chart.update() after a theme switch is enough to repaint.
// ============================================================

/**
 * Resolve a CSS custom-property name (or any CSS colour string)
 * to a browser-computed rgba(…) string.
 *
 * @param {string} cssVar  e.g. '--color-error' or 'var(--color-error)'
 * @returns {string} computed colour, e.g. 'rgba(180, 64, 65, 1)'
 */
window.themeColor = function themeColor(cssVar) {
    if (!cssVar) return 'rgba(0,0,0,0.1)';
    const prop = cssVar.startsWith('--') ? cssVar : null;
    const raw = prop
        ? getComputedStyle(document.documentElement).getPropertyValue(prop).trim()
        : cssVar;
    if (!raw) return cssVar;

    const c = document.createElement('canvas');
    c.width = c.height = 1;
    const ctx = c.getContext('2d');
    ctx.fillStyle = raw;
    ctx.fillRect(0, 0, 1, 1);
    const d = ctx.getImageData(0, 0, 1, 1).data;
    return `rgba(${d[0]}, ${d[1]}, ${d[2]}, ${(d[3] / 255).toFixed(3)})`;
};

/**
 * Like themeColor() but with an explicit alpha multiplier.
 *
 * @param {string} cssVar  e.g. '--color-success'
 * @param {number} alpha   0–1
 * @returns {string} e.g. 'rgba(75, 143, 69, 0.5)'
 */
window.themeColorAlpha = function themeColorAlpha(cssVar, alpha) {
    const rgba = themeColor(cssVar);
    const m = rgba.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/);
    if (!m) return rgba;
    return `rgba(${m[1]}, ${m[2]}, ${m[3]}, ${alpha})`;
};

// ------------------------------------------------------------------
// Chart.js plugin – resolves theme colours on every draw pass
// ------------------------------------------------------------------

/** CSS-var string used for all text / grid / axis colours. */
const CONTENT_VAR = 'var(--color-base-content)';

const _chartThemePlugin = {
    id: 'wygiwyhTheme',

    /**
     * Walk into `obj` and resolve any string that starts with
     * 'var(' or '--' into a computed rgba colour.
     */
    _resolveColorProps(obj) {
        if (!obj || typeof obj !== 'object') return;
        for (const key of Object.keys(obj)) {
            const val = obj[key];
            if (typeof val === 'string' && (val.startsWith('var(') || val.startsWith('--'))) {
                obj[key] = window.themeColor(val);
            } else if (Array.isArray(val)) {
                obj[key] = val.map(v =>
                    (typeof v === 'string' && (v.startsWith('var(') || v.startsWith('--')))
                        ? window.themeColor(v)
                        : v
                );
            } else if (val && typeof val === 'object' && !(val instanceof CanvasGradient) && !(val instanceof CanvasPattern)) {
                this._resolveColorProps(val);
            }
        }
    },

    /**
     * Safely set a colour on a (possibly-nested) property path,
     * creating intermediate objects only when the parent already exists.
     */
    _setColor(obj, path, color) {
        const parts = path.split('.');
        let cur = obj;
        for (let i = 0; i < parts.length - 1; i++) {
            if (cur[parts[i]] == null) return;          // path doesn't exist — bail
            cur = cur[parts[i]];
        }
        cur[parts[parts.length - 1]] = color;
    },

    beforeDraw(chart) {
        const opts = chart.options;
        const resolved = window.themeColor('--color-base-content');

        // ── Scale (axis) colours ──────────────────────────────
        // Modify BOTH chart.options.scales (for chart.update()
        // re-processing) and the live Scale instance options
        // (for the current draw pass).
        if (opts.scales) {
            for (const [name, scaleOpts] of Object.entries(opts.scales)) {
                // raw options (used by chart.update / buildOrUpdateScales)
                this._setColor(scaleOpts, 'grid.color', CONTENT_VAR);
                this._setColor(scaleOpts, 'ticks.color', CONTENT_VAR);
                this._setColor(scaleOpts, 'title.color', CONTENT_VAR);
                this._setColor(scaleOpts, 'border.color', CONTENT_VAR);

                // live Scale instance (already built)
                const scale = chart.scales?.[name];
                if (scale?.options) {
                    this._setColor(scale.options, 'grid.color', resolved);
                    this._setColor(scale.options, 'ticks.color', resolved);
                    this._setColor(scale.options, 'title.color', resolved);
                    this._setColor(scale.options, 'border.color', resolved);
                }
            }
        }

        // ── Legend label colour ───────────────────────────────
        if (opts.plugins?.legend?.labels) {
            opts.plugins.legend.labels.color = CONTENT_VAR;
        }
        if (chart.legend?.options?.labels) {
            chart.legend.options.labels.color = resolved;
        }

        // ── Title colour ─────────────────────────────────────
        if (opts.plugins?.title) {
            opts.plugins.title.color = CONTENT_VAR;
        }
        if (chart.titleBlock?.options) {
            chart.titleBlock.options.color = resolved;
        }

        // ── Dataset colour properties ────────────────────────
        for (const ds of chart.data.datasets) {
            // Resolve any CSS-var strings the template set explicitly
            for (const prop of ['backgroundColor', 'borderColor', 'pointBackgroundColor',
                                'pointBorderColor', 'pointHoverBackgroundColor',
                                'pointHoverBorderColor', 'hoverBackgroundColor',
                                'hoverBorderColor', 'color']) {
                const val = ds[prop];
                if (typeof val === 'string' && (val.startsWith('var(') || val.startsWith('--'))) {
                    ds[prop] = window.themeColor(val);
                } else if (Array.isArray(val)) {
                    ds[prop] = val.map(v =>
                        (typeof v === 'string' && (v.startsWith('var(') || v.startsWith('--')))
                            ? window.themeColor(v)
                            : v
                    );
                }
            }
            // Recurse into nested objects (e.g. segment.borderColor config)
            this._resolveColorProps(ds);
        }
    }
};

Chart.register(_chartThemePlugin);

// ------------------------------------------------------------------
// Detect DaisyUI theme changes and repaint every living chart
// ------------------------------------------------------------------
function _getActiveChartInstances() {
    const instances = [];
    const canvases = document.querySelectorAll('canvas');
    canvases.forEach(canvas => {
        const inst = Chart.getChart(canvas);
        if (inst) instances.push(inst);
    });
    return instances;
}

const observer = new MutationObserver(mutations => {
    for (const m of mutations) {
        if (m.attributeName === 'data-theme') {
            _getActiveChartInstances().forEach(chart => chart.update());
        }
    }
});
observer.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ['data-theme']
});
