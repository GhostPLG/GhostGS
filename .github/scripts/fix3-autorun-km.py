import sys

path = "ErbiumClient/ErbiumClient/Private/Client.cpp"
src = open(path, encoding="utf-8").read()

if "MapArr" in src:
    print("ja aplicado")
    sys.exit(0)

start = src.find("    FRawArray* FindSettingDatas(const SDK::UObject* OptionsData)")
end = src.find("    void TryAddRow()")

if start < 0 or end < 0 or end <= start:
    print("marcadores nao encontrados")
    sys.exit(1)

new_fn = r'''    bool IsPlausibleSettingArray(const FRawArray* Arr)
    {
        if (!Arr->Data || Arr->Num < 20 || Arr->Num > 400 || Arr->Max < Arr->Num || Arr->Max > 2000)
            return false;
        const size_t Bytes = (size_t)Arr->Num * kSettingDataSize;
        if (!IsReadable(Arr->Data, Bytes)) return false;
        return LooksLikeSettingDatas((const uint8*)Arr->Data, Arr->Num);
    }

    FRawArray* FindSettingDatas(const SDK::UObject* OptionsData)
    {
        auto* Base = (const uint8*)OptionsData;

        // 1) tenta direto no objeto (caso o layout seja inline)
        for (int32 Off = 0x28; Off < 0x400; Off += 8)
        {
            if (!IsReadable(Base + Off, sizeof(FRawArray))) continue;
            auto* Arr = (const FRawArray*)(Base + Off);
            if (IsPlausibleSettingArray(Arr)) return const_cast<FRawArray*>(Arr);
        }

        // 2) via TMap<ESettingTab, FOptionsTabData>: acha o TArray de pares e desce um nivel
        static const int32 StrideGuesses[3] = { 0x18, 0x20, 0x10 };
        for (int32 Off = 0x28; Off < 0x400; Off += 8)
        {
            if (!IsReadable(Base + Off, sizeof(FRawArray))) continue;
            auto* MapArr = (const FRawArray*)(Base + Off);
            if (!MapArr->Data || MapArr->Num < 1 || MapArr->Num > 12 || MapArr->Max < MapArr->Num || MapArr->Max > 64)
                continue;

            for (int32 g = 0; g < 3; g++)
            {
                const int32 Stride = StrideGuesses[g];
                if (!IsReadable(MapArr->Data, (size_t)MapArr->Num * Stride)) continue;
                for (int32 e = 0; e < MapArr->Num; e++)
                {
                    const uint8* Elem = (const uint8*)MapArr->Data + (size_t)e * Stride;
                    for (int32 In = 0; In + (int32)sizeof(FRawArray) <= Stride; In += 8)
                    {
                        auto* Inner = (const FRawArray*)(Elem + In);
                        if (IsPlausibleSettingArray(Inner)) return const_cast<FRawArray*>(Inner);
                    }
                }
            }
        }
        return nullptr;
    }

'''

src = src[:start] + new_fn + src[end:]

old = "        FRawArray* Arr = FindSettingDatas(OptionsData);\n        if (!Arr) return;"
new = "        FRawArray* Arr = FindSettingDatas(OptionsData);\n        if (!Arr)\n        {\n            if (!bLoggedScanFail) { bLoggedScanFail = true; printf(\"[AutoRunKM] array de settings nao encontrada (varredura falhou)\\n\"); }\n            return;\n        }"

if old not in src:
    print("ancora do FindSettingDatas nao encontrada")
    sys.exit(1)

src = src.replace(old, new)

src = src.replace("    bool bLoggedRecord  = false;", "    bool bLoggedRecord  = false;\n    bool bLoggedScanFail = false;")

open(path, "w", encoding="utf-8").write(src)
print("Client.cpp atualizado (travessia TMap)")
