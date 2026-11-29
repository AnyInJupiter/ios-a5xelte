#!/usr/bin/env python3
"""herolte-battery.py - consumo por fase a partir dos logs do teste de energia (patch 0332 em diante).

Uso:  python3 tools/herolte-battery.py sleep2.txt [outro.txt ...]
Cada log precisa das linhas "HEROLTE POWER: ..." (uma por minuto). Funciona com o log completo ou filtrado.
Metrica confiavel: queda de mAh e de % por minuto. A corrente lida pelo gauge ("corrente do gauge") parece
subestimar o consumo real em ~35-40% neste aparelho; serve para comparar, nao como valor absoluto.
"""
import re, sys

SOC = re.compile(r"HEROLTE POWER: SoC (\d+) C \(.*Mongoose (up|down), screen (on|off)")
BAT = re.compile(r"HEROLTE POWER: battery (\d+)% (\d+) mV, (\d+) of (\d+) mAh, (-?\d+) mA now "
                 r"\((\d+) reads this minute: avg (-?\d+)")
GPU = re.compile(r"HEROLTE POWER: GPU domain (on|off) \(status (0x[0-9a-f]+)\), G3D_PLL (on|off) at (\d+) MHz; "
                 r"Mongoose at (\d+) MHz")

def parse(path):
    rows, cur = [], None
    for l in open(path, errors="replace"):
        m = SOC.search(l)
        if m:
            cur = {"soc": int(m.group(1)), "scr": m.group(3)}
            rows.append(cur); continue
        if cur is None:
            continue
        m = BAT.search(l)
        if m and "rem" not in cur:
            cur.update(pct=int(m.group(1)), mv=int(m.group(2)), rem=int(m.group(3)), gauge=int(m.group(7)))
            continue
        m = GPU.search(l)
        if m and "gpu" not in cur:
            cur.update(gpu="%s %s MHz" % (m.group(1), m.group(4)), mng=int(m.group(5)))
    return [r for r in rows if "rem" in r]

def phase(rows, skip=0):
    rows = rows[skip:]
    if len(rows) < 3:
        return None
    n = len(rows) - 1
    mah = (rows[0]["rem"] - rows[-1]["rem"]) / n
    pct = (rows[0]["pct"] - rows[-1]["pct"]) / n
    return dict(min=len(rows), mah=mah, ma=mah * 60, pcth=pct * 60,
                gauge=-sum(r["gauge"] for r in rows) / len(rows),
                soc=sum(r["soc"] for r in rows) / len(rows),
                gpu={r.get("gpu", "?") for r in rows}, mng={r.get("mng", 0) for r in rows})

def show(name, p):
    if not p:
        print("  %-22s poucos minutos" % name); return
    print("  %-22s %2d min | %5.1f mAh/min (~%4.0f mA) | %4.1f %%/h | gauge %4.0f mA | SoC %4.1f C | GPU %s | Mongoose %s" % (
        name, p["min"], p["mah"], p["ma"], p["pcth"], p["gauge"], p["soc"],
        "/".join(sorted(p["gpu"])), "/".join("%d" % x for x in sorted(p["mng"]) if x)))

def main():
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    for path in sys.argv[1:]:
        rows = parse(path)
        print("== %s: %d minutos de log" % (path, len(rows)))
        on = [r for r in rows if r["scr"] == "on"]
        off = [r for r in rows if r["scr"] == "off"]
        show("tela ligada (tudo)", phase(on, 1))
        show("tela apagada (sem 2 min)", phase(off, 2))
        if off:
            h = (off[-1]["pct"] - off[0]["pct"])
            print("  bateria %d%% -> %d%% durante a tela apagada (%d min)" % (off[0]["pct"], off[-1]["pct"], len(off)))
    if len(sys.argv) > 2:
        print("\nCompare a linha 'tela apagada': menos mAh/min = melhor.")

if __name__ == "__main__":
    main()
