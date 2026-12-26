import sys

cp = "ErbiumClient/ErbiumClient/Private/Client.cpp"
s = open(cp, encoding="utf-8").read()

if "F9_CLEAN" in s:
    print("ja aplicado")
    sys.exit(0)

old = ("            if (f9Now && !f9Down)\n"
       "                DiagWidgets();\n"
       "                DiagRowChildren();\n"
       "f9Down = f9Now;")

new = ("            if (f9Now && !f9Down) // F9_CLEAN\n"
       "            {\n"
       "                DiagWidgets();\n"
       "            }\n"
       "            f9Down = f9Now;")

if old in s:
    s = s.replace(old, new, 1)
    print("bloco F9 corrigido")
else:
    print("ancora do F9 nao encontrada")

# remover declaracoes nao usadas
for decl in ["    const SDK::UObject* g_SprintCheck = nullptr;\n",
             "    bool  g_bLastCheck = false;\n",
             "    bool  g_bHaveCheck = false;\n"]:
    if decl in s:
        s = s.replace(decl, "", 1)

open(cp, "w", encoding="utf-8").write(s)
print("Client.cpp atualizado")
