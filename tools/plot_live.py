"""Captura serial + grafico em tempo real (para o video do Trabalho 4).
Abre a porta (a placa reinicia), envia os comandos, inicia o ensaio ('go'), grava o CSV e atualiza um grafico a cada amostra.
Uso:  python tools/plot_live.py --port COM3 --out ensaio_video.csv --cmd m0 --cmd n0.05 --cmd s20 --cmd L500 --echo
Requer: pip install pyserial matplotlib   (feche o Serial Monitor do PlatformIO antes)"""
import argparse, sys, time
import serial
import matplotlib.pyplot as plt

ap = argparse.ArgumentParser()
ap.add_argument("--port", required=True); ap.add_argument("--baud", type=int, default=115200)
ap.add_argument("--out", required=True); ap.add_argument("--cmd", action="append", default=[])
ap.add_argument("--timeout", type=float, default=7200); ap.add_argument("--no-show", action="store_true", help="nao abre janela (teste)")
ap.add_argument("--echo", action="store_true", help="mostra no terminal cada linha recebida (util para o video)")
args = ap.parse_args()

ser = serial.Serial(args.port, args.baud, timeout=0.2)
print("Aguardando '# READY' (a placa reinicia ao abrir a porta)...")
t0 = time.time(); ready = False
while time.time() - t0 < 10 and not ready:
    ln = ser.readline().decode("utf-8", errors="ignore").strip()
    ready = ln.startswith("# READY")
for c in args.cmd + ["go"]:
    ser.write((c + "\n").encode()); time.sleep(0.3); print("enviado:", c)

if not args.no_show: plt.ion()
fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
L_r, = a1.plot([], [], "k:", label="referência r(t)")
L_m, = a1.plot([], [], ".", color="orange", ms=3, label="saída medida (sensor virtual)")
L_y, = a1.plot([], [], "r-", lw=1.6, label="saída real da planta virtual")
L_c, = a2.plot([], [], "g--", lw=1.2, label="μ pedido")
L_u, = a2.plot([], [], "b-", lw=1.4, label="μ aplicado (atuador)")
a2.axhline(-0.5, color="k", lw=0.8); a2.axhline(0.5, color="k", lw=0.8)
a1.set_ylabel("θ(t) = T(t) − T0 [°C]"); a2.set_ylabel("μ(t) [-]"); a2.set_xlabel("Tempo [s]")
a1.legend(loc="lower right", fontsize=8); a2.legend(loc="lower right", fontsize=8); a1.grid(alpha=.3); a2.grid(alpha=.3)
txt = a1.text(0.30, 0.30, "", transform=a1.transAxes, va="top", fontsize=9, family="monospace", bbox=dict(fc="white", ec="gray", alpha=0.85))
fig.suptitle("ESP32 — PI digital em malha fechada (dados recebidos pela serial)")
T, R, M, Y, C, U = [], [], [], [], [], []
n = 0; t0 = time.time()
with open(args.out, "w", newline="") as f:
    while time.time() - t0 < args.timeout:
        ln = ser.readline().decode("utf-8", errors="ignore").strip()
        if not ln: 
            if not args.no_show: plt.pause(0.01)
            continue
        if ln.startswith("#") or ln.startswith("k,") or ln[0].isdigit():
            f.write(ln + "\n"); f.flush()
            if args.echo: print(ln)
        if ln[0].isdigit():
            v = ln.split(",")
            if len(v) < 14: continue
            T.append(float(v[4])); R.append(float(v[5])); M.append(float(v[6])); Y.append(float(v[11])); C.append(float(v[8])); U.append(float(v[9])); n += 1
            for line, d in ((L_r, R), (L_m, M), (L_y, Y), (L_c, C), (L_u, U)): line.set_data(T, d)
            for a in (a1, a2): a.relim(); a.autoscale_view()
            txt.set_text("k = %s   t_us = %s\nexec = %s us   r = %.2f   saída = %.3f   μ = %.3f" % (v[0], v[1], v[3], R[-1], Y[-1], U[-1]))
            if not args.no_show: plt.pause(0.001)
        if ln.startswith("# END"):
            print("\nFim:", ln); break
fig.savefig(args.out.replace(".csv", "_grafico.png"), dpi=150)
print("Arquivo:", args.out, "-", n, "amostras; grafico:", args.out.replace(".csv", "_grafico.png"))
if not args.no_show: plt.ioff(); plt.show()
