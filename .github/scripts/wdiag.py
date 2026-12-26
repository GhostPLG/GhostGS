import sys

cp = "ErbiumClient/ErbiumClient/Private/Client.cpp"
s = open(cp, encoding="utf-8").read()

if "diag widgets" in s:
    print("ja aplicado")
    sys.exit(0)

anchor = "            f8Down = f8Now;"
if anchor not in s:
    print("ancora f8Down nao encontrada")
    sys.exit(1)

block = r'''            f8Down = f8Now;

            static bool f9Down = false;
            const bool f9Now = (GetAsyncKeyState(VK_F9) & 0x8000) != 0;
            if (f9Now && !f9Down)
            {
                printf("[AutoRunKM] === diag widgets SettingType=14 ===\n");
                const int32 totalObjs = SDK::TUObjectArray::Num();
                int32 found = 0;
                for (int32 i = 0; i < totalObjs && found < 12; i++)
                {
                    const SDK::UObject* obj = SDK::TUObjectArray::GetObjectByIndex(i);
                    if (!obj || !obj->Class) continue;

                    auto clsName = obj->Class->Name.ToString();
                    auto objName = obj->Name.ToString();
                    if (strstr(clsName.c_str(), "OptionsMenuSetting") == nullptr &&
                        strstr(objName.c_str(), "OptionsMenuSetting") == nullptr)
                        continue;

                    const uint8 st = *(const uint8*)((const uint8*)obj + 0x210);
                    printf("[AutoRunKM] diag obj=%p class=%s name=%s settingType=%d\n",
                        obj, clsName.c_str(), objName.c_str(), (int)st);

                    if (st != 14) continue;
                    found++;

                    int32 printed = 0;
                    for (const SDK::UField* p = obj->Class->GetChildProperties(); p && printed < 40; p = p->FField_GetNext())
                    {
                        const uint64 flags = *(const uint64*)((const uint8*)p + SDK::Offsets::PropertyFlags);
                        if ((flags & 0x20000) == 0) continue;
                        const uint32 off = *(const uint32*)((const uint8*)p + SDK::Offsets::Offset_Internal);
                        const uint8 val = *(const uint8*)((const uint8*)obj + off);
                        auto pn = p->GetName().ToString();
                        printf("[AutoRunKM] diag   bool %s off=0x%X raw=0x%02X\n", pn.c_str(), off, (int)val);
                        printed++;
                    }
                }
                printf("[AutoRunKM] === fim diag (encontrados=%d) ===\n", found);
            }
            f9Down = f9Now;'''

s = s.replace(anchor, block, 1)
open(cp, "w", encoding="utf-8").write(s)
print("Client.cpp atualizado (diag F9 widgets)")
