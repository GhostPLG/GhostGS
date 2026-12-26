import sys

path = "ErbiumClient/ErbiumClient/Private/Client.cpp"
src = open(path, encoding="utf-8").read()

start = src.find("#include <cstdio>")
end = src.find("bool bEOREnabled = false;")

if start < 0 or end < 0 or end <= start:
    print("marcadores nao encontrados")
    sys.exit(1)

if "IsReadable" in src:
    print("ja aplicado")
    sys.exit(0)

new_block = r'''#include <cstdio>
#include <windows.h>

// ===== Auto-Run (Teclado/Mouse) - opcao extra nas Configuracoes =====
namespace SettingsAutoRun
{
    constexpr int32  kSettingDataSize = 0x80;
    constexpr int32  kOffDisplayType  = 0x60;
    constexpr int32  kOffSettingType  = 0x61;
    constexpr int32  kOffDisplayOnPC  = 0x64;
    constexpr int32  kOffRecordInvert = 0x0218;

    constexpr uint8  kTypeInvertAcceptAndBack = 14;
    constexpr uint8  kTypeToggleSprint        = 17;

    struct FRawArray { void* Data; int32 Num; int32 Max; };

    bool bRowAdded = false;
    bool bEnabled  = false;
    bool bLoggedOptions = false;
    bool bLoggedRecord  = false;
    int32 TickCount = 0;
    const SDK::UObject* g_Record = nullptr;

    bool IsReadable(const void* Ptr, size_t Size)
    {
        if (!Ptr) return false;
        MEMORY_BASIC_INFORMATION mbi{};
        if (VirtualQuery(Ptr, &mbi, sizeof(mbi)) == 0) return false;
        if (mbi.State != MEM_COMMIT) return false;
        if (mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) return false;
        const uint8* End = (const uint8*)mbi.BaseAddress + mbi.RegionSize;
        return ((const uint8*)Ptr + Size) <= End;
    }

    bool LooksLikeSettingDatas(const uint8* Data, int32 Num)
    {
        bool bHasToggleSprint = false;
        for (int32 i = 0; i < Num; i++)
        {
            const uint8* E = Data + (size_t)i * kSettingDataSize;
            if (E[kOffDisplayType] > 6 || E[kOffSettingType] >= 45)
                return false;
            if (E[kOffSettingType] == kTypeToggleSprint)
                bHasToggleSprint = true;
            if (E[kOffSettingType] == kTypeInvertAcceptAndBack)
                return false;
        }
        return bHasToggleSprint;
    }

    FRawArray* FindSettingDatas(const SDK::UObject* OptionsData)
    {
        auto* Base = (const uint8*)OptionsData;
        for (int32 Off = 0x28; Off < 0x800; Off += 8)
        {
            if (!IsReadable(Base + Off, sizeof(FRawArray))) continue;
            auto* Arr = (const FRawArray*)(Base + Off);
            if (!Arr->Data || Arr->Num < 20 || Arr->Num > 400 || Arr->Max < Arr->Num) continue;
            const size_t Bytes = (size_t)Arr->Num * kSettingDataSize;
            if (!IsReadable(Arr->Data, Bytes)) continue;
            if (!LooksLikeSettingDatas((const uint8*)Arr->Data, Arr->Num)) continue;
            return const_cast<FRawArray*>(Arr);
        }
        return nullptr;
    }

    void TryAddRow()
    {
        if (bRowAdded) return;

        const SDK::UObject* OptionsData = SDK::TUObjectArray::FindObject("OptionsData");
        if (!OptionsData) return;
        if (!bLoggedOptions) { bLoggedOptions = true; printf("[AutoRunKM] OptionsData encontrado\n"); }

        FRawArray* Arr = FindSettingDatas(OptionsData);
        if (!Arr) return;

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

        bRowAdded = true;
        printf("[AutoRunKM] linha adicionada (settingType=%d, total=%d)\n", (int)kTypeInvertAcceptAndBack, (int)Arr->Num);
    }

    const SDK::UObject* FindRecord()
    {
        const SDK::UClass* RecClass = SDK::FindClass("FortClientSettingsRecord");
        if (!RecClass) return nullptr;

        for (int32 i = 0; i < SDK::TUObjectArray::Num(); i++)
        {
            const SDK::UObject* Obj = SDK::TUObjectArray::GetObjectByIndex(i);
            if (Obj && !Obj->IsDefaultObject() && Obj->Class == RecClass)
                return Obj;
        }
        return nullptr;
    }

    void Tick()
    {
        __try
        {
            TickCount++;

            if ((TickCount % 60) == 0 && !bRowAdded)
                TryAddRow();

            if ((TickCount % 120) == 0 && !g_Record)
                g_Record = FindRecord();

            if (!g_Record) return;
            if (!bLoggedRecord) { bLoggedRecord = true; printf("[AutoRunKM] record encontrado\n"); }

            const bool bNow = *((uint8*)g_Record + kOffRecordInvert) != 0;
            if (bNow != bEnabled)
            {
                bEnabled = bNow;
                printf("[AutoRunKM] estado=%d\n", bEnabled ? 1 : 0);
            }
        }
        __except (EXCEPTION_EXECUTE_HANDLER)
        {
            bRowAdded = true;
            g_Record = nullptr;
            printf("[AutoRunKM] excecao capturada, abortando\n");
        }
    }

    void Init()
    {
        printf("[AutoRunKM] init\n");
    }
}

'''

src = src[:start] + new_block + src[end:]

open(path, "w", encoding="utf-8").write(src)
print("Client.cpp atualizado (varredura segura)")
