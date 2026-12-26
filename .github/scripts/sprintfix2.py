import sys

cp = "ErbiumClient/ErbiumClient/Private/Client.cpp"
s = open(cp, encoding="utf-8").read()

if "TryHookObject" in s:
    print("ja aplicado")
    sys.exit(0)

start = s.find("    void InstallSprintHooks()")
end = s.find("    void Tick()")
if start < 0 or end < 0 or end <= start:
    print("ancoras InstallSprintHooks/Tick nao encontradas")
    sys.exit(1)

new_fn = r'''    void TryHookObject(const SDK::UObject* obj)
    {
        if (!obj) return;

        SDK::UFunction* changed = obj->GetFunction("InvertAcceptAndBackChanged");
        if (changed && changed->GetNativeFunc() &&
            changed->GetNativeFunc() != (void*)InvertChangedDetour)
        {
            changed->SetNativeFunc((void*)InvertChangedDetour);
            printf("[AutoRunKM] hook changed em %p\n", obj);
        }

        SDK::UFunction* getter = obj->GetFunction("GetInvertAcceptAndBack");
        if (getter && getter->GetNativeFunc() &&
            getter->GetNativeFunc() != (void*)GetInvertDetour)
        {
            getter->SetNativeFunc((void*)GetInvertDetour);
            printf("[AutoRunKM] hook getter em %p\n", obj);
        }
    }

    void InstallSprintHooks()
    {
        if (g_bHooksTried) return;
        g_bHooksTried = true;

        const SDK::UClass* cls = SDK::FindClass("FortOptionsMenuSetting");
        if (cls && cls->GetDefaultObj())
            TryHookObject(cls->GetDefaultObj());

        int32 matched = 0;
        const int32 total = SDK::TUObjectArray::Num();
        for (int32 i = 0; i < total; i++)
        {
            const SDK::UObject* obj = SDK::TUObjectArray::GetObjectByIndex(i);
            if (!obj) continue;

            auto nameStr = obj->Name.ToString();
            if (strstr(nameStr.c_str(), "OptionsMenuSetting") == nullptr) continue;

            matched++;
            TryHookObject(obj);
        }

        printf("[AutoRunKM] hooks scan total=%d matched=%d\n", total, matched);
    }

'''

s = s[:start] + new_fn + s[end:]
open(cp, "w", encoding="utf-8").write(s)
print("Client.cpp atualizado (hook scan)")
