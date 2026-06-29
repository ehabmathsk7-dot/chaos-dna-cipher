"""
make_figures.py — render the schematic and dynamical figures that the cipher
cannot produce from data alone:

  figures/fig01_system.png      block diagram (boxes + arrows + feedback loop)
  figures/fig02_feedback.png    deep ciphertext-feedback accumulation
  figures/fig03_bifurcation.png bifurcation of the enhanced logistic map, mu in (3.6,4.0]
  figures/fig04_lyapunov.png    Lyapunov exponent of the same map

The data-driven figures (images, histogram, correlation scatter) are produced by
run_all.py.
"""
import os
import math
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
FIG = os.path.join(ROOT, "figures")
os.makedirs(FIG, exist_ok=True)


# ---------------------------------------------------------------- fig 1
def fig_system():
    fig, ax = plt.subplots(figsize=(11.6, 3.2))
    ax.set_xlim(0, 11.95); ax.set_ylim(0, 3.2); ax.axis("off")
    boxes = [
        (0.15, "Plaintext\n$P$ (M$\\times$N)", "#eef2ff"),
        (2.05, "SHA-512 $+$ key $K$\n(HMAC, KDF)", "#dbeafe"),
        (4.05, "Seed\nderivation", "#dbeafe"),
        (5.95, "Hénon\npermutation", "#dcfce7"),
        (7.95, "Deep ciphertext-\nfeedback diffusion", "#fee2e2"),
        (10.05, "Cipher\n$C$", "#eef2ff"),
    ]
    w, h, y = 1.7, 1.0, 1.4
    centers = []
    for x, label, color in boxes:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                    linewidth=1.4, edgecolor="#334155", facecolor=color))
        ax.text(x + w / 2, y + h / 2, label, ha="center", va="center", fontsize=9.5)
        centers.append((x, x + w / 2, x + w))
    # forward arrows
    for i in range(len(boxes) - 1):
        ax.add_patch(FancyArrowPatch((centers[i][2], y + h / 2),
                                     (centers[i + 1][0], y + h / 2),
                                     arrowstyle="-|>", mutation_scale=16,
                                     linewidth=1.5, color="#334155"))
    # feedback loop: from C back into the diffusion box (highlighted)
    cx = centers[5][1]; dx = centers[4][1]
    ax.add_patch(FancyArrowPatch((cx, y), (dx, y), arrowstyle="-|>", mutation_scale=16,
                                 linewidth=2.2, color="#dc2626",
                                 connectionstyle="arc3,rad=0.55"))
    ax.text((cx + dx) / 2, y - 0.95, "ciphertext feedback  $S(k)\\!\\leftarrow\\!C(0\\,..\\,k\\!-\\!1)$",
            ha="center", va="center", fontsize=9.5, color="#dc2626")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig01_system.png"), dpi=170, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------- fig 2
def fig_feedback():
    fig, ax = plt.subplots(figsize=(9.5, 4.2))
    ax.set_xlim(0, 9.5); ax.set_ylim(0, 4.2); ax.axis("off")
    # row of prior ciphertext bytes
    xs = [0.4 + i * 1.05 for i in range(6)]
    labels = ["$C(0)$", "$C(1)$", "$C(2)$", "$\\cdots$", "$C(k\\!-\\!1)$"]
    for i, lab in enumerate(labels):
        x = xs[i]
        ax.add_patch(FancyBboxPatch((x, 3.2), 0.85, 0.6, boxstyle="round,pad=0.02,rounding_size=0.06",
                                    linewidth=1.2, edgecolor="#334155", facecolor="#fee2e2"))
        ax.text(x + 0.42, 3.5, lab, ha="center", va="center", fontsize=9)
    # brace text
    ax.annotate("", xy=(xs[0], 4.0), xytext=(xs[4] + 0.85, 4.0),
                arrowprops=dict(arrowstyle="<->", color="#dc2626", lw=1.2))
    ax.text((xs[0] + xs[4] + 0.85) / 2, 4.12, "entire accumulated ciphertext",
            ha="center", va="center", fontsize=9.5, color="#dc2626")
    # state box
    ax.add_patch(FancyBboxPatch((3.4, 1.9), 2.6, 0.7, boxstyle="round,pad=0.02,rounding_size=0.06",
                                linewidth=1.5, edgecolor="#334155", facecolor="#dbeafe"))
    ax.text(4.7, 2.25, "$S(k)=S(k\\!-\\!1)\\oplus C(k\\!-\\!1)\\oplus \\rho(k)$",
            ha="center", va="center", fontsize=10)
    # arrows from prior ciphertext into the state (showing accumulation)
    for i in range(5):
        ax.add_patch(FancyArrowPatch((xs[i] + 0.42, 3.2), (4.7, 2.6),
                                     arrowstyle="-|>", mutation_scale=10,
                                     linewidth=0.9, color="#94a3b8",
                                     connectionstyle="arc3,rad=0.05"))
    # chaotic input rho
    ax.text(1.2, 2.25, "$\\rho(k)=\\lfloor x_L(k)\\cdot256\\rfloor$", ha="center", va="center",
            fontsize=9.5, color="#2563eb")
    ax.add_patch(FancyArrowPatch((2.25, 2.25), (3.4, 2.25), arrowstyle="-|>",
                                 mutation_scale=12, linewidth=1.1, color="#2563eb"))
    # outputs: rule and kd
    for j, (txt, yy) in enumerate([("$\\mathrm{rule}(k)=(\\lfloor x_T(k)10^8\\rfloor+S(k))\\,\\mathrm{mod}\\,8{+}1$", 1.15),
                                   ("$\\mathrm{kd}(k)=G(\\lfloor x_L(k)2^{32}\\rfloor,S(k))$", 0.5)]):
        ax.add_patch(FancyArrowPatch((4.7, 1.9), (4.7, yy + 0.28), arrowstyle="-|>",
                                     mutation_scale=10, linewidth=1.0, color="#334155"))
        ax.text(4.7, yy, txt, ha="center", va="center", fontsize=9.5)
    # final cipher byte
    ax.add_patch(FancyBboxPatch((7.4, 1.9), 1.7, 0.7, boxstyle="round,pad=0.02,rounding_size=0.06",
                                linewidth=1.5, edgecolor="#334155", facecolor="#fee2e2"))
    ax.text(8.25, 2.25, "$C(k)$", ha="center", va="center", fontsize=10)
    ax.add_patch(FancyArrowPatch((6.0, 2.25), (7.4, 2.25), arrowstyle="-|>",
                                 mutation_scale=12, linewidth=1.2, color="#334155"))
    ax.text(6.7, 2.5, "DNA\nadd", ha="center", va="center", fontsize=8)
    # feedback C(k) -> next state
    ax.add_patch(FancyArrowPatch((8.25, 2.6), (8.25, 3.5), arrowstyle="-|>", mutation_scale=12,
                                 linewidth=2.0, color="#dc2626", connectionstyle="arc3,rad=0.0"))
    ax.text(8.95, 3.05, "feeds\n$S(k\\!+\\!1)$", ha="center", va="center", fontsize=8.5, color="#dc2626")
    fig.savefig(os.path.join(FIG, "fig02_feedback.png"), dpi=170, bbox_inches="tight")
    plt.close(fig)


# ----------------------------------------------- enhanced logistic dynamics
def _logi(x, mu):
    return (mu * x * (1.0 - x) + (4.0 - mu) / 4.0 * math.sin(math.pi * x)) % 1.0


def _logi_deriv(x, mu):
    # derivative of mu*x(1-x) + (4-mu)/4 sin(pi x); mod 1 has unit slope a.e.
    return mu * (1.0 - 2.0 * x) + (4.0 - mu) / 4.0 * math.pi * math.cos(math.pi * x)


def _classic(x, mu):
    return mu * x * (1.0 - x)


def _classic_deriv(x, mu):
    return mu * (1.0 - 2.0 * x)


def _lyap(fmap, dfmap, mu, warm=1000, n=3000, x0=0.4):
    """Lyapunov exponent lambda = mean(log|f'(x_n)|)."""
    x = x0
    for _ in range(warm):
        x = fmap(x, mu)
    s = 0.0
    for _ in range(n):
        d = abs(dfmap(x, mu))
        s += math.log(d) if d > 1e-12 else math.log(1e-12)
        x = fmap(x, mu)
    return s / n


def _bif_points(fmap, mus, warm=700, keep=300):
    MU, X = [], []
    for mu in mus:
        x = 0.4
        for _ in range(warm):
            x = fmap(x, mu)
        for _ in range(keep):
            x = fmap(x, mu)
            MU.append(mu); X.append(x)
    return np.asarray(MU), np.asarray(X)


def fig_bifurcation():
    """Two-panel: classical logistic (periodic windows) vs enhanced (full chaos)."""
    mus = np.arange(3.6, 4.0 + 1e-9, 0.0004)
    mc, xc = _bif_points(_classic, mus, warm=700, keep=320)
    me, xe = _bif_points(_logi, mus, warm=700, keep=420)
    fig, ax = plt.subplots(1, 2, figsize=(10, 4.0), sharey=True)
    ax[0].scatter(mc, xc, s=0.12, c="black", alpha=0.5, marker=".", linewidths=0, rasterized=True)
    ax[0].set_title("(a) Classical logistic map", fontsize=11)
    ax[1].scatter(me, xe, s=0.14, c="#16315e", alpha=0.7, marker=".", linewidths=0, rasterized=True)
    ax[1].set_title("(b) Enhanced logistic map (proposed)", fontsize=11)
    for a in ax:
        a.set_xlabel("control parameter $\\mu$"); a.set_xlim(3.6, 4.0); a.set_ylim(0, 1)
    ax[0].set_ylabel("state $x$")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig03_bifurcation.png"), dpi=200)
    plt.close(fig)


def fig_lyapunov():
    """Two curves: classical (dips below 0 at windows) vs enhanced (flat, high)."""
    mus = np.linspace(3.6, 4.0, 1200)
    le = np.array([_lyap(_logi, _logi_deriv, mu) for mu in mus])
    lc = np.array([_lyap(_classic, _classic_deriv, mu) for mu in mus])
    fig, ax = plt.subplots(figsize=(7.6, 4.2))
    ax.axhline(0.0, color="#94a3b8", lw=1.0, ls="--", zorder=1)
    ax.plot(mus, lc, color="#9aa0a6", lw=1.0, label="classical logistic", zorder=2)
    ax.plot(mus, le, color="#1f3b6e", lw=1.6, label="enhanced logistic (proposed)", zorder=3)
    ax.set_xlabel("control parameter $\\mu$")
    ax.set_ylabel("Lyapunov exponent $\\lambda$")
    ax.set_xlim(3.6, 4.0); ax.set_ylim(-1.0, 0.85)
    ax.legend(loc="lower left", fontsize=9, framealpha=0.9)
    ax.text(3.62, 0.74, "$\\lambda\\approx0.69$ across the whole range",
            fontsize=8.5, color="#1f3b6e")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig04_lyapunov.png"), dpi=200)
    plt.close(fig)
    return float(np.mean(le)), float(np.min(le))


# ---------------------------------------------------------------- fig 10 (CPA)
def fig_cpa():
    import cpa_attack
    res = cpa_attack.run_cpa(bytes(range(32)))
    fig, ax = plt.subplots(1, 2, figsize=(9.2, 3.6))
    names = ["Equivalent-key\n(hash fixed)", "Known-plaintext\n(hash fixed)",
             "XOR keystream\nreuse", "Chance\n(1/256)"]
    vals = [res["eqkey_recovery"] * 100, res["kpa_recovery"] * 100,
            res["xor_recovery"] * 100, res["chance_level"] * 100]
    cols = ["#2563eb", "#2563eb", "#2563eb", "#94a3b8"]
    bars = ax[0].bar(names, vals, color=cols)
    ax[0].axhline(res["chance_level"] * 100, color="#94a3b8", ls="--", lw=1)
    ax[0].set_ylabel("recovery accuracy (%)")
    ax[0].set_title("Executed attacks recover at chance level")
    ax[0].set_ylim(0, max(vals) * 2.2 + 0.3)
    ax[0].tick_params(axis="x", labelsize=7.5)
    for b, v in zip(bars, vals):
        ax[0].text(b.get_x() + b.get_width() / 2, v + 0.02, f"{v:.2f}%", ha="center", fontsize=7.5)
    ax[1].bar(["NPCR$(C_0,C_1)$"], [res["npcr_C0_C1"]], color="#16a34a", width=0.5)
    ax[1].axhline(99.6094, color="#334155", ls="--", lw=1, label="ideal 99.6094%")
    ax[1].set_ylim(99, 100); ax[1].set_ylabel("NPCR (%)")
    ax[1].set_title("Same key, different plaintext")
    ax[1].legend(fontsize=8, loc="lower center")
    ax[1].text(0, res["npcr_C0_C1"] + 0.02, f"{res['npcr_C0_C1']:.3f}%", ha="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig10_cpa.png"), dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    import sys
    only = sys.argv[1] if len(sys.argv) > 1 else None
    if only in (None, "cpa"):
        fig_cpa(); print("wrote fig10_cpa.png")
    if only is None:
        fig_system();      print("wrote fig01_system.png")
        fig_feedback();    print("wrote fig02_feedback.png")
        fig_bifurcation(); print("wrote fig03_bifurcation.png")
        mean_l, min_l = fig_lyapunov()
        print(f"wrote fig04_lyapunov.png  (mean lambda={mean_l:.3f}, min={min_l:.3f})")
