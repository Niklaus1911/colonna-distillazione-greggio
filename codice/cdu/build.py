"""Rigenera e controlla tutto il progetto: python -m cdu.build [--rapido]. Ogni fase usa al suo interno al massimo 4 processi."""
import subprocess
import sys
import time

# (moduli eseguiti insieme); le fasi pesanti restano in sequenza per non superare la RAM (circa 16 GB)
PHASES = [["mechanical", "docs", "cutting"], ["drawings"], ["bom"], ["check3d"], ["clash"], ["export3d"], ["render"], ["web"]]


def main():
    fast = "--rapido" in sys.argv
    bad = []
    for ph in PHASES[:3] if fast else PHASES:
        t = time.time()
        ps = [(m, subprocess.Popen([sys.executable, "-m", f"cdu.{m}"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)) for m in ph]
        for m, p in ps:
            out = p.communicate()[0].strip().splitlines()
            print(f"[{'ok' if p.returncode == 0 else 'ERRORE'}] {m}: {out[-1] if out else ''}")
            if p.returncode:
                bad.append(m)
                print("\n".join(out[-15:]))
        print(f"    {time.time() - t:.0f} s")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
