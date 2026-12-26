import sys

cp = "ErbiumClient/ErbiumClient/Private/Client.cpp"
s = open(cp, encoding="utf-8").read()

if "MIRROR_EVERY_TICK" in s:
    print("ja aplicado")
    sys.exit(0)

old = "            PollCheckBox();"
if old not in s:
    print("ancora PollCheckBox nao encontrada")
    sys.exit(1)

s = s.replace(old, old + "\n            MirrorRecordState(); // MIRROR_EVERY_TICK", 1)

old2 = '        printf("[AutoRunKM] toggle pela opcao = %d\\n", g_bSprintByDefault ? 1 : 0);'
if old2 in s:
    s = s.replace(old2, old2 + "\n        MirrorRecordState();", 1)
else:
    print("aviso: linha do toggle nao encontrada para espelho imediato")

open(cp, "w", encoding="utf-8").write(s)
print("Client.cpp atualizado (mirror2)")
