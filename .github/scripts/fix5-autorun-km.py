import sys

path = "ErbiumClient/ErbiumClient/Private/Client.cpp"
src = open(path, encoding="utf-8").read()

if "EnsureRowOnPos" in src or "memmove(Base + (size_t)(Pos + 1)" in src:
    print("ja aplicado")
    sys.exit(0)

start = src.find("    void EnsureRowOn(")
end = src.find("    void TryAddRows()")

if start < 0 or end < 0 or end <= start:
    print("EnsureRowOn/TryAddRows nao encontrados")
    sys.exit(1)

new_fn = r'''    void EnsureRowOn(const SDK::UObject* OptionsData, int32 InstanceIndex)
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

        auto* Base = (uint8*)Arr->Data;

        // insere logo abaixo do Toggle Sprint (pos = Src + 1)
        int32 Pos = Src + 1;
        if (Pos > Arr->Num) Pos = Arr->Num;
        if (Pos < Arr->Num)
        {
            memmove(Base + (size_t)(Pos + 1) * kSettingDataSize,
                    Base + (size_t)Pos * kSettingDataSize,
                    (size_t)(Arr->Num - Pos) * kSettingDataSize);
        }

        auto* Dst = Base + (size_t)Pos * kSettingDataSize;
        memcpy(Dst, Base + (size_t)Src * kSettingDataSize, kSettingDataSize);
        Dst[kOffSettingType] = kTypeInvertAcceptAndBack;
        Dst[kOffDisplayOnPC] = 1;
        Arr->Num++;

        printf("[AutoRunKM] linha inserida apos ToggleSprint (inst=%d, idx=%d, total=%d)\n", InstanceIndex, Pos, (int)Arr->Num);
    }

'''

src = src[:start] + new_fn + src[end:]

open(path, "w", encoding="utf-8").write(src)
print("Client.cpp atualizado (insercao apos ToggleSprint)")
