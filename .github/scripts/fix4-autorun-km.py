import sys

path = "ErbiumClient/ErbiumClient/Private/Client.cpp"
src = open(path, encoding="utf-8").read()

if "EnsureRowOn" in src:
    print("ja aplicado")
    sys.exit(0)

start = src.find("    void TryAddRow()")
end = src.find("    const SDK::UObject* FindRecord()")

if start < 0 or end < 0 or end <= start:
    print("marcadores TryAddRow/FindRecord nao encontrados")
    sys.exit(1)

new_block = r'''    void EnsureRowOn(const SDK::UObject* OptionsData, int32 InstanceIndex)
    {
        FRawArray* Arr = FindSettingDatas(OptionsData);
        if (!Arr) return;

        for (int32 i = 0; i < Arr->Num; i++)
            if (((uint8*)Arr->Data)[i * kSettingDataSize + kOffSettingType] == kTypeInvertAcceptAndBack)
                return;

        int32 Src = -1;
        for (int32 i = 0; i < Arr->Num; i++)
            if (((uint8*)Arr->Data)[i * kSettingDataSize + kOffSettingType] == kTypeToggleSprint)
            {
                Src = i;
                break;
            }
        if (Src < 0) return;

        if (Arr->Num >= Arr->Max)
        {
            const int32 NewMax = Arr->Max > 0 ? Arr->Max * 2 : 64;
            void* NewData = FMemory::Malloc((size_t)NewMax * kSettingDataSize);
            if (!NewData) return;
            memcpy(NewData, Arr->Data, (size_t)Arr->Num * kSettingDataSize);
            Arr->Data = NewData;
            Arr->Max  = NewMax;
        }

        auto* Dst = (uint8*)Arr->Data + (size_t)Arr->Num * kSettingDataSize;
        memcpy(Dst, (uint8*)Arr->Data + (size_t)Src * kSettingDataSize, kSettingDataSize);
        Dst[kOffSettingType] = kTypeInvertAcceptAndBack;
        Dst[kOffDisplayOnPC] = 1;
        Arr->Num++;

        printf("[AutoRunKM] linha adicionada (inst=%d, settingType=%d, total=%d)\n", InstanceIndex, (int)kTypeInvertAcceptAndBack, (int)Arr->Num);
    }

    void TryAddRows()
    {
        static FName TargetName(L"OptionsData");
        int32 Instances = 0;
        for (int32 i = 0; i < SDK::TUObjectArray::Num(); i++)
        {
            const SDK::UObject* Obj = SDK::TUObjectArray::GetObjectByIndex(i);
            if (Obj && Obj->Name == TargetName)
            {
                EnsureRowOn(Obj, Instances);
                Instances++;
            }
        }
        if (Instances > 0 && !bLoggedOptions)
        {
            bLoggedOptions = true;
            printf("[AutoRunKM] OptionsData instancias=%d\n", Instances);
        }
    }

'''

src = src[:start] + new_block + src[end:]

old_tick = "            if ((TickCount % 60) == 0 && !bRowAdded)\n                TryAddRow();"
new_tick = "            if ((TickCount % 60) == 0)\n                TryAddRows();"

if old_tick not in src:
    print("linha do Tick nao encontrada")
    sys.exit(1)

src = src.replace(old_tick, new_tick)

open(path, "w", encoding="utf-8").write(src)
print("Client.cpp atualizado (todas as instancias)")
