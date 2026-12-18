import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = sys.argv[1]
OUT = sys.argv[2]
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 8, "axes.linewidth": 0.6})
INK, ACC, GRID = "#1f1f1f", "#2a5d9f", "#d9d9d9"

# ---------- Fig 1: architecture ----------
fig, ax = plt.subplots(figsize=(3.5, 3.3), dpi=300)
ax.set_xlim(0, 100)
ax.set_ylim(0, 100)
ax.axis("off")


def box(x, y, w, h, title, lines=(), fill="#ffffff", bold=True):
    ax.add_patch(
        FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.5", fc=fill, ec=INK, lw=0.6
        )
    )
    ax.text(
        x + w / 2,
        y + h - 3.2,
        title,
        ha="center",
        va="top",
        fontsize=7,
        fontweight="bold" if bold else "normal",
        color=INK,
    )
    for i, t in enumerate(lines):
        ax.text(x + w / 2, y + h - 8.2 - i * 4.3, t, ha="center", va="top", fontsize=6, color=INK)


def arrow(x1, y1, x2, y2, label=None, lx=0, ly=0):
    ax.annotate(
        "",
        xy=(x2, y2),
        xytext=(x1, y1),
        arrowprops=dict(arrowstyle="-|>", lw=0.6, color=INK, mutation_scale=7),
    )
    if label:
        ax.text(
            (x1 + x2) / 2 + lx,
            (y1 + y2) / 2 + ly,
            label,
            fontsize=5.6,
            ha="center",
            va="center",
            color=INK,
            style="italic",
        )


# layer bands
X = (1, 36, 71)
W = 28
ax.text(1, 98, "(a) Risk-analytics layer", fontsize=6.5, fontweight="bold", va="top", color=ACC)
box(
    X[0],
    62,
    W,
    32,
    "NFHS-5 data",
    ["821,915 adults", "cleaning, leakage", "audit (L1–L7)"],
    "#eef3fa",
)
box(
    X[1],
    62,
    W,
    32,
    "ML pipeline",
    ["LR / RF / XGBoost", "5-fold CV select", "calibrate, SHAP"],
    "#eef3fa",
)
box(
    X[2],
    62,
    W,
    32,
    "API + website",
    ["WHO 2019 S. Asia", "10-yr risk, What-If", "fail-closed (503)"],
    "#eef3fa",
)
arrow(29.6, 78, 35.4, 78)
arrow(64.6, 78, 70.4, 78)
ax.text(1, 56, "(b) Real-time IoT layer", fontsize=6.5, fontweight="bold", va="top", color=ACC)
box(
    X[0],
    4,
    W,
    48,
    "ESP32-C3 kit",
    ["MAX30102:", "HR and SpO2", "MPU6050: motion", "AD8232: 30-s ECG", "30-min buffer"],
    "#f4f4f4",
)
box(
    X[1],
    4,
    W,
    48,
    "Android app",
    [
        "Kotlin, Compose",
        "foreground service",
        "emergency engine",
        "(works offline)",
        "30-s “I’m OK”",
    ],
    "#f4f4f4",
)
box(
    X[2],
    4,
    W,
    48,
    "Caregiver",
    ["in-app alert", "with location", "(FCM push)", "user screen:", "“call 112”"],
    "#f4f4f4",
)
arrow(29.6, 26, 35.4, 26)
ax.text(32.5, 31, "BLE", fontsize=5.6, ha="center", style="italic")
ax.text(32.5, 19.5, "1 Hz", fontsize=5.6, ha="center", style="italic")
arrow(64.6, 26, 70.4, 26)
arrow(58, 52.5, 76, 61.5)
ax.text(70, 55.5, "risk API", fontsize=5.6, ha="left", va="center", style="italic")
fig.savefig(f"{OUT}/fig1_architecture.png", bbox_inches="tight", pad_inches=0.02)
plt.close(fig)

# ---------- Fig 2: reliability curve ----------
with open(f"{ROOT}/reports/final_evaluation/evaluation.json", encoding="utf-8") as source:
    ev = json.load(source)
pts = ev["calibration_curve"]["points"]
pred = [p[0] * 100 for p in pts]
obs = [p[1] * 100 for p in pts]
fig, ax = plt.subplots(figsize=(3.4, 2.4), dpi=300)
lim = 3.4
ax.plot([0, lim], [0, lim], ls="--", lw=0.8, color="#8a8a8a", label="Perfect calibration")
ax.plot(
    pred,
    obs,
    marker="o",
    ms=3.5,
    lw=1.2,
    color=ACC,
    mec="white",
    mew=0.5,
    label="Logistic regression (test)",
)
ax.set_xlim(0, lim)
ax.set_ylim(0, lim)
ax.set_xlabel("Mean predicted probability per decile (%)")
ax.set_ylabel("Observed prevalence (%)")
ax.grid(color=GRID, lw=0.4)
ax.set_axisbelow(True)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
ax.legend(frameon=False, loc="upper left", fontsize=7)
ax.text(
    lim - 0.05,
    0.12,
    "82,192 test rows, 612 positives\nECE = 0.0007",
    ha="right",
    va="bottom",
    fontsize=6.5,
)
fig.savefig(f"{OUT}/fig2_calibration.png", bbox_inches="tight", pad_inches=0.02)
plt.close(fig)

# ---------- Fig 3: SHAP ----------
with open(f"{ROOT}/reports/final_evaluation/shap_global.json", encoding="utf-8") as source:
    sh = json.load(source)["features"]
names = {
    "age_years": "Age",
    "has_hypertension": "Diagnosed hypertension",
    "systolic_bp_mean": "Systolic BP",
    "has_diabetes": "Diagnosed diabetes",
    "random_glucose": "Random glucose",
    "uses_smokeless_tobacco": "Smokeless tobacco",
    "diastolic_bp_mean": "Diastolic BP",
    "bmi": "BMI",
    "smokes_tobacco": "Tobacco smoking",
    "sex": "Sex",
    "drinks_alcohol": "Alcohol",
}
labels = [names[f["name"]] for f in sh][::-1]
vals = [f["mean_abs_shap"] for f in sh][::-1]
fig, ax = plt.subplots(figsize=(3.4, 2.5), dpi=300)
ax.barh(labels, vals, height=0.62, color=ACC)
for y, v in enumerate(vals):
    ax.text(v + 0.004, y, f"{v:.3f}", va="center", fontsize=6.5, color=INK)
ax.set_xlabel("Mean |SHAP| (log-odds), 5,000 calibration rows")
ax.set_xlim(0, 0.35)
ax.grid(axis="x", color=GRID, lw=0.4)
ax.set_axisbelow(True)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
ax.tick_params(axis="y", length=0)
fig.savefig(f"{OUT}/fig3_shap.png", bbox_inches="tight", pad_inches=0.02)
plt.close(fig)
print("ok")
