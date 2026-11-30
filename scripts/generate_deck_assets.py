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


FIELD = ROOT / "deliverables" / "verification" / "field-flight"


def _flight_metrics():
    uploads = json.loads((FIELD / "upload-metrics.json").read_text(encoding="utf-8"))
    live = json.loads((FIELD / "live-metrics.json").read_text(encoding="utf-8"))
    return uploads, live


def make_quality_gate_chart() -> None:
    fig, ax = plt.subplots(figsize=(7.4, 3.8), dpi=300, facecolor=BG)
    ax.axis("off")
    ax.text(.5, .90, "Person-crop quality checks", ha="center", fontsize=16, fontweight="bold")
    for i, (heading, value) in enumerate((("Crop size", "At least 40 × 40 px"),
                                           ("Sharpness", "Laplacian variance ≥ 65"),
                                           ("Gimbal pitch", "Known and within ±45°"))):
        y = .68 - i * .21
        ax.text(.08, y, heading, fontsize=13, color=COBALT, fontweight="bold")
        ax.text(.49, y, value, fontsize=13)
    ax.text(.08, .05, "The build does not identify people by face.", fontsize=10, color=MUTED)
    fig.savefig(OUT_DIR / "chart_quality_gate.png", facecolor=BG)
    plt.close(fig)


def make_latency_chart() -> None:
    uploads, live = _flight_metrics()
    labels = ["Park file, 1,353 frames", "Street file, 799 frames", "Street over local RTSP"]
    fps = [r["delivered_fps"] for r in uploads] + [live["delivered_fps_before_cut"]]
    fig, ax = plt.subplots(figsize=(7.6, 4.3), dpi=300, facecolor=BG)
    bars = ax.barh(labels, fps, color=[COBALT, SKY, EMERALD], height=.55)
    ax.bar_label(bars, fmt="%.2f FPS", padding=6, color=INK, fontweight="bold")
    ax.invert_yaxis()
    ax.set_xlim(0, 12)
    ax.set_xlabel("Annotated frames delivered per second")
    ax.set_title("Local WebSocket delivery, including JPEG encoding", fontsize=12, fontweight="bold")
    ax.grid(axis="x", alpha=.25)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "chart_latency_budget.png", facecolor=BG)
    plt.close(fig)


def make_bandwidth_chart() -> None:
    uploads, _ = _flight_metrics()
    full = [r["normal_mean_message_kb"] for r in uploads]
    low = [r["telemetry_mean_message_kb"] for r in uploads]
    x = np.arange(len(uploads))
    fig, ax = plt.subplots(figsize=(6.8, 4.1), dpi=300, facecolor=BG)
    left = ax.bar(x - .18, full, .36, label="JPEG + telemetry", color=CRIMSON)
    right = ax.bar(x + .18, low, .36, label="Telemetry only", color=COBALT)
    ax.set_yscale("log")
    ax.set_ylim(.65, 550)
    ax.set_xticks(x, ["Park flight", "Street flight"])
    ax.set_ylabel("Mean payload per message (kB, log scale)")
    ax.set_title("Measured WebSocket payload per message", fontsize=11, fontweight="bold")
    ax.bar_label(left, fmt="%.2f", padding=4, color=INK)
    ax.bar_label(right, fmt="%.2f", padding=4, color=INK)
    ax.legend(loc="upper right")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "chart_bandwidth_savings.png", facecolor=BG)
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
            "sub": "Local Intel CPU",
            "items": [
                "OpenVINO INT8 YOLOv8s",
                "Person Crop Quality Check",
                "16x8 HSV Torso Re-ID",
                "3rd-Frame Optical Flow",
                "Contrast / False Color",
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
                "RTSP Recovery",
            ],
        },
        {
            "x": 51.6, "w": 21.8, "color": AMBER, "title": "3 · VAULT & CAP v1.2",
            "sub": "Integrity and Review",
            "items": [
                "SQLite WAL + FK State",
                "Atomic fsync BSA-63 Seal",
                "SHA-256 Bundle Digest",
                "HITL Guard (HTTP 409)",
                "Local CAP v1.2 Export",
                "1-Click DPDP PII Purge",
            ],
        },
        {
            "x": 76.6, "w": 21.8, "color": CRIMSON, "title": "4 · TGICCC CONSOLE",
            "sub": "React + Offline MapLibre",
            "items": [
                "50/50 Live Feed + Radar",
                "Offline RFC 7946 GIS",
                "Example Responder Routes",
                "Cross-Drone Handover",
                "Telemetry-Only Mode",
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
