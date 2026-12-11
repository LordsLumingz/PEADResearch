"""Redraw Figure 3.1 (Research Procedure) for the final thesis.

Same eight steps as the proposal figure; step 1 now reflects the realized
24 LQ45 reviews (semi-annual 2016-2023, quarterly 2024-2025) and steps 6/8
reflect the executed tests (40 quarters; 30-day window added to robustness).
Output: Drafts/figures/fig_3_1_research_procedure.png
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = Path(__file__).resolve().parent / "figures" / "fig_3_1_research_procedure.png"

STEPS = [
    ("1. Define the universe",
     "Historical LQ45 lists (24 reviews), 2016–2025; drop financial firms"),
    ("2. Build quarterly EPS",
     r"Convert year-to-date reports to discrete quarters; adjust EPS$_{t-4}$ for corporate actions"),
    ("3. Score the surprise",
     r"SUE = (EPS$_{t}$ − EPS$_{t-4}$) / P$_{t}$; winsorize 1%/99%"),
    ("4. Rank every quarter",
     "Quintiles D1 (most negative) … D5 (most positive) → SUER"),
    ("5. Measure returns",
     r"AR = R$_{i}$ − R$_{IHSG}$; CAR(−1,+1), CAR(+2,+31), CAR(+2,+61) around day 0"),
    ("6. Test A: portfolio spread",
     "Quarterly D5 − D1 spread → one-sample t-test over 40 quarters"),
    ("7. Test B: regression",
     "CAR on scaled SUER, quarter fixed effects, firm-clustered SE"),
    ("8. Robustness",
     "LQ45 benchmark, terciles, 30-day window, excluding 2020, Wilcoxon test"),
]

BLUE = "#E6EEF8"
GREEN = "#E8F3EA"


def main() -> None:
    plt.rcParams["font.family"] = "serif"
    plt.rcParams["font.serif"] = ["Times New Roman", "Liberation Serif", "DejaVu Serif"]
    plt.rcParams["mathtext.fontset"] = "stix"

    n = len(STEPS)
    box_h, gap = 1.0, 0.32
    total_h = n * box_h + (n - 1) * gap
    fig, ax = plt.subplots(figsize=(9.6, 10.2), dpi=200)
    ax.set_xlim(0, 10)
    ax.set_ylim(-0.1, total_h + 0.1)
    ax.axis("off")

    for k, (title, body) in enumerate(STEPS):
        y_top = total_h - k * (box_h + gap)
        y0 = y_top - box_h
        color = BLUE if k < 5 else GREEN
        ax.add_patch(FancyBboxPatch((0.4, y0), 9.2, box_h,
                                    boxstyle="round,pad=0,rounding_size=0.08",
                                    linewidth=1.4, edgecolor="#111111", facecolor=color))
        ax.text(5, y0 + box_h * 0.66, title, ha="center", va="center",
                fontsize=13, fontweight="bold", color="#111111")
        ax.text(5, y0 + box_h * 0.30, body, ha="center", va="center",
                fontsize=11, color="#111111")
        if k < n - 1:
            ax.annotate("", xy=(5, y0 - gap + 0.02), xytext=(5, y0),
                        arrowprops=dict(arrowstyle="-|>", color="#111111", lw=1.4,
                                        mutation_scale=14))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, bbox_inches="tight", facecolor="white")
    print("Saved", OUT, OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
