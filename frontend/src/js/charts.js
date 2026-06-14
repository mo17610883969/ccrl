import Chart from 'chart.js/auto';
import {SankeyController, Flow} from 'chartjs-chart-sankey';

Chart.register(SankeyController, Flow);
window.Chart = Chart;

// ---------------------------------------------------------------------------
// Theme-adaptive coloring
//
// DaisyUI switches themes by mutating <html data-theme="...">. Chart.js charts
// that don't set their own axis/text/grid colors fall back to Chart.defaults,
// which are tuned for a light background and become invisible on the dark
// theme. We read the active theme's CSS variables and push them into
// Chart.defaults so every chart — including ones HTMX creates later — inherits
// theme-aware colors, then re-theme any already-live charts on each switch.
// ---------------------------------------------------------------------------

// Resolve any CSS color (including oklch, which DaisyUI uses) to an rgba()
// string Chart.js can parse. Reuses the canvas-based helper from _utils.js,
// which is loaded after this module, so we look it up lazily.
function toRgba(color) {
    if (!color) return null;
    if (typeof window.convertColorToRgba === 'function') {
        return window.convertColorToRgba(color);
    }
    return color;
}

// Same color with a specific alpha applied (used for grid/border lines).
function withAlpha(color, alpha) {
    const rgba = toRgba(color);
    if (!rgba) return null;
    const match = rgba.match(/rgba?\(([^)]+)\)/i);
    if (!match) return rgba;
    const [r, g, b] = match[1].split(',').map((part) => part.trim());
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

// Read the active DaisyUI palette from <html data-theme>.
function readThemePalette() {
    const styles = getComputedStyle(document.documentElement);
    const baseContent = styles.getPropertyValue('--color-base-content').trim();
    // Empty until the theme stylesheet is applied; bail and retry later.
    if (!baseContent) return null;

    return {
        text: toRgba(baseContent),
        grid: withAlpha(baseContent, 0.1),
        border: withAlpha(baseContent, 0.2),
        success: toRgba(styles.getPropertyValue('--color-success').trim()),
        error: toRgba(styles.getPropertyValue('--color-error').trim()),
        primary: toRgba(styles.getPropertyValue('--color-primary').trim()),
    };
}

// Push the palette into Chart.js global defaults. We deliberately leave the
// global `borderColor` (used for dataset element borders) alone and only touch
// scale/text colors, so chart data colors are never overridden.
function applyThemeDefaults(palette) {
    Chart.defaults.color = palette.text;

    Chart.defaults.scale.grid.color = palette.grid;
    Chart.defaults.scale.ticks.color = palette.text;
    if (Chart.defaults.scale.border) Chart.defaults.scale.border.color = palette.border;
    if (Chart.defaults.scale.title) Chart.defaults.scale.title.color = palette.text;

    Chart.defaults.plugins.legend.labels.color = palette.text;
    Chart.defaults.plugins.title.color = palette.text;
}

// The Sankey chart bakes its node/label colors at creation time, so changing
// the defaults doesn't reach it. Recompute them from the new palette using the
// same node-id convention the template uses.
function applySankeyTheme(chart, palette) {
    const dataset = chart.data && chart.data.datasets && chart.data.datasets[0];
    if (!dataset) return;

    const nodeColor = (id) => {
        if (typeof id === 'string') {
            if (id.startsWith('income_')) return palette.success;
            if (id.startsWith('expense_')) return palette.error;
        }
        return palette.primary;
    };
    const colorFrom = (c) => nodeColor(c.dataset.data[c.dataIndex].from);
    const colorTo = (c) => nodeColor(c.dataset.data[c.dataIndex].to);

    dataset.colorFrom = colorFrom;
    dataset.colorTo = colorTo;
    dataset.hoverColorFrom = colorFrom;
    dataset.hoverColorTo = colorTo;
    dataset.color = palette.text;
}

// Re-theme every live chart instance after a theme switch. Charts relying on
// defaults re-resolve their colors on update(); the Sankey needs explicit work.
function refreshExistingCharts(palette) {
    Object.values(Chart.instances || {}).forEach((chart) => {
        if (!chart || !chart.ctx) return;
        try {
            if (chart.config && chart.config.type === 'sankey') {
                applySankeyTheme(chart, palette);
            }
            chart.update('none');
        } catch (e) {
            // Chart may be mid-teardown during an HTMX swap; safe to skip.
        }
    });
}

function syncChartsWithTheme() {
    const palette = readThemePalette();
    if (!palette) return;
    applyThemeDefaults(palette);
    refreshExistingCharts(palette);
}

// Apply once now (best effort) and again once the DOM/styles are ready, so the
// first server-rendered charts are themed before they're drawn.
syncChartsWithTheme();
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', syncChartsWithTheme, {once: true});
}

// Re-theme whenever DaisyUI flips <html data-theme="...">.
new MutationObserver(syncChartsWithTheme).observe(document.documentElement, {
    attributes: true,
    attributeFilter: ['data-theme'],
});

// Exposed so a template can force a refresh if it ever needs to.
window.syncChartsWithTheme = syncChartsWithTheme;
