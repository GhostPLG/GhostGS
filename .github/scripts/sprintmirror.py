import sys

cp = "ErbiumClient/ErbiumClient/Private/Client.cpp"
s = open(cp, encoding="utf-8").read()

if "g_bLastRec" in s:
    print("ja aplicado")
    sys.exit(0)

decl_anchor = "    bool  g_bSprintByDefault = false;"
if decl_anchor not in s:
    print("ancora da declaracao nao encontrada")
    sys.exit(1)

s = s.replace(decl_anchor, decl_anchor + "\n    uint8 g_bLastRec = 0;", 1)

call_anchor = "            ApplySprintByDefault(GetLocalPlayerController());"
if call_anchor not in s:
    print("ancora do ApplySprintByDefault nao encontrada")
    sys.exit(1)

mirror = r'''            if (g_Record)
            {
                uint8* recPtr = (uint8*)g_Record + kOffRecordInvert;
                const uint8 rec = (*recPtr) != 0 ? 1 : 0;

                if (rec != g_bLastRec)
                {
                    g_bLastRec = rec;
                    if ((rec != 0) != g_bSprintByDefault)
                    {
                        g_bSprintByDefault = (rec != 0);
                        SaveSprintPref();
                        printf("[AutoRunKM] toggle UI = %d\n", g_bSprintByDefault ? 1 : 0);
                    }
                }

                const uint8 want = g_bSprintByDefault ? 1 : 0;
                if (rec != want)
                {
                    *recPtr = want;
                    g_bLastRec = want;
                }
            }

'''

s = s.replace(call_anchor, mirror + call_anchor, 1)
open(cp, "w", encoding="utf-8").write(s)
print("Client.cpp atualizado (espelho no record)")
