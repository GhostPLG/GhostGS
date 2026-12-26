import sys

cp = "ErbiumClient/ErbiumClient/Private/Client.cpp"
s = open(cp, encoding="utf-8").read()

if "g_SprintCheck" in s:
    print("ja aplicado")
    sys.exit(0)

funcs = r'''    const SDK::UObject* g_SprintRow = nullptr;
    const SDK::UObject* g_SprintCheck = nullptr;
    bool  g_bLastCheck = false;
    bool  g_bHaveCheck = false;

    bool IsAliveObject(const SDK::UObject* obj)
    {
        if (!obj) return false;
        if (obj->Index < 0 || obj->Index >= SDK::TUObjectArray::Num()) return false;
        return SDK::TUObjectArray::GetObjectByIndex(obj->Index) == obj;
    }

    void FindSprintWidgets()
    {
        if (g_SprintCheck && IsAliveObject(g_SprintCheck) && g_SprintRow && IsAliveObject(g_SprintRow))
            return;

        g_SprintRow = nullptr;
        g_SprintCheck = nullptr;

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

        for (int32 i = 0; i < total && !g_SprintCheck; i++)
        {
            const SDK::UObject* obj = SDK::TUObjectArray::GetObjectByIndex(i);
            if (!obj || !obj->Class) continue;
            auto cls = obj->Class->Name.ToString();
            if (strstr(cls.c_str(), "CheckBox") == nullptr) continue;

            const SDK::UObject* o = obj->Outer;
            for (int depth = 0; depth < 3 && o; depth++)
            {
                if (o == g_SprintRow) { g_SprintCheck = obj; break; }
                o = o->Outer;
            }
        }
        printf("[AutoRunKM] sprint row=%p check=%p\n", g_SprintRow, g_SprintCheck);
    }

    bool ReadCheckState()
    {
        if (!g_SprintCheck) return false;
        SDK::UObject* box = (SDK::UObject*)g_SprintCheck;
        SDK::UFunction* fn = box->GetFunction("IsChecked");
        if (!fn)
        {
            const uint32 off = box->GetOffset("bIsChecked", 0x20000);
            if (off != (uint32)-1 && off < 0x2000)
                return *(const uint8*)((const uint8*)box + off) != 0;
            return false;
        }
        uint8 params[16] = { 0 };
        box->ProcessEvent(fn, params);
        return params[0] != 0;
    }

    void PushCheckState(bool v)
    {
        if (!g_SprintCheck || !IsAliveObject(g_SprintCheck)) return;
        SDK::UObject* box = (SDK::UObject*)g_SprintCheck;
        SDK::UFunction* fn = box->GetFunction("SetIsChecked");
        if (!fn) return;
        uint8 params[16] = { 0 };
        params[0] = v ? 1 : 0;
        box->ProcessEvent(fn, params);
    }

    void PollCheckBox()
    {
        static ULONGLONG nextFind = 0;
        const ULONGLONG now = GetTickCount64();
        if (now >= nextFind)
        {
            nextFind = now + 1000;
            FindSprintWidgets();
        }
        if (!g_SprintCheck) return;
        if (!IsAliveObject(g_SprintCheck))
        {
            g_SprintCheck = nullptr;
            g_SprintRow = nullptr;
            g_bHaveCheck = false;
            return;
        }

        const bool cur = ReadCheckState();
        if (!g_bHaveCheck)
        {
            g_bHaveCheck = true;
            g_bLastCheck = cur;
            g_bSprintByDefault = cur;
            SaveSprintPref();
            printf("[AutoRunKM] checkbox inicial = %d\n", cur ? 1 : 0);
            return;
        }
        if (cur != g_bLastCheck)
        {
            g_bLastCheck = cur;
            g_bSprintByDefault = cur;
            SaveSprintPref();
            printf("[AutoRunKM] checkbox = %d\n", cur ? 1 : 0);
        }
    }

'''

anchor = "    void DiagWidgets()"
if anchor not in s:
    print("ancora DiagWidgets nao encontrada")
    sys.exit(1)
s = s.replace(anchor, funcs + anchor, 1)

start = s.find("            static uint8 lastMirror = 255;")
end = s.find("            ApplySprintByDefault(GetLocalPlayerController());")
if start < 0 or end < 0 or end <= start:
    print("ancoras do Tick nao encontradas")
    sys.exit(1)

new_tick = r'''            static bool f8Down = false;
            const bool f8Now = (GetAsyncKeyState(VK_F8) & 0x8000) != 0;
            if (f8Now && !f8Down)
            {
                g_bSprintByDefault = !g_bSprintByDefault;
                SaveSprintPref();
                printf("[AutoRunKM] hotkey toggle = %d\n", g_bSprintByDefault ? 1 : 0);
                g_bLastCheck = g_bSprintByDefault;
                g_bHaveCheck = true;
                PushCheckState(g_bSprintByDefault);
            }
            f8Down = f8Now;

            static bool f9Down = false;
            const bool f9Now = (GetAsyncKeyState(VK_F9) & 0x8000) != 0;
            if (f9Now && !f9Down)
                DiagWidgets();
            f9Down = f9Now;

            PollCheckBox();

'''

s = s[:start] + new_tick + s[end:]
open(cp, "w", encoding="utf-8").write(s)
print("Client.cpp atualizado (checkbox sync)")
