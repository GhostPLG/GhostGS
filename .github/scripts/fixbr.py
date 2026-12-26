import sys

cp = "ErbiumClient/ErbiumClient/Private/Client.cpp"
s = open(cp, encoding="utf-8").read()

if "F9_BRACED" in s:
    print("ja aplicado")
    sys.exit(0)

old = ("            if (f9Now && !f9Down)\n"
       "                DiagWidgets();\n"
       "                DiagRowChildren();\n"
       "f9Down = f9Now;")

new = ("            if (f9Now && !f9Down) // F9_BRACED\n"
       "            {\n"
       "                DiagWidgets();\n"
       "                DiagRowChildren();\n"
       "            }\n"
       "            f9Down = f9Now;")

if old not in s:
    print("ancora do if F9 nao encontrada")
    sys.exit(1)
s = s.replace(old, new, 1)

s = s.replace("    const SDK::UObject* g_SprintCheck = nullptr;\n", "", 1)
s = s.replace("    bool  g_bLastCheck = false;\n", "", 1)
s = s.replace("    bool  g_bHaveCheck = false;\n", "", 1)

open(cp, "w", encoding="utf-8").write(s)
print("Client.cpp atualizado (chaves F9)")
