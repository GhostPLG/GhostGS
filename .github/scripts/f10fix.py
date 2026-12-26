import sys

cp = "ErbiumClient/ErbiumClient/Private/Client.cpp"
s = open(cp, encoding="utf-8").read()

if "f10Down = f10Now;" in s:
    print("ja aplicado")
    sys.exit(0)

old = "            if (f10Now && !f10Down)\nDiagTextRotator();\n"
if old not in s:
    print("ancora f10 nao encontrada")
    sys.exit(1)

new = ("            if (f10Now && !f10Down)\n"
       "            {\n"
       "                DiagTextRotator();\n"
       "            }\n"
       "            f10Down = f10Now;\n")

s = s.replace(old, new, 1)
open(cp, "w", encoding="utf-8").write(s)
print("Client.cpp atualizado (f10fix)")
