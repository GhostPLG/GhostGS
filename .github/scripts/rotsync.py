import sys

cp = "ErbiumClient/ErbiumClient/Private/Client.cpp"
s = open(cp, encoding="utf-8").read()

if "g_SprintText" in s:
    print("ja aplicado")
    sys.exit(0)

start = s.find("    void FindSprintWidgets()")
end = s.find("    void DiagWidgets()")
if start < 0 or end < 0 or end <= start:
    print("ancoras FindSprintWidgets/DiagWidgets nao encontradas")
    sys.exit(1)

new_code = r'''    const SDK::UObject* g_SprintText = nullptr;
    bool  g_bHaveText = false;
    uint8 g_LastTextRaw[0x18] = { 0 };

    bool ChainContains(const SDK::UObject* obj, const SDK::UObject* ancestor, int maxDepth)
    {
        const SDK::UObject* o = obj ? obj->Outer : nullptr;
        for (int d = 0; d < maxDepth && o; d++)
        {
            if (o == ancestor) return true;
            o = o->Outer;
        }
        return false;
    }

    void FindSprintWidgets()
    {
        if (g_SprintRow && IsAliveObject(g_SprintRow) &&
            g_SprintText && IsAliveObject(g_SprintText))
            return;

        g_SprintRow = nullptr;
        g_SprintText = nullptr;

        const int32 total = SDK::TUObjectArray::Num();
        for (int32 i = 0; i < total && !g_SprintRow; i++)
        {
            const SDK::UObject* obj = SDK::TUObjectArray::GetObjectByIndex(i);
            if (!obj || !obj->Class) continue;
            auto nm = obj->Name.ToString();
            if (strstr(nm.c_str(), "OptionsMenuSetting_C_") == nullptr) continue;
            const uint8 st = *(const uint8*)((const uint8*)obj + 0x210);
            if (st != 14) continue;
            g_SprintRow = obj;
        }
        if (!g_SprintRow) return;

        const SDK::UObject* rotator = nullptr;
        for (int32 i = 0; i < total && !rotator; i++)
        {
            const SDK::UObject* obj = SDK::TUObjectArray::GetObjectByIndex(i);
            if (!obj || !obj->Class) continue;
            auto cls = obj->Class->Name.ToString();
            if (strstr(cls.c_str(), "TextRotator") == nullptr) continue;
            if (!ChainContains(obj, g_SprintRow, 8)) continue;
            rotator = obj;
        }

        for (int32 i = 0; i < total && !g_SprintText; i++)
        {
            const SDK::UObject* obj = SDK::TUObjectArray::GetObjectByIndex(i);
            if (!obj || !obj->Class) continue;
            auto cls = obj->Class->Name.ToString();
            if (strstr(cls.c_str(), "CommonTextBlock") == nullptr) continue;
            auto nm = obj->Name.ToString();
            if (nm != "MyText") continue;
            if (rotator && ChainContains(obj, rotator, 8)) g_SprintText = obj;
        }

        static const SDK::UObject* loggedRow = nullptr;
        if (g_SprintRow != loggedRow)
        {
            loggedRow = g_SprintRow;
            printf("[AutoRunKM] sprint row=%p text=%p\n", g_SprintRow, g_SprintText);
        }
    }

    bool ReadSprintTextRaw(uint8* outBytes)
    {
        if (!g_SprintText || !outBytes) return false;
        SDK::UObject* tb = (SDK::UObject*)g_SprintText;
        SDK::UFunction* fn = tb->GetFunction("GetText");
        if (!fn) return false;
        auto params = fn->GetParams();
        if (params.Size == 0 || params.Size > 0x80) return false;

        int32 off = -1, size = 0;
        for (auto& p : params.NameOffsetMap)
        {
            if (p.PropertyFlags & 0x400)
            {
                off = (int32)p.Offset;
                size = (int32)p.ElementSize;
                break;
            }
        }
        if (off < 0 || size <= 0 || size > 0x18) return false;

        uint8 buf[0x80] = { 0 };
        tb->ProcessEvent(fn, buf);
        memset(outBytes, 0, 0x18);
        memcpy(outBytes, buf + off, (size_t)size);
        return true;
    }

    void PollCheckBox()
    {
        static ULONGLONG nextFind = 0;
        const ULONGLONG now = GetTickCount64();
        if (now >= nextFind) { nextFind = now + 1000; FindSprintWidgets(); }
        if (!g_SprintText) return;
        if (!IsAliveObject(g_SprintText))
        {
            g_SprintText = nullptr;
            g_SprintRow = nullptr;
            g_bHaveText = false;
            return;
        }

        uint8 cur[0x18] = { 0 };
        if (!ReadSprintTextRaw(cur)) return;

        if (!g_bHaveText)
        {
            g_bHaveText = true;
            memcpy(g_LastTextRaw, cur, sizeof(cur));
            printf("[AutoRunKM] texto inicial lido\n");
            return;
        }
        if (memcmp(cur, g_LastTextRaw, sizeof(cur)) != 0)
        {
            memcpy(g_LastTextRaw, cur, sizeof(cur));
            g_bSprintByDefault = !g_bSprintByDefault;
            SaveSprintPref();
            printf("[AutoRunKM] toggle pela opcao = %d\n", g_bSprintByDefault ? 1 : 0);
        }
    }

'''

s = s[:start] + new_code + s[end:]

old_push = ("                g_bLastCheck = g_bSprintByDefault;\n"
            "                g_bHaveCheck = true;\n"
            "                PushCheckState(g_bSprintByDefault);\n")
if old_push not in s:
    print("bloco PushCheckState nao encontrado")
    sys.exit(1)
s = s.replace(old_push, "", 1)

open(cp, "w", encoding="utf-8").write(s)
print("Client.cpp atualizado (TextRotator)")
