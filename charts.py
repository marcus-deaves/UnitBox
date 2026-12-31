"""Matplotlib chart builders for UnitBox (Qt edition).

Ported from the CustomTkinter GUI's _mpl_* methods: same figures,
same layout numbers, same labels. The only change is plumbing — the
Tk globals (PANEL, TEXT, SECONDARY, FAINT, GRID, the mode accent)
arrive as a `pal` dict so the same code draws in dark or light, and
the figure is handed in by the caller (the Qt canvas owns it).
"""

def chart_value(chart, value):
    """Axis/bar label formatting — the Tk app's _chart_value, verbatim."""
    if chart.get("format") == "time" or chart.get("y_format") == "time":
        seconds = int(round(value))
        if seconds >= 3600:
            return f"{seconds // 3600}:{(seconds % 3600) // 60:02d}:{seconds % 60:02d}"
        return f"{seconds // 60}:{seconds % 60:02d}"
    if chart.get("format") == "money" or chart.get("y_format") == "money":
        if abs(value) >= 1e9:
            return f"£{value / 1e9:,.2f}B"
        if abs(value) >= 1e6:
            return f"£{value / 1e6:,.1f}M"
        if abs(value) >= 10000:
            return f"£{value / 1000:,.1f}k"
        return f"£{value:,.0f}"
    return f"{value:,.0f}{chart.get('unit', '')}"


def _style_ax(ax, pal):
    ax.set_facecolor(pal["PANEL"])
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(colors=pal["SECONDARY"], labelsize=9.5, length=0)


def _color(pal, color):
    return pal["ACCENT"] if color == "accent" else color


def draw_gauge(fig, chart, pal):
    ax = fig.add_axes([0.03, 0.30, 0.94, 0.52])
    ax.set_facecolor(pal["PANEL"])
    ax.axis("off")
    lo, hi = chart["min"], chart["max"]
    start = lo
    for to, color, label in chart["segments"]:
        ax.barh([0], [to - start], left=[start], height=0.52, color=color)
        ax.text(to, -0.52, f"{to:g}", ha="center", va="top",
                color=pal["SECONDARY"], fontsize=9)
        if (to - start) / (hi - lo) > 0.13:
            ax.text((start + to) / 2, -0.85, label, ha="center", va="top",
                    color=pal["SECONDARY"], fontsize=9)
        start = to
    # the marker clamps to the scale, but the label always shows the
    # real value (a BMI of 10 on a 13-42 scale must not read "13.0")
    clamped = min(max(chart["value"], lo), hi)
    ax.plot([clamped], [0], marker="x", color=pal["TEXT"], markersize=15,
            markeredgewidth=3, clip_on=False, zorder=5)
    ax.annotate(f"{chart['value']:.1f}", (clamped, 0.30), ha="center",
                va="bottom", color=pal["TEXT"], fontsize=13, fontweight="bold")
    ax.text(lo, -1.25, "✕ = your result", color=pal["FAINT"], fontsize=8.5)
    ax.set_xlim(lo, hi)
    ax.set_ylim(-1.45, 0.85)


def draw_bars(fig, chart, pal):
    ax = fig.add_axes([0.06, 0.17, 0.91, 0.68])
    _style_ax(ax, pal)
    names = [item[0] for item in chart["items"]]
    values = [item[1] for item in chart["items"]]
    colors = [_color(pal, item[2]) for item in chart["items"]]
    bars = ax.bar(names, values, color=colors, width=0.58)
    ax.bar_label(bars, labels=[chart_value(chart, v) for v in values],
                 color=pal["TEXT"], fontsize=10, fontweight="bold", padding=3)
    ax.grid(axis="y", color=pal["GRID"], linewidth=0.6, alpha=0.55)
    ax.set_axisbelow(True)
    # all-negative or all-zero data must not invert/collapse the axis
    lo = min(0.0, min(values))
    hi = max(0.0, max(values))
    if hi == lo:
        hi = lo + 1
    pad = (hi - lo) * 0.22
    ax.set_ylim(lo - pad if lo < 0 else 0, hi + pad)
    ax.tick_params(axis="x", colors=pal["SECONDARY"], labelsize=9.5)


def draw_resistor(fig, chart, pal):
    """Draw the resistor body with its colour bands."""
    import matplotlib.patches as patches
    ax = fig.add_axes([0.02, 0.05, 0.96, 0.90])
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 3)
    ax.axis("off")
    ax.plot([0, 1.6], [1.5, 1.5], color="#8e8e93", lw=3,
            solid_capstyle="round")
    ax.plot([8.4, 10], [1.5, 1.5], color="#8e8e93", lw=3,
            solid_capstyle="round")
    body = patches.FancyBboxPatch(
        (1.6, 0.7), 6.8, 1.6,
        boxstyle="round,pad=0,rounding_size=0.55",
        facecolor="#c9a15f", edgecolor="#8a6d3b", lw=1.2)
    ax.add_patch(body)
    positions = [2.6, 4.0, 5.4, 7.3]
    for x, colour, name in zip(positions, chart["bands"],
                               chart["labels"]):
        ax.add_patch(patches.Rectangle(
            (x, 0.72), 0.72, 1.56, facecolor=colour,
            edgecolor="#00000033", lw=0.6))
        ax.text(x + 0.36, 0.28, name, ha="center", va="center",
                color=pal["TEXT"], fontsize=9.5)


def draw_swatch(fig, chart, pal):
    """Colour preview with WCAG contrast ratios for text on it."""
    import matplotlib.patches as patches
    from qt_data import on_accent  # noqa: F401  (kept import parity)
    ax = fig.add_axes([0.02, 0.05, 0.96, 0.90])
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 3)
    ax.axis("off")
    r, g, b = (c / 255 for c in chart["rgb"])
    ax.add_patch(patches.FancyBboxPatch(
        (0.3, 0.5), 4.6, 2.0,
        boxstyle="round,pad=0,rounding_size=0.3",
        facecolor=(r, g, b), edgecolor=pal["GRID"], lw=1.0))
    text_colour = "white" if chart["contrast_white"] > \
        chart["contrast_black"] else "black"
    ax.text(2.6, 1.5, chart["hex"], ha="center", va="center",
            color=text_colour, fontsize=13, fontweight="bold")
    white, black = chart["contrast_white"], chart["contrast_black"]

    def grade(ratio):
        return "AAA" if ratio >= 7 else "AA" if ratio >= 4.5 else \
            "AA large" if ratio >= 3 else "fails AA"

    ax.text(5.4, 1.95, f"White text on it:  {white:.2f}:1  ({grade(white)})",
            color=pal["TEXT"], fontsize=11, va="center")
    ax.text(5.4, 1.15, f"Black text on it:  {black:.2f}:1  ({grade(black)})",
            color=pal["TEXT"], fontsize=11, va="center")


def draw_stack(fig, chart, pal):
    """One horizontal stacked bar (e.g. where a salary goes)."""
    from qt_data import on_accent
    ax = fig.add_axes([0.02, 0.10, 0.96, 0.82])
    ax.axis("off")
    total = sum(value for _label, value, _c in chart["segments"])
    left = 0.0
    for label, value, colour in chart["segments"]:
        width = value / total * 10
        ax.barh([1.5], [width], left=left, height=0.85,
                color=colour, edgecolor=pal["PANEL"], linewidth=1.2)
        share = value / total * 100
        if width > 0.55:
            ax.text(left + width / 2, 1.5,
                    f"{label}\n{chart['unit']}{value:,.0f} · {share:.0f}%",
                    ha="center", va="center",
                    color=on_accent(colour), fontsize=9.5)
        left += width
    ax.set_xlim(0, 10)
    ax.set_ylim(0.8, 2.2)


def draw_line(fig, chart, pal):
    """Line/scatter chart. Returns (ax, chart) for hover support."""
    from matplotlib.ticker import FuncFormatter
    ax = fig.add_axes([0.075, 0.13, 0.90, 0.80])
    _style_ax(ax, pal)
    for idx, series in enumerate(chart["series"]):
        xs = [p[0] for p in series["points"]]
        ys = [p[1] for p in series["points"]]
        color = _color(pal, series["color"])
        if series.get("style") == "scatter":
            ax.plot(xs, ys, color=color, linestyle="none",
                    marker="o", markersize=5,
                    label=series.get("label") or None)
            continue
        style = (0, (5, 4)) if series.get("dashed") else "-"
        ax.plot(xs, ys, color=color, linewidth=2.4, linestyle=style,
                label=series.get("label") or None)
        if idx == 0:
            ax.fill_between(xs, ys, color=color, alpha=0.16)
        ax.plot([xs[-1]], [ys[-1]], marker="o", color=color, markersize=5)
    if chart.get("hline"):
        hy, hlabel = chart["hline"]
        ax.axhline(hy, color="#ff453a", linestyle=(0, (5, 4)), linewidth=1.4)
        ax.text(0.99, hy, f" {hlabel}", transform=ax.get_yaxis_transform(),
                color="#ff453a", fontsize=9, ha="right", va="bottom")
    ax.grid(color=pal["GRID"], linewidth=0.6, alpha=0.55)
    ax.set_axisbelow(True)
    all_x = [p[0] for s in chart["series"] for p in s["points"]]
    all_y = [p[1] for s in chart["series"] for p in s["points"]]
    if chart.get("hline"):
        all_y.append(chart["hline"][0])
    x_span = (max(all_x) - min(all_x)) or 1
    ax.set_xlim(min(all_x) - x_span * 0.02, max(all_x) + x_span * 0.02)
    # include negative values: a hard floor of 0 cut the dipping
    # half of parabolas (x² − 4) off entirely
    y_lo = min(0.0, min(all_y))
    y_hi = max(all_y)
    ax.set_ylim(y_lo * 1.10 if y_lo < 0 else 0,
                y_hi * 1.10 if y_hi > 0 else (0 if y_lo < 0 else 1))
    ax.yaxis.set_major_formatter(
        FuncFormatter(lambda v, _p: chart_value(chart, v)))
    if chart.get("x_unit") == "years":
        ax.set_xlabel("years", color=pal["FAINT"], fontsize=9)
    if any(s.get("label") for s in chart["series"]):
        legend = ax.legend(loc="upper left", frameon=False, fontsize=9)
        for text in legend.get_texts():
            text.set_color(pal["TEXT"])
    return ax


BUILDERS = {
    "gauge": draw_gauge,
    "bars": draw_bars,
    "line": draw_line,
    "resistor": draw_resistor,
    "swatch": draw_swatch,
    "stack": draw_stack,
}


def draw_chart(fig, chart, pal):
    """Draw `chart` into a cleared figure; returns the axes or None."""
    fig.clear()
    fig.set_facecolor(pal["PANEL"])
    builder = BUILDERS.get(chart["type"])
    if builder is None:
        return None
    result = builder(fig, chart, pal)
    return result if chart["type"] == "line" else None
