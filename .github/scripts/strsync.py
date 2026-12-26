import sys

cp = "ErbiumClient/ErbiumClient/Private/Client.cpp"
s = open(cp, encoding="utf-8").read()

if "g_ConvTextToString" in s:
    print("ja aplicado")
    sys.exit(0)

start = s.find("    void DumpTextBytes(const char* tag, const uint8* bytes)")
end = s.find("    void DiagWidgets()")
if start < 0 or end < 0 or end <= start:
    print("ancoras nao encontradas")
    sys.exit(1)

block = r'''    SDK::UFunction*    g_ConvTextToString = nullptr;
    const SDK::UObject* g_TextLibCDO2    = nullptr;
    int32 g_T2S_InOff = -1, g_T2S_InSize = 0, g_T2S_RetOff = -1, g_T2S_RetSize = 0;
    bool  g_T2S_InIsRef = false;

    void ResolveConvTextToString()
    {
        if (g_ConvTextToString) return;
        const SDK::UClass* TextLib = SDK::FindClass("KismetTextLibrary");
        if (!TextLib) return;
        const SDK::UObject* CDO = TextLib->GetDefaultObj();
        if (!CDO) return;
        SDK::UFunction* Fn = CDO->GetFunction("Conv_TextToString");
        if (!Fn) return;

        auto Params = Fn->GetParams();
        if (Params.Size < 0x18 || Params.NameOffsetMap.size() < 2) return;

        int32 InOff = -1, InSize = 0, RetOff = -1, RetSize = 0;
        bool InIsRef = false;
        for (auto& P : Params.NameOffsetMap)
        {
            if (P.PropertyFlags & 0x400)
            {
                RetOff = (int32)P.Offset;
                RetSize = (int32)P.ElementSize;
            }
            else if (InOff < 0)
            {
                InOff = (int32)P.Offset;
                InSize = (int32)P.ElementSize;
                InIsRef = (P.PropertyFlags & 0x80) != 0;
            }
        }
        if (InOff < 0 || RetOff < 0) return;
        if (InSize <= 0 || InSize > 0x20) return;
        if (RetSize <= 0 || RetSize > 0x40) return;
        if ((uint32)(InOff + InSize) > Params.Size) return;
        if ((uint32)(RetOff + RetSize) > Params.Size) return;

        g_TextLibCDO2 = CDO;
        g_ConvTextToString = Fn;
        g_T2S_InOff = InOff;
        g_T2S_InSize = InSize;
        g_T2S_InIsRef = InIsRef;
        g_T2S_RetOff = RetOff;
        g_T2S_RetSize = RetSize;
    }

    bool ReadSprintTextString(wchar_t* out, int32 cap, int32* outLen)
    {
        if (!g_SprintText || !out || !outLen) return false;
        *outLen = 0;
        out[0] = 0;

        SDK::UObject* tb = (SDK::UObject*)g_SprintText;
        SDK::UFunction* getText = tb->GetFunction("GetText");
        if (!getText) return false;
        auto gp = getText->GetParams();
        if (gp.Size == 0 || gp.Size > 0x80) return false;

        int32 tOff = -1, tSize = 0;
        for (auto& p : gp.NameOffsetMap)
        {
            if (p.PropertyFlags & 0x400)
            {
                tOff = (int32)p.Offset;
                tSize = (int32)p.ElementSize;
                break;
            }
        }
        if (tOff < 0 || tSize <= 0 || tSize > 0x20) return false;

        uint8 tbuf[0x80] = { 0 };
        tb->ProcessEvent(getText, tbuf);

        ResolveConvTextToString();
        if (!g_ConvTextToString || !g_TextLibCDO2) return false;

        uint8 cbuf[0x80] = { 0 };
        if (g_T2S_InIsRef && g_T2S_InSize == 8)
        {
            void* RefPtr = (void*)(tbuf + tOff);
            memcpy(cbuf + g_T2S_InOff, &RefPtr, 8);
        }
        else
        {
            const int32 cpsz = g_T2S_InSize < tSize ? g_T2S_InSize : tSize;
            memcpy(cbuf + g_T2S_InOff, tbuf + tOff, (size_t)cpsz);
        }

        g_TextLibCDO2->ProcessEvent(g_ConvTextToString, cbuf);

        struct FRawFString2 { void* Data; int32 Num; int32 Max; } fs;
        memset(&fs, 0, sizeof(fs));
        const int32 rcp = g_T2S_RetSize < (int32)sizeof(fs) ? g_T2S_RetSize : (int32)sizeof(fs);
        memcpy(&fs, cbuf + g_T2S_RetOff, (size_t)rcp);
        if (!fs.Data || fs.Num <= 0) return false;

        const wchar_t* chars = (const wchar_t*)fs.Data;
        int32 n = fs.Num - 1;
        if (n > cap - 1) n = cap - 1;
        int32 k = 0;
        while (k < n) { out[k] = chars[k]; k++; }
        out[k] = 0;
        *outLen = k;
        return true;
    }

    void LogSprintText(const char* tag, const wchar_t* s, int32 len)
    {
        char buf[96] = { 0 };
        int32 n = len < 80 ? len : 80;
        for (int32 i = 0; i < n; i++)
        {
            const wchar_t c = s[i];
            buf[i] = (c >= 32 && c < 127) ? (char)c : '?';
        }
        printf("[AutoRunKM] %s \"%s\" (len=%d)\n", tag, buf, len);
    }

    wchar_t g_SprintStr[64] = { 0 };
    int32   g_SprintStrLen = 0;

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
            if (ReadSprintTextString(g_SprintStr, 64, &g_SprintStrLen))
                LogSprintText("texto inicial", g_SprintStr, g_SprintStrLen);
            return;
        }

        if (memcmp(cur, g_LastTextRaw, sizeof(cur)) == 0)
            return;

        memcpy(g_LastTextRaw, cur, sizeof(cur));

        wchar_t nowStr[64] = { 0 };
        int32 nowLen = 0;
        if (!ReadSprintTextString(nowStr, 64, &nowLen))
        {
            printf("[AutoRunKM] bytes mudaram mas nao foi possivel converter o texto\n");
            return;
        }
        if (nowLen == g_SprintStrLen &&
            memcmp(nowStr, g_SprintStr, (size_t)(nowLen + 1) * sizeof(wchar_t)) == 0)
        {
            printf("[AutoRunKM] bytes mudaram, texto igual (ignorado)\n");
            return;
        }
        memcpy(g_SprintStr, nowStr, sizeof(nowStr));
        g_SprintStrLen = nowLen;
        g_bSprintByDefault = !g_bSprintByDefault;
        SaveSprintPref();
        printf("[AutoRunKM] toggle pela opcao = %d\n", g_bSprintByDefault ? 1 : 0);
        LogSprintText("texto novo", g_SprintStr, g_SprintStrLen);
    }

'''

s = s[:start] + block + s[end:]
open(cp, "w", encoding="utf-8").write(s)
print("Client.cpp atualizado (strsync)")
