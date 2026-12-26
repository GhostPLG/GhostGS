import sys

cp = "ErbiumClient/ErbiumClient/Private/Client.cpp"
s = open(cp, encoding="utf-8").read()

if "hotkey toggle" in s:
    print("ja aplicado")
    sys.exit(0)

start = s.find("            if (g_Record)")
end = s.find("            ApplySprintByDefault(GetLocalPlayerController());")
if start < 0 or end < 0 or end <= start:
    print("ancoras do espelho nao encontradas")
    sys.exit(1)

new_block = r'''            if (g_Record)
            {
                uint8* recPtr = (uint8*)g_Record + kOffRecordInvert;
                const uint8 want = g_bSprintByDefault ? 1 : 0;
                if (((*recPtr) != 0 ? 1 : 0) != want)
                    *recPtr = want;
            }

            static bool f8Down = false;
            const bool f8Now = (GetAsyncKeyState(VK_F8) & 0x8000) != 0;
            if (f8Now && !f8Down)
            {
                g_bSprintByDefault = !g_bSprintByDefault;
                SaveSprintPref();
                printf("[AutoRunKM] hotkey toggle = %d\n", g_bSprintByDefault ? 1 : 0);
            }
            f8Down = f8Now;

'''

s = s[:start] + new_block + s[end:]
open(cp, "w", encoding="utf-8").write(s)
print("Client.cpp atualizado (hotkey F8)")
