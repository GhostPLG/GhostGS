import sys

cp = "ErbiumClient/ErbiumClient/Private/Client.cpp"
s = open(cp, encoding="utf-8").read()

if "diag row kids" in s:
    print("ja aplicado")
    sys.exit(0)

old_log = '        printf("[AutoRunKM] sprint row=%p check=%p\\n", g_SprintRow, g_SprintCheck);'
if old_log not in s:
    print("ancora do printf nao encontrada")
    sys.exit(1)

new_log = '''        static const SDK::UObject* lastRow = nullptr;
        const SDK::UObject* prevRow = lastRow;
        lastRow = g_SprintRow;
        if (g_SprintRow != prevRow)
            printf("[AutoRunKM] sprint row=%p check=%p\\n", g_SprintRow, g_SprintCheck);'''

s = s.replace(old_log, new_log, 1)

func = '''    void DiagRowChildren()
    {
        printf("[AutoRunKM] === diag row kids ===\\n");
        if (!g_SprintRow) { printf("[AutoRunKM] diag row: sem row\\n"); return; }
        const int32 total = SDK::TUObjectArray::Num();
        int32 n = 0;
        for (int32 i = 0; i < total && n < 80; i++)
        {
            const SDK::UObject* obj = SDK::TUObjectArray::GetObjectByIndex(i);
            if (!obj || !obj->Class) continue;
            const SDK::UObject* o = obj->Outer;
            bool isChild = false;
            for (int d = 0; d < 8 && o; d++)
            {
                if (o == g_SprintRow) { isChild = true; break; }
                o = o->Outer;
            }
            if (!isChild) continue;
            auto cls = obj->Class->Name.ToString();
            auto nm = obj->Name.ToString();
            printf("[AutoRunKM] kid %p class=%s name=%s\\n", obj, cls.c_str(), nm.c_str());
            n++;
        }
        printf("[AutoRunKM] === fim kids (%d) ===\\n", n);
    }

'''

anchor = "    void DiagWidgets()"
if anchor not in s:
    print("ancora DiagWidgets nao encontrada")
    sys.exit(1)
s = s.replace(anchor, func + anchor, 1)

call_anchor = "                DiagWidgets();"
if call_anchor not in s:
    print("ancora chamada DiagWidgets nao encontrada")
    sys.exit(1)
s = s.replace(call_anchor, "                DiagWidgets();\n                DiagRowChildren();", 1)

open(cp, "w", encoding="utf-8").write(s)
print("Client.cpp atualizado (diag row kids)")
