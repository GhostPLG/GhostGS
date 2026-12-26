import sys

path = "ErbiumClient/ErbiumClient/Private/Client.cpp"
src = open(path, encoding="utf-8").read()

if "SettingsAutoRun" in src:
    print("ja aplicado")
    sys.exit(0)

anchor = "bool bEOREnabled"
i = src.find(anchor)
if i < 0:
    print("ancora bEOREnabled nao encontrada")
    sys.exit(1)

block = '''#include <cstdio>

// ===== Auto-Run (Teclado/Mouse) - opcao extra nas Configuracoes =====
namespace SettingsAutoRun
{
    constexpr int32  kSettingDataSize = 0x80;
    constexpr int32  kOffDisplayType  = 0x60;
    constexpr int32  kOffSettingType  = 0x61;
    constexpr int32  kOffDisplayOnPC  = 0x64;
    constexpr int32  kOffRecordInvert = 0x0218;

    constexpr uint8  kTypeInvertAcceptAndBack = 14; // unico valor do enum sem linha no OptionsData
    constexpr uint8  kTypeToggleSprint        = 17;

    struct FRawArray { void* Data; int32 Num; int32 Max; };

    bool bRowAdded = false;
    bool bEnabled  = false;
    const SDK::UObject* g_Record = nullptr;

    FRawArray* FindSettingDatas(const SDK::UObject* OptionsData)
    {
        auto* Base = (const uint8*)OptionsData;
        for (int32 Off = 0x28; Off < 0x400; Off += 8)
        {
            auto* Arr = (const FRawArray*)(Base + Off);
            if (!Arr->Data || Arr->Num < 20 || Arr->Num > 400 || Arr->Max < Arr->Num)
                continue;
            auto* First = (const uint8*)Arr->Data;
            if (First[kOffDisplayType] > 6 || First[kOffSettingType] >= 45)
                continue;
            return const_cast<FRawArray*>(Arr);
        }
        return nullptr;
    }

    void TryAddRow()
    {
        if (bRowAdded) return;

        const SDK::UObject* OptionsData = SDK::TUObjectArray::FindObject("OptionsData");
        if (!OptionsData) return;

        FRawArray* Arr = FindSettingDatas(OptionsData);
        if (!Arr) return;

        for (int32 i = 0; i < Arr->Num; i++)
            if (((uint8*)Arr->Data)[i * kSettingDataSize + kOffSettingType] == kTypeInvertAcceptAndBack)
            {
                bRowAdded = true;
                return;
            }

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
            void* NewData = malloc((size_t)NewMax * kSettingDataSize);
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
        printf("[AutoRunKM] linha adicionada (settingType=%d, total=%d)\\n", (int)kTypeInvertAcceptAndBack, (int)Arr->Num);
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
        TryAddRow();

        if (!g_Record) g_Record = FindRecord();
        if (!g_Record) return;

        const bool bNow = *((uint8*)g_Record + kOffRecordInvert) != 0;
        if (bNow != bEnabled)
        {
            bEnabled = bNow;
            printf("[AutoRunKM] estado=%d\\n", bEnabled ? 1 : 0);
        }
    }

    void Init()
    {
        printf("[AutoRunKM] init\\n");
    }
}

'''

src = src[:i] + block + src[i:]

init_anchor = "void Client::Init()\n{"
j = src.find(init_anchor)
if j < 0:
    print("ancora Client::Init nao encontrada")
    sys.exit(1)
src = src[: j + len(init_anchor)] + "\n    SettingsAutoRun::Init();" + src[j + len(init_anchor) :]

sleep_anchor = "Sleep(33);"
k = src.find(sleep_anchor)
if k < 0:
    print("ancora Sleep(33) nao encontrada")
    sys.exit(1)
src = src[:k] + "SettingsAutoRun::Tick();\n\n        " + src[k:]

open(path, "w", encoding="utf-8").write(src)
print("Client.cpp atualizado")
