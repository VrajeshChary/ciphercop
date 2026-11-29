"""Generate 300 DPI light-blueprint charts and architecture diagrams for the GarudaSense pitch deck."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "deliverables" / "charts"
OUT_DIR.mkdir(parents=True, exist_ok=True)
BENCHMARK = ROOT / "deliverables" / "verification" / "visdrone-replay-recovery" / "metrics.json"

# Light Blueprint / Modern Cobalt-Slate Palette (matches UI + Blue/Grey Geometric template)
BG = "#F8FAFC"
CARD = "#FFFFFF"
BORDER = "#CBD5E1"
GRID = "#E2E8F0"
INK = "#0F172A"
MUTED = "#475569"
COBALT = "#2563EB"
SKY = "#0284C7"
EMERALD = "#059669"
AMBER = "#D97706"
CRIMSON = "#DC2626"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.facecolor": CARD,
    "figure.facecolor": BG,
    "text.color": INK,
    "axes.labelcolor": INK,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "axes.edgecolor": BORDER,
})


def make_quality_gate_chart() -> None:
    """Donut pair showing real FRT crop suppression vs HSV Re-ID pass rate on VisDrone."""
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.8), dpi=300, facecolor=BG)
    datasets = [
        ("VisDrone-0086\nCourt Crowd (5,343 crops)", 63.48, 36.52),
        ("VisDrone-0339\nUrban Crossing (3,020 crops)", 90.99, 9.01),
    ]
    for ax, (title, suppressed, passed) in zip(axes, datasets):
        ax.set_facecolor(BG)
        wedges, _ = ax.pie(
            [suppressed, passed],
            colors=[CRIMSON, COBALT],
            startangle=90,
            counterclock=False,
            wedgeprops={"width": 0.36, "edgecolor": BG, "linewidth": 3},
        )
        ax.text(0, 0.06, f"{suppressed:.1f}%", ha="center", va="center", fontsize=17, fontweight="bold", color=CRIMSON)
        ax.text(0, -0.22, "Blocked from\nFRT", ha="center", va="center", fontsize=8.5, fontweight="bold", color=MUTED)
        ax.set_title(title, fontsize=10, fontweight="bold", color=INK, pad=8)

    legend_handles = [
        patches.Patch(facecolor=CRIMSON, label="Suppressed -> HSV Torso Re-ID (<40px / Blur / Pitch)"),
        patches.Patch(facecolor=COBALT, label="Quality Gate Passed (Usable Biometric Geometry)"),
    ]
    fig.legend(
        handles=legend_handles,
        loc="lower center",
        ncol=1,
        frameon=True,
        facecolor=CARD,
        edgecolor=BORDER,
        fontsize=8.5,
        bbox_to_anchor=(0.5, 0.01),
    )
    fig.subplots_adjust(left=0.04, right=0.96, top=0.84, bottom=0.22, wspace=0.14)
    fig.savefig(OUT_DIR / "chart_quality_gate.png", dpi=300, facecolor=BG)
    plt.close(fig)


def make_latency_chart() -> None:
    """Horizontal breakdown from scripts/profile_pipeline.py (150 frames, VisDrone-0086)."""
    stages = [
        "Async Decode & Flow Wait\n(Worker Overlapped)",
        "Privacy Gaussian Blur\n(In-Place Display Buffer)",
        "JPEG Encode\n(Quality=70 Stream)",
        "IoU Tracking + Gate\n+ HSV Torso Re-ID",
        "HUD Overlay + Flow Grid\n+ Row-Mask Labels",
        "OpenVINO INT8 YOLOv8s\nInference (+ LK Propagate)",
    ]
    ms_vals = [0.075, 0.485, 0.959, 1.716, 3.376, 17.583]
    pct_vals = [0.3, 2.0, 3.9, 7.1, 13.9, 72.3]
    colors = [EMERALD, EMERALD, SKY, SKY, AMBER, COBALT]

    fig, ax = plt.subplots(figsize=(7.6, 4.3), dpi=300, facecolor=BG)
    ax.set_facecolor(CARD)
    y = np.arange(len(stages))
    bars = ax.barh(y, ms_vals, color=colors, height=0.58, edgecolor="none", zorder=3)

    ax.set_yticks(y)
    ax.set_yticklabels(stages, fontsize=8.8, fontweight="bold", color=INK)
    ax.set_xlabel("Average Latency (ms / frame)", fontsize=9.8, fontweight="bold", color=INK)
    ax.set_title("150-Frame CPU Frame Budget: 24.33 ms Total (41.10 FPS)", fontsize=11, fontweight="bold", color=INK, pad=12)
    ax.set_xlim(0, 23.0)
    ax.grid(axis="x", color=GRID, linestyle="--", linewidth=0.9, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    for bar, ms, pct in zip(bars, ms_vals, pct_vals):
        ax.text(
            ms + 0.35,
            bar.get_y() + bar.get_height() / 2.0,
            f"{ms:.2f} ms  ({pct:.1f}%)",
            va="center",
            ha="left",
            fontsize=8.8,
            fontweight="bold",
            color=INK,
        )

    fig.tight_layout()
    fig.savefig(OUT_DIR / "chart_latency_budget.png", dpi=300, facecolor=BG)
    plt.close(fig)


def make_bandwidth_chart() -> None:
    """Log-scale bandwidth comparison from verified live WebSocket replay run."""
    clips = ["VisDrone-0086\n(Court Crowd)", "VisDrone-0339\n(Urban Crossing)"]
    full_hd = [1309.22, 927.20]
    low_bw = [11.73, 12.00]

    x = np.arange(len(clips))
    width = 0.33

    fig, ax = plt.subplots(figsize=(6.8, 4.1), dpi=300, facecolor=BG)
    ax.set_facecolor(CARD)
    b1 = ax.bar(x - width / 2, full_hd, width, label="Full Video JPEG + Telemetry", color=CRIMSON, zorder=3)
    b2 = ax.bar(x + width / 2, low_bw, width, label="4G Telemetry-Only Mode (Hotkey L)", color=COBALT, zorder=3)

    ax.set_yscale("log")
    ax.set_ylim(2, 6000)
    ax.set_xticks(x)
    ax.set_xticklabels(clips, fontsize=9.5, fontweight="bold", color=INK)
    ax.set_ylabel("WebSocket Payload (kB/s, log scale)", fontsize=9.5, fontweight="bold", color=INK)
    ax.set_title("Measured Live WebSocket Stream Bandwidth", fontsize=11, fontweight="bold", color=INK, pad=12)
    ax.grid(axis="y", which="both", color=GRID, linestyle=":", linewidth=0.85, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=8.5, loc="upper right")

    for bar, val in zip(b1, full_hd):
        ax.text(bar.get_x() + bar.get_width() / 2, val * 1.18, f"{val:,.0f} kB/s", ha="center", va="bottom", fontsize=9, fontweight="bold", color=CRIMSON)
    for bar, val, full in zip(b2, low_bw, full_hd):
        ax.text(bar.get_x() + bar.get_width() / 2, val * 1.25, f"{val:.2f} kB/s\n(-{100 * (1 - val / full):.1f}%)", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color=EMERALD)

    fig.tight_layout()
    fig.savefig(OUT_DIR / "chart_bandwidth_savings.png", dpi=300, facecolor=BG)
    plt.close(fig)


def make_visdrone_chart() -> None:
    """Precision & Recall across 6 key VisDrone2019-MOT-val clips (honest inclusion of Avenue recall)."""
    results = json.loads(BENCHMARK.read_text(encoding="utf-8"))
    selected = [
        ("uav0000086_00000_v", "Court\nCrowd"),
        ("uav0000137_00458_v", "Third\nCrossing"),
        ("uav0000339_00001_v", "Original\nRoad"),
        ("uav0000117_02622_v", "Night\nCrossing"),
        ("uav0000120_04775_v", "Dense\nTraffic"),
        ("uav0000188_00000_v", "Held-Out\nAvenue"),
    ]
    labels = [lbl for _, lbl in selected]
    precision = [100 * results[k]["after"]["precision"] for k, _ in selected]
    recall = [100 * results[k]["after"]["recall"] for k, _ in selected]

    x = np.arange(len(labels))
    width = 0.36

    fig, ax = plt.subplots(figsize=(7.6, 4.3), dpi=300, facecolor=BG)
    ax.set_facecolor(CARD)
    b1 = ax.bar(x - width / 2, precision, width, label="Precision (%)", color=COBALT, zorder=3)
    b2 = ax.bar(x + width / 2, recall, width, label="Recall (%)", color=EMERALD, zorder=3)

    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8.8, fontweight="bold", color=INK)
    ax.set_ylabel("Score (%)", fontsize=9.8, fontweight="bold", color=INK)
    ax.set_ylim(0, 102)
    ax.set_title("VisDrone2019-MOT-val Accuracy Across Aerial Scenes (IoU >= 0.50)", fontsize=10.8, fontweight="bold", color=INK, pad=12)
    ax.grid(axis="y", color=GRID, linestyle="--", linewidth=0.85, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=True, facecolor=CARD, edgecolor=BORDER, fontsize=8.8, loc="upper right")

    for bar, val in zip(b1, precision):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 1.4, f"{val:.1f}%", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color=COBALT)
    for bar, val in zip(b2, recall):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 1.4, f"{val:.1f}%", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color=EMERALD)

    fig.tight_layout()
    fig.savefig(OUT_DIR / "chart_visdrone_benchmarks.png", dpi=300, facecolor=BG)
    plt.close(fig)


def make_architecture_diagram() -> None:
    """Clean 4-tier Light Blueprint horizontal architecture diagram."""
    fig, ax = plt.subplots(figsize=(12.2, 4.7), dpi=300, facecolor=BG)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 44)
    ax.axis("off")

    tiers = [
        {
            "x": 1.6, "w": 21.8, "color": COBALT, "title": "1 · EDGE CV WORKER",
            "sub": "100% Offline Intel CPU",
            "items": [
                "OpenVINO INT8 YOLOv8s",
                "3-Point Biometric Gate",
                "16x8 HSV Torso Re-ID",
                "3rd-Frame Optical Flow",
                "Night CLAHE / Thermal",
                "By-Default RAM Blur",
            ],
        },
        {
            "x": 26.6, "w": 21.8, "color": EMERALD, "title": "2 · FASTAPI GATEWAY",
            "sub": "Modular Verified Core",
            "items": [
                "Auth · Missions · Forensics",
                "GPS Spoofing (>45 m/s)",
                "10s Alert Deduplication",
                "Magic-Byte Validation",
                "X-Request-ID Tracing",
                "RTSP 3s Auto-Fallback",
            ],
        },
        {
            "x": 51.6, "w": 21.8, "color": AMBER, "title": "3 · VAULT & CAP v1.2",
            "sub": "Forensics & Legal Gate",
            "items": [
                "SQLite WAL + FK State",
                "Atomic fsync BSA-63 Seal",
                "SHA-256 + Merkle Proof",
                "HITL Guard (HTTP 409)",
                "Dial-112 CAP v1.2 XML",
                "1-Click DPDP PII Purge",
            ],
        },
        {
            "x": 76.6, "w": 21.8, "color": CRIMSON, "title": "4 · TGICCC CONSOLE",
            "sub": "React + Offline MapLibre",
            "items": [
                "50/50 Live Feed + Radar",
                "Offline RFC 7946 GIS",
                "Nearest FRV / 2W Routing",
                "Cross-Drone Handover",
                "~12 kB/s Telemetry-Only",
                "Web Audio Tactile Cues",
            ],
        },
    ]

    for idx, t in enumerate(tiers):
        box = patches.FancyBboxPatch(
            (t["x"], 3.0), t["w"], 35.0,
            boxstyle="round,pad=0.5,rounding_size=1.1",
            facecolor=CARD, edgecolor=BORDER, linewidth=1.6,
        )
        ax.add_patch(box)
        hdr = patches.FancyBboxPatch(
            (t["x"], 31.8), t["w"], 6.2,
            boxstyle="round,pad=0.5,rounding_size=0.9",
            facecolor=t["color"], edgecolor=t["color"], linewidth=1.0,
        )
        ax.add_patch(hdr)
        ax.text(t["x"] + t["w"] / 2, 35.8, t["title"], color="#FFFFFF", fontsize=9.6, fontweight="bold", ha="center", va="center")
        ax.text(t["x"] + t["w"] / 2, 33.1, t["sub"], color="#F1F5F9", fontsize=7.6, fontweight="bold", ha="center", va="center")

        y_pos = 27.6
        for item in t["items"]:
            ax.scatter([t["x"] + 1.5], [y_pos], s=18, color=t["color"], zorder=4)
            ax.text(t["x"] + 2.8, y_pos, item, color=INK, fontsize=8.3, fontweight="medium", ha="left", va="center")
            y_pos -= 4.2

        if idx < len(tiers) - 1:
            ax.annotate(
                "",
                xy=(tiers[idx + 1]["x"] - 0.7, 20.5),
                xytext=(t["x"] + t["w"] + 0.7, 20.5),
                arrowprops=dict(arrowstyle="-|>,head_width=0.55,head_length=0.75", color=COBALT, lw=2.2),
            )

    fig.tight_layout()
    fig.savefig(OUT_DIR / "diagram_architecture.png", dpi=300, facecolor=BG)
    plt.close(fig)


if __name__ == "__main__":
    make_quality_gate_chart()
    make_latency_chart()
    make_bandwidth_chart()
    make_visdrone_chart()
    make_architecture_diagram()
    print("Generated 5 light-blueprint 300 DPI deck visuals in", OUT_DIR)
