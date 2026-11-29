"""Generate 300 DPI dark-tactical charts and architecture diagram for the GarudaSense pitch deck."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

OUT_DIR = Path(__file__).resolve().parent.parent / "deliverables" / "charts"
OUT_DIR.mkdir(parents=True, exist_ok=True)

BG = "#0B1220"
CARD = "#111C33"
BORDER = "#1E293B"
TEXT = "#F8FAFC"
MUTED = "#94A3B8"
CYAN = "#38BDF8"
TEAL = "#2DD4BF"
AMBER = "#FBBF24"
CRIMSON = "#F87171"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.facecolor": CARD,
    "figure.facecolor": BG,
    "text.color": TEXT,
    "axes.labelcolor": TEXT,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "axes.edgecolor": BORDER,
})


def make_fps_chart() -> None:
    labels = [
        "GarudaSense\n(uav0000086 Court)",
        "GarudaSense\n(uav0000339 Road)",
        "CSRNet\n(Academic Baseline)",
        "DA-Net\n(Academic Baseline)",
    ]
    values = [17.92, 14.71, 3.92, 2.52]
    colors = [CYAN, TEAL, AMBER, CRIMSON]

    fig, ax = plt.subplots(figsize=(7.2, 4.3), dpi=300)
    bars = ax.bar(labels, values, color=colors, width=0.54, edgecolor="#0F172A", linewidth=1.2, zorder=3)
    ax.axhline(14.0, color=TEAL, linestyle="--", linewidth=1.3, alpha=0.85, zorder=2)
    ax.text(3.38, 14.45, "TGICCC Real-Time Target (14.0 FPS)", color=TEAL, fontsize=8.5, ha="right", fontweight="bold")

    ax.set_ylabel("Throughput (CPU FPS)", fontsize=10, fontweight="bold")
    ax.set_title("CPU Throughput: GarudaSense (with Optical-Flow) vs. Baselines", fontsize=11.5, fontweight="bold", pad=12)
    ax.set_ylim(0, 21.5)
    ax.grid(axis="y", color=BORDER, linestyle=":", linewidth=0.9, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    for bar, val in zip(bars, values):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            val + 0.45,
            f"{val:.2f} FPS",
            ha="center",
            va="bottom",
            fontsize=9.5,
            fontweight="bold",
            color=TEXT,
        )

    fig.tight_layout()
    fig.savefig(OUT_DIR / "chart_fps_comparison.png", dpi=300, facecolor=BG)
    plt.close(fig)


def make_bandwidth_chart() -> None:
    clips = ["uav0000086_00000_v\n(Court Crowd)", "uav0000339_00001_v\n(Urban Crossing)"]
    full_hd = [1344.0, 1164.0]
    low_bw = [5.46, 4.57]

    x = np.arange(len(clips))
    width = 0.34

    fig, ax = plt.subplots(figsize=(7.2, 4.3), dpi=300)
    b1 = ax.bar(x - width / 2, full_hd, width, label="Full HD Video + Telemetry", color=CRIMSON, zorder=3)
    b2 = ax.bar(x + width / 2, low_bw, width, label="GarudaSense 4G Low-BW (4.16–6.00 kB/s)", color=CYAN, zorder=3)

    ax.set_yscale("log")
    ax.set_ylim(1, 5000)
    ax.set_xticks(x)
    ax.set_xticklabels(clips, fontsize=9.5, fontweight="bold")
    ax.set_ylabel("Stream Bandwidth (kB/s, log scale)", fontsize=10, fontweight="bold")
    ax.set_title("4G Congestion Survival: >99% Bandwidth Reduction", fontsize=11.5, fontweight="bold", pad=12)
    ax.grid(axis="y", which="both", color=BORDER, linestyle=":", linewidth=0.8, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=True, facecolor=BG, edgecolor=BORDER, fontsize=8.5, loc="upper right")

    for bar, val in zip(b1, full_hd):
        ax.text(bar.get_x() + bar.get_width() / 2, val * 1.18, f"{val:,.0f} kB/s", ha="center", va="bottom", fontsize=9, fontweight="bold", color=CRIMSON)
    for bar, val in zip(b2, low_bw):
        ax.text(bar.get_x() + bar.get_width() / 2, val * 1.25, f"{val:.2f} kB/s\n(-99.6%)", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color=TEAL)

    fig.tight_layout()
    fig.savefig(OUT_DIR / "chart_bandwidth_savings.png", dpi=300, facecolor=BG)
    plt.close(fig)


def make_visdrone_chart() -> None:
    scenes = [
        "uav0000086\n(Court)",
        "uav0000339\n(Crossing)",
        "uav0000137\n(Held-Out)",
        "uav0000305\n(<12px Crowd)",
    ]
    precision = [83.73, 67.43, 65.81, 15.75]
    recall = [79.53, 58.84, 79.11, 52.90]

    x = np.arange(len(scenes))
    width = 0.35

    fig, ax = plt.subplots(figsize=(7.6, 4.3), dpi=300)
    b1 = ax.bar(x - width / 2, precision, width, label="Precision (%)", color=CYAN, zorder=3)
    b2 = ax.bar(x + width / 2, recall, width, label="Recall (%)", color=TEAL, zorder=3)

    ax.set_xticks(x)
    ax.set_xticklabels(scenes, fontsize=9, fontweight="bold")
    ax.set_ylabel("Score (%)", fontsize=10, fontweight="bold")
    ax.set_ylim(0, 102)
    ax.set_title("VisDrone2019-MOT-val Evaluation (IoU >= 0.50, CPU)", fontsize=11.5, fontweight="bold", pad=12)
    ax.grid(axis="y", color=BORDER, linestyle=":", linewidth=0.9, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=True, facecolor=BG, edgecolor=BORDER, fontsize=8.5, loc="upper right")

    for bar, val in zip(b1, precision):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 1.5, f"{val:.1f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color=CYAN)
    for bar, val in zip(b2, recall):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 1.5, f"{val:.1f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color=TEAL)

    ax.annotate(
        "Honest Error Analysis:\n• Cyclists/2W overlap in uav0000137/339\n• Sub-12px GSD limit in uav0000305",
        xy=(3.0, 18),
        xytext=(1.75, 82),
        fontsize=8,
        color=AMBER,
        bbox=dict(boxstyle="round,pad=0.4", facecolor=BG, edgecolor=AMBER, lw=1.0),
        arrowprops=dict(arrowstyle="->", color=AMBER, lw=1.1),
    )

    fig.tight_layout()
    fig.savefig(OUT_DIR / "chart_visdrone_benchmarks.png", dpi=300, facecolor=BG)
    plt.close(fig)


def make_architecture_diagram() -> None:
    fig, ax = plt.subplots(figsize=(11.8, 4.8), dpi=300)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 44)
    ax.axis("off")

    tiers = [
        {
            "x": 2, "w": 21.5, "color": CYAN, "title": "1. EDGE CV WORKER",
            "sub": "100% Offline CPU Pipeline",
            "items": [
                "• YOLOv8s-INT8 / HOG",
                "• Quality Gate (40px / Blur / Pitch)",
                "• HSV Appearance Re-ID",
                "• Farneback Crowd Flow + ETA",
                "• Night CLAHE / Thermal LUT",
                "• By-Default RAM Blur",
            ],
        },
        {
            "x": 26.8, "w": 21.5, "color": TEAL, "title": "2. FASTAPI GATEWAY",
            "sub": "Modular APIRouter Architecture",
            "items": [
                "• auth / missions / forensics / media",
                "• GPS Spoofing Kinematic Guard",
                "• 10s Alert Deduplication",
                "• Magic-Byte & Size Hardening",
                "• Rate Limiting & JWT RBAC",
                "• Live Webcam / RTSP (3s Guard)",
            ],
        },
        {
            "x": 51.6, "w": 21.5, "color": AMBER, "title": "3. VAULT & DISPATCH",
            "sub": "Forensic & Legal Compliance",
            "items": [
                "• SQLite Persistence (garudasense.db)",
                "• BSA-2023 Sec 63(4) Merkle Vault",
                "• Tamper-Proof Court PDF + AAR",
                "• Dial-112 OASIS CAP v1.2 XML",
                "• Haversine FRV / 2W Routing",
                "• DPDP Unsealed PII Purge",
            ],
        },
        {
            "x": 76.4, "w": 21.5, "color": CRIMSON, "title": "4. TGICCC CONSOLE",
            "sub": "3-Zone React + MapLibre UI",
            "items": [
                "• 50/50 Live Feed + GIS Radar",
                "• Tabular Monospace Telemetry",
                "• HITL Confirm-Before-Dispatch",
                "• Cross-Drone Handover (UAV-02)",
                "• 4G Low-BW (<6 kB/s) Toggle",
                "• Operator Hotkeys (F/G/L/V/R/M)",
            ],
        },
    ]

    for idx, t in enumerate(tiers):
        box = patches.FancyBboxPatch(
            (t["x"], 4), t["w"], 34,
            boxstyle="round,pad=0.6,rounding_size=1.2",
            facecolor=CARD, edgecolor=t["color"], linewidth=2.0,
        )
        ax.add_patch(box)
        hdr = patches.FancyBboxPatch(
            (t["x"], 31.8), t["w"], 6.2,
            boxstyle="round,pad=0.6,rounding_size=1.0",
            facecolor=t["color"], edgecolor=t["color"], linewidth=1.0,
        )
        ax.add_patch(hdr)
        ax.text(t["x"] + t["w"] / 2, 35.6, t["title"], color="#0B1220", fontsize=9.8, fontweight="bold", ha="center", va="center")
        ax.text(t["x"] + t["w"] / 2, 33.0, t["sub"], color="#0B1220", fontsize=7.6, fontweight="bold", ha="center", va="center")

        y_pos = 27.6
        for item in t["items"]:
            ax.text(t["x"] + 0.9, y_pos, item, color=TEXT, fontsize=8.0, ha="left", va="center")
            y_pos -= 3.9

        if idx < len(tiers) - 1:
            ax.annotate(
                "",
                xy=(tiers[idx + 1]["x"] - 0.5, 21),
                xytext=(t["x"] + t["w"] + 0.5, 21),
                arrowprops=dict(arrowstyle="-|>,head_width=0.5,head_length=0.7", color=CYAN, lw=2.2),
            )

    ax.text(50, 41.8, "GarudaSense — End-to-End Edge-to-TGICCC Tactical Architecture", color=TEXT, fontsize=13, fontweight="bold", ha="center")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "diagram_architecture.png", dpi=300, facecolor=BG)
    plt.close(fig)


if __name__ == "__main__":
    make_fps_chart()
    make_bandwidth_chart()
    make_visdrone_chart()
    make_architecture_diagram()
    print("Generated 4 tactical visuals in", OUT_DIR)
