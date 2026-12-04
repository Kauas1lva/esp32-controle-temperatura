"""Ensaio de anti-windup (degrau de 5 C que satura o atuador): compara anti-windup ligado x desligado.
Reconstroi o estado do integrador com uma replica em Python do algoritmo de control_core.h (mesmo gerador de ruido),
valida a replica contra os registros do ESP32 e gera a figura fig_antiwindup.png.
Uso: python analise_antiwindup.py ensaio_aw_on.csv ensaio_aw_off.csv"""
import sys, math
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

RTH, CTH, KF, TA, T0, U0 = 40/9, 305.0, 0.375, 25.0, 65.0, 0.5
TAU = RTH*CTH; KG = -KF*RTH*(T0-TA); KP = TAU/(-KG*100.0); KI = KP/TAU; Q = 0.0625; LIM = 0.5

class Rng:
    def __init__(self): self.s = 2463534242
    def nxt(self):
        s = self.s; s ^= (s << 13) & 0xFFFFFFFF; s ^= s >> 17; s ^= (s << 5) & 0xFFFFFFFF; self.s = s; return s
    def uni(self): return (self.nxt() + 1.0) / 4294967297.0
    def gauss(self):
        u1, u2 = self.uni(), self.uni(); return math.sqrt(-2.0*math.log(u1))*math.cos(6.283185307179586*u2)

def replica(aw, dr=5.0, T=1500.0, Ts=2.0, tstep=60.0):
    n = int(T/Ts)+1; a = math.exp(-Ts/TAU); b = KG*(1-a); k2 = KI*Ts/2
    x = xp = I = ep = 0.0; rng = Rng(); y = np.zeros(n); Is = np.zeros(n)
    for k in range(n):
        r = dr if k*Ts >= tstep else 0.0
        Tabs = min(max(T0 + xp + 0.05*rng.gauss(), -55.0), 125.0); Tabs = math.floor(Tabs/Q + 0.5)*Q
        e = r - (Tabs - T0); dI = k2*(e + ep); In = I + dI; mc = -(KP*e + In); ms = min(max(mc, -LIM), LIM); sat = abs(mc) > LIM
        if not (aw and sat and ((mc < 0 and dI > 0) or (mc > 0 and dI < 0))): I = In
        ep = e; u = math.floor((U0 + ms)*1023 + 0.5)/1023; mu = u - U0; y[k] = x; Is[k] = I; xp = x; x = a*x + b*mu
    return y, Is

def load(p):
    rows = []; hdr = None
    for ln in open(p, encoding="utf-8", errors="ignore"):
        ln = ln.strip()
        if ln.startswith("k,"): hdr = ln.split(",")
        elif ln and not ln.startswith("#"):
            try: rows.append([float(v) for v in ln.split(",")])
            except ValueError: pass
    D = np.array(rows); return {h: D[:, i] for i, h in enumerate(hdr)}

E = {"on": load(sys.argv[1]), "off": load(sys.argv[2])}; R = {"on": replica(True), "off": replica(False)}
dr = 5.0
fig, axs = plt.subplots(3, 1, figsize=(9, 9.5))
cor = {"on": "#2F5496", "off": "#C00000"}; nome = {"on": "anti-windup ligado", "off": "anti-windup desligado"}
for k in ("on", "off"):
    t = E[k]["t_s"]; y = E[k]["theta_true"]; sat = E[k]["sat"] > 0
    print("%-22s replica x ESP32 (theta_true): RMS = %.5f C, max = %.5f C | saturacao: %d amostras (%.0f s), t = %.0f a %.0f s | mu_cmd min = %.3f | pico de theta = %.4f C" % (
        nome[k], np.sqrt(np.mean((R[k][0][:len(y)]-y)**2)), np.max(np.abs(R[k][0][:len(y)]-y)), sat.sum(), sat.sum()*2, t[sat][0], t[sat][-1], E[k]["mu_cmd"].min(), y.max()))
    I = R[k][1]; print("%-22s integrador: ao fim da saturacao = %.4f ; maximo = %.4f ; em t = 1500 s = %.4f (valor final teorico %.4f)" % ("", I[np.where(sat)[0][-1]], I.max(), I[-1], dr/(-KG)))
    axs[0].plot(t, y, color=cor[k], lw=1.8, label=nome[k])
    axs[1].plot(t, E[k]["mu_cmd"], color=cor[k], lw=1.3, label="mu pedido, " + nome[k])
    axs[2].plot(t, I[:len(t)], color=cor[k], lw=1.8, label=nome[k])
axs[0].axhline(dr, color="k", ls=":", lw=1); axs[0].axhspan(0.98*dr, 1.02*dr, color="#E2EFDA", alpha=0.6, label="faixa de ±2% da referência")
axs[0].set_ylabel("theta real [C]"); axs[0].set_title("(a) Saída real da planta virtual, degrau de 5 C (ampliação de 4,5 a 5,2 C)", fontsize=10); axs[0].legend(fontsize=8, loc="lower right")
axs[0].set_ylim(4.5, 5.2)
axs[1].axhline(-LIM, color="k", lw=1); axs[1].set_xlim(0, 400); axs[1].set_ylabel("mu pedido [-]"); axs[1].set_title("(b) Comando pedido (o aplicado fica limitado a -0,5; faixa de 0 a 400 s)", fontsize=10); axs[1].legend(fontsize=8)
axs[2].axhline(dr/(-KG), color="k", ls="--", lw=1, label="valor final teórico do integrador (0,075)"); axs[2].set_ylabel("integrador I [-]"); axs[2].set_xlabel("Tempo [s]")
axs[2].set_title("(c) Estado do integrador (reconstruído pela réplica em Python)", fontsize=10); axs[2].legend(fontsize=8)
for ax in axs: ax.grid(alpha=0.3)
fig.tight_layout(); fig.savefig("fig_antiwindup.png", dpi=170); print("figura salva: fig_antiwindup.png")
