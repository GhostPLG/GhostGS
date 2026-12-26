import sys

cp = "ErbiumClient/ErbiumClient/Private/Client.cpp"
s = open(cp, encoding="utf-8").read()

if "rec mudou" in s:
    print("ja aplicado")
    sys.exit(0)

anchor = "                const uint8 rec = (*recPtr) != 0 ? 1 : 0;"
if anchor not in s:
    print("ancora nao encontrada")
    sys.exit(1)

diag = (anchor + "\n"
        "                static uint8 lastLoggedRec = 255;\n"
        "                if (rec != lastLoggedRec)\n"
        "                {\n"
        "                    lastLoggedRec = rec;\n"
        '                    printf("[AutoRunKM] rec mudou = %d (estado=%d)\\n", (int)rec, g_bSprintByDefault ? 1 : 0);\n'
        "                }")

s = s.replace(anchor, diag, 1)
open(cp, "w", encoding="utf-8").write(s)
print("Client.cpp atualizado (diag rec)")
