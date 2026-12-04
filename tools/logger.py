import argparse, sys, time
import serial

ap = argparse.ArgumentParser()
ap.add_argument("--port", required=True)
ap.add_argument("--baud", type=int, default=115200)
ap.add_argument("--out", required=True)
ap.add_argument("--cmd", action="append", default=[], help="comando enviado antes do 'go' (repetivel)")
ap.add_argument("--timeout", type=float, default=7200, help="tempo maximo de captura [s]")
args = ap.parse_args()

ser = serial.Serial(args.port, args.baud, timeout=0.2)
print("Aguardando '# READY' (a placa reinicia ao abrir a porta)...")
t0 = time.time(); ready = False
while time.time() - t0 < 10 and not ready:
    ln = ser.readline().decode("utf-8", errors="ignore").strip()
    if ln.startswith("# READY"):
        ready = True
if not ready:
    print("Aviso: '# READY' nao recebido; seguindo mesmo assim (aperte EN na placa se nada acontecer).")

for c in args.cmd + ["go"]:
    ser.write((c + "\n").encode()); time.sleep(0.3)
    print("enviado:", c)

n = 0; t0 = time.time()
with open(args.out, "w", newline="") as f:
    try:
        while time.time() - t0 < args.timeout:
            ln = ser.readline().decode("utf-8", errors="ignore").strip()
            if not ln:
                continue
            if ln.startswith("# READY") or ln.startswith("# OK") or ln.startswith("# CFG") or ln.startswith("#") or ln.startswith("k,") or ln[0].isdigit():
                f.write(ln + "\n"); f.flush()
            if ln[0].isdigit():
                n += 1
                if n % 30 == 0: print(f"{n} amostras  ({ln.split(',')[4]} s)", end="\r")
            if ln.startswith("# END"):
                print("\nFim:", ln); break
    except KeyboardInterrupt:
        ser.write(b"stop\n"); time.sleep(0.5); print("\nInterrompido (stop enviado).")
ser.close()
print("Arquivo salvo em", args.out, "-", n, "amostras")