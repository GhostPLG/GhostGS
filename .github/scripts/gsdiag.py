import os

files = [
    "Erbium/FortniteGame/Private/FortGameMode.cpp",
    "Erbium/FortniteGame/Private/FortPlayerControllerAthena.cpp",
    "Erbium/FortniteGame/Private/BattleRoyaleGamePhaseLogic.cpp",
]
needles = ["eligibleSurvivors", "outlived opponents", "ProgressOutlivedObjectives", "ProgressPlacementObjectives"]

out = []
for f in files:
    if not os.path.exists(f):
        out.append("MISSING " + f)
        continue
    lines = open(f, encoding="utf-8", errors="ignore").read().splitlines()
    for i, line in enumerate(lines):
        if any(n in line for n in needles):
            start = max(0, i - 60)
            end = min(len(lines), i + 50)
            block = "\n".join("%d: %s" % (j + 1, lines[j]) for j in range(start, end))
            out.append("=== %s:%d ===\n%s" % (f, i + 1, block))

open("gsdiag.md", "w", encoding="utf-8").write("\n\n".join(out)[:180000])
print("gsdiag.md escrito, blocos:", len(out))
