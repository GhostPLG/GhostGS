import sys

cp = "ErbiumClient/ErbiumClient/Private/Client.cpp"
s = open(cp, encoding="utf-8").read()

if "apply revertido" in s:
    print("ja aplicado")
    sys.exit(0)

start = s.find("            static uint8 lastMirror = 255;")
end = s.find("            ApplySprintByDefault(GetLocalPlayerController());")
if start < 0 or end < 0 or end <= start:
    print("ancoras nao encontradas")
    sys.exit(1)

block = r'''            static uint8 lastMirror = 255;
            static uint8 prevRec = 255;
            static bool f8Down = false;

            const bool f8Now = (GetAsyncKeyState(VK_F8) & 0x8000) != 0;
            if (f8Now && !f8Down)
            {
                g_bSprintByDefault = !g_bSprintByDefault;
                SaveSprintPref();
                prevRec = 255;
                printf("[AutoRunKM] hotkey toggle = %d\n", g_bSprintByDefault ? 1 : 0);
            }
            f8Down = f8Now;

            if (g_Record)
            {
                uint8* recPtr = (uint8*)g_Record + kOffRecordInvert;
                uint8 want = g_bSprintByDefault ? 1 : 0;
                const uint8 rec = (*recPtr) != 0 ? 1 : 0;

                if (lastMirror == 255)
                {
                    if (rec != want) *recPtr = want;
                    lastMirror = want;
                }
                else if (rec != lastMirror)
                {
                    if (rec == prevRec)
                    {
                        *recPtr = want;
                        lastMirror = want;
                        prevRec = 255;
                        printf("[AutoRunKM] apply revertido (mantido=%d)\n", (int)want);
                    }
                    else
                    {
                        prevRec = want;
                        g_bSprintByDefault = (rec != 0);
                        SaveSprintPref();
                        want = g_bSprintByDefault ? 1 : 0;
                        if (rec != want) *recPtr = want;
                        lastMirror = want;
                        printf("[AutoRunKM] toggle UI = %d\n", (int)want);
                    }
                }
                else if (rec != want)
                {
                    *recPtr = want;
                    lastMirror = want;
                    prevRec = 255;
                }
            }

'''

s = s[:start] + block + s[end:]
open(cp, "w", encoding="utf-8").write(s)
print("Client.cpp atualizado (apply revertido)")
