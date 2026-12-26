import sys

cp = "ErbiumClient/ErbiumClient/Private/Client.cpp"
s = open(cp, encoding="utf-8").read()

if "kStable" in s:
    print("ja aplicado")
    sys.exit(0)

start = s.find("    void PollCheckBox()")
end = s.find("    void DiagWidgets()")
if start < 0 or end < 0 or end <= start:
    print("ancoras PollCheckBox/DiagWidgets nao encontradas")
    sys.exit(1)

new_code = r'''    void DumpTextBytes(const char* tag, const uint8* bytes)
    {
        char hex[0x40] = { 0 };
        int n = 0;
        for (int i = 0; i < 0x18 && n < (int)sizeof(hex) - 3; i++)
            n += snprintf(hex + n, sizeof(hex) - n, "%02X", bytes[i]);
        printf("[AutoRunKM] %s hex=%s\n", tag, hex);
    }

    void PollCheckBox()
    {
        static ULONGLONG nextFind = 0;
        static uint8 pending[0x18] = { 0 };
        static int32 stableTicks = 0;
        static int32 cooldown = 0;
        static bool pendingValid = false;
        static const SDK::UObject* lastText = nullptr;
        const int32 kStable = 20;
        const int32 kCooldown = 120;

        const ULONGLONG now = GetTickCount64();
        if (now >= nextFind) { nextFind = now + 1000; FindSprintWidgets(); }
        if (!g_SprintText) return;
        if (!IsAliveObject(g_SprintText))
        {
            g_SprintText = nullptr;
            g_SprintRow = nullptr;
            g_bHaveText = false;
            pendingValid = false;
            stableTicks = 0;
            return;
        }

        if (g_SprintText != lastText)
        {
            lastText = g_SprintText;
            cooldown = kCooldown;
            stableTicks = 0;
            pendingValid = false;
            g_bHaveText = false;
            printf("[AutoRunKM] widget da linha apareceu, aguardando estabilizar\n");
        }

        uint8 cur[0x18] = { 0 };
        if (!ReadSprintTextRaw(cur)) return;

        if (cooldown > 0)
        {
            cooldown--;
            return;
        }

        if (!pendingValid || memcmp(cur, pending, sizeof(cur)) != 0)
        {
            pendingValid = true;
            memcpy(pending, cur, sizeof(cur));
            stableTicks = 0;
            return;
        }

        if (stableTicks < kStable)
        {
            stableTicks++;
            return;
        }

        if (!g_bHaveText)
        {
            g_bHaveText = true;
            memcpy(g_LastTextRaw, cur, sizeof(cur));
            printf("[AutoRunKM] texto inicial lido\n");
            DumpTextBytes("texto inicial", cur);
            return;
        }
        if (memcmp(cur, g_LastTextRaw, sizeof(cur)) != 0)
        {
            memcpy(g_LastTextRaw, cur, sizeof(cur));
            g_bSprintByDefault = !g_bSprintByDefault;
            SaveSprintPref();
            printf("[AutoRunKM] toggle pela opcao = %d\n", g_bSprintByDefault ? 1 : 0);
            DumpTextBytes("texto novo", cur);
        }
    }

'''

s = s[:start] + new_code + s[end:]
open(cp, "w", encoding="utf-8").write(s)
print("Client.cpp atualizado (rotfix)")
