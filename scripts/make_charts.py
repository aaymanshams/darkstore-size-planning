"""README charts, drawn from the CSVs in results/."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from sizeplan.config import RESULTS, SIZES

BLUE, ORANGE, GREY = "#257de0", "#f47230", "#c9c9c9"
INK, MUTED = "#191919", "#666666"
OUT = RESULTS / "charts"
NOTE = "Synthetic data, average of 20 simulated worlds"

plt.rcParams.update({
    "font.size": 10, "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.edgecolor": GREY, "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 11,
    "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.axisbelow": True, "figure.dpi": 150,
})


def save(fig, name, top=1.0):
    fig.text(0.01, 0.01, NOTE, fontsize=8, color=MUTED)
    fig.tight_layout(rect=(0, 0.04, 1, top))
    fig.savefig(OUT / f"{name}.png")
    plt.close(fig)


def forecast_error():
    df = pd.read_csv(RESULTS / "forecast.csv")
    d = df[df.level != "by size"].set_index("method")
    names = ["naive", "moving average", "ema", "holt-winters", "picked per segment"]
    labels = ["Naive (last week)", "Moving average", "Exponential smoothing", "Holt-Winters", "Best per segment"]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4), sharey=True)
    for ax, col, title in zip(axes, ("wape_size_week", "wape_style_week"),
                              ("Error by style and size", "Error by style")):
        v = d.loc[names, col].to_numpy()
        ax.barh(labels, v, color=BLUE, height=0.6)
        for y, x in enumerate(v):
            ax.annotate(f"{x:.1f}%", (x, y), xytext=(5, 0), textcoords="offset points", va="center", fontsize=9)
        floor = d.loc["true average (best possible)", col]
        ax.axvline(floor, color=INK, lw=1, ls=(0, (4, 3)))
        ax.annotate(f"best possible {floor:.0f}%", (floor, -0.75), ha="right", xytext=(-4, 0),
                    textcoords="offset points", fontsize=8, color=MUTED, va="center")
        ax.set_xlim(0, 90)
        ax.set_ylim(4.5, -1.1)
        ax.set_title(f"{title}: weekly WAPE")
        ax.set_xlabel("% of units, lower is better")
        ax.tick_params(axis="y", length=0, labelcolor=INK)
    save(fig, "forecast_error")


def size_gaps():
    df = pd.read_csv(RESULTS / "size_mix.csv")
    cats = sorted(df.category.unique(), key=lambda c: (not c.startswith("Women"), c))
    fig, axes = plt.subplots(2, 4, figsize=(11, 5.2), sharey=True)
    x = np.arange(len(SIZES))
    for ax, c in zip(axes.ravel(), cats):
        d = df[df.category == c].set_index("size").loc[list(SIZES)]
        gap = d.recommended_pct - d.current_pct
        ax.bar(x, gap, color=[BLUE if g > 0 else ORANGE for g in gap], width=0.7)
        for i, g in enumerate(gap):
            ax.annotate(f"{g:+.0f}", (i, g), ha="center", va="bottom" if g > 0 else "top",
                        xytext=(0, 2 if g > 0 else -2), textcoords="offset points", fontsize=8)
        ax.axhline(0, color=MUTED, lw=0.8)
        ax.set_title(c, fontsize=10)
        ax.set_xticks(x, SIZES)
        ax.set_ylim(-10, 10)
    axes[0, 0].set_ylabel("percentage points")
    axes[1, 0].set_ylabel("percentage points")
    key = axes.ravel()[-1]
    key.axis("off")
    key.bar([0], [0], color=BLUE, label="Buy more than today")
    key.bar([0], [0], color=ORANGE, label="Buy less than today")
    key.legend(loc="center", frameon=False)
    fig.suptitle("Recommended size mix against the standard 1-2-3-3-2-1 pack", x=0.01, ha="left",
                 fontweight="bold", fontsize=11)
    save(fig, "size_gaps", 0.98)


def before_after():
    d = pd.read_csv(RESULTS / "policy.csv").set_index("case").loc[["Current", "Recommended"]]
    panels = [("fill_60min_pct", "Filled from the store (%)", "{:.1f}", 1),
              ("stockout_pct_stocked", "Size-days out of stock (%)", "{:.1f}", 1),
              ("lost_units", "Units lost in 8 weeks", "{:,.0f}", 1),
              ("avg_stock_value_rs", "Stock at cost (Rs lakh)", "{:.1f}", 1e5)]
    fig, axes = plt.subplots(1, 4, figsize=(11, 3.3))
    for ax, (col, title, fmt, div) in zip(axes, panels):
        v = d[col].to_numpy() / div
        ax.bar(["Current", "Recommended"], v, color=[GREY, BLUE], width=0.6)
        for i, y in enumerate(v):
            ax.annotate(fmt.format(y), (i, y), ha="center", va="bottom", xytext=(0, 2), textcoords="offset points")
        ax.set_title(title, fontsize=10)
        ax.margins(y=0.15)
        ax.tick_params(axis="x", length=0, labelcolor=INK)
        ax.set_yticks([])
        ax.spines["left"].set_visible(False)
    save(fig, "before_after")


def stock_vs_fill():
    d = pd.read_csv(RESULTS / "policy.csv").set_index("case")
    labels = {
        "Current": ("Current (14 days)", (8, -4), "left"),
        "Current, 10 days of cover": ("Current rule at its best (10 days)", (-8, 6), "right"),
        "Size-level reorder points only": ("Reorder points by size", (-8, -4), "right"),
        "Current, 10 days, topped up daily": ("Current rule, 10 days, topped up daily", (-8, 4), "right"),
        "Recommended": ("Recommended", (-8, -3), "right"),
        "Recommended, lower service targets": ("Recommended, lower targets", (-8, -7), "right"),
        "Recommended, same stock value as current": ("Recommended, same stock", (8, -2), "left"),
        "Recommended, lower service targets, same stock value as current":
            ("Recommended, lower targets, same stock", (8, -3), "left"),
    }
    fig, ax = plt.subplots(figsize=(9, 4.8))
    for case, (text, shift, side) in labels.items():
        x, y = d.loc[case, "avg_stock_value_rs"] / 1e5, d.loc[case, "fill_60min_pct"]
        ax.plot(x, y, "o", ms=9, color=ORANGE if case.startswith("Current") else BLUE, mec="white")
        ax.annotate(text, (x, y), xytext=shift, textcoords="offset points", ha=side, fontsize=9)
    ax.plot([], [], "o", ms=8, color=ORANGE, label="Current rule")
    ax.plot([], [], "o", ms=8, color=BLUE, label="Size-level planning")
    ax.legend(frameon=False, loc="lower right")
    ax.set_xlim(41.5, 51)
    ax.set_ylim(81, 95.5)
    ax.grid(color="#ececec")
    ax.set_xlabel("Average stock at cost (Rs lakh)")
    ax.set_ylabel("% of demand filled from the store")
    ax.set_title("Restocking daily gives most of the gain, and uses more stock")
    save(fig, "stock_vs_fill")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    forecast_error()
    size_gaps()
    before_after()
    stock_vs_fill()
