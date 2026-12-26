#include "pch.h"
#include "../Public/Client.h"
#include "../../../Erbium/Erbium/Public/Configuration.h"
#include "../Public/FortPlayerControllerAthena.h"
#include "../Public/FortPlaylistAthena.h"

#include <cstdio>
#include <windows.h>
#include <fstream>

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
    bool bLoggedScanFail = false;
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

    bool IsPlausibleSettingArray(const FRawArray* Arr)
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

    // ---- FText via KismetTextLibrary::Conv_StringToText ----
    SDK::UFunction*    g_ConvStringToText = nullptr;
    const SDK::UObject* g_TextLibCDO      = nullptr;
    int32 g_OffStr = -1, g_StrSize = 0, g_OffRet = -1, g_RetSize = 0;
    bool  g_StrIsRef = false;
    uint32 g_ConvSize = 0;

    void ResolveConvStringToText()
    {
        if (g_ConvStringToText) return;

        const SDK::UClass* TextLib = SDK::FindClass("KismetTextLibrary");
        if (!TextLib) return;

        const SDK::UObject* CDO = TextLib->GetDefaultObj();
        if (!CDO) return;

        SDK::UFunction* Fn = CDO->GetFunction("Conv_StringToText");
        if (!Fn) return;

        auto Params = Fn->GetParams();
        if (Params.Size < 0x18 || Params.NameOffsetMap.size() < 2) return;

        int32 OffStr = -1, StrSize = 0, OffRet = -1, RetSize = 0;
        bool StrIsRef = false;
        for (auto& P : Params.NameOffsetMap)
        {
            if (P.PropertyFlags & 0x400)
            {
                OffRet = (int32)P.Offset;
                RetSize = (int32)P.ElementSize;
            }
            else if (OffStr < 0)
            {
                OffStr = (int32)P.Offset;
                StrSize = (int32)P.ElementSize;
                StrIsRef = (P.PropertyFlags & 0x80) != 0;
            }
        }

        if (OffStr < 0 || OffRet < 0) return;
        if (RetSize <= 0 || RetSize > 0x40) return;
        if (StrSize <= 0 || StrSize > 0x20) return;
        if ((uint32)(OffStr + StrSize) > Params.Size) return;
        if ((uint32)(OffRet + RetSize) > Params.Size) return;

        g_TextLibCDO = CDO;
        g_ConvStringToText = Fn;
        g_OffStr = OffStr;
        g_StrSize = StrSize;
        g_StrIsRef = StrIsRef;
        g_OffRet = OffRet;
        g_RetSize = RetSize;
        g_ConvSize = Params.Size;
    }

    bool SetDisplayText(uint8* Entry, const wchar_t* NewText)
    {
        if (!Entry || !NewText) return false;

        __try
        {
            ResolveConvStringToText();
            if (!g_ConvStringToText || !g_TextLibCDO) return false;

            void* Mem = FMemory::Malloc(g_ConvSize);
            if (!Mem) return false;
            memset(Mem, 0, g_ConvSize);

            size_t Len = 0;
            while (NewText[Len]) Len++;

            void* StrBuf = FMemory::Malloc((Len + 1) * sizeof(wchar_t));
            if (!StrBuf)
            {
                FMemory::Free(Mem);
                return false;
            }
            memcpy(StrBuf, NewText, (Len + 1) * sizeof(wchar_t));

            struct FRawFString { void* Data; int32 Num; int32 Max; } FS;
            FS.Data = StrBuf;
            FS.Num = (int32)Len + 1;
            FS.Max = (int32)Len + 1;

            if (g_StrIsRef && g_StrSize == 8)
            {
                void* Ptr = &FS;
                memcpy((uint8*)Mem + g_OffStr, &Ptr, 8);
            }
            else
            {
                const int32 CopySize = g_StrSize < (int32)sizeof(FS) ? g_StrSize : (int32)sizeof(FS);
                memcpy((uint8*)Mem + g_OffStr, &FS, (size_t)CopySize);
            }

            g_TextLibCDO->ProcessEvent(g_ConvStringToText, Mem);

            const void* RetPtr = *(const void**)((const uint8*)Mem + g_OffRet);
            if (!RetPtr)
            {
                FMemory::Free(Mem);
                return false;
            }

            memcpy(Entry, (uint8*)Mem + g_OffRet, (size_t)g_RetSize);

            FMemory::Free(Mem);
            return true;
        }
        __except (EXCEPTION_EXECUTE_HANDLER)
        {
            return false;
        }
    }

    void EnsureRowOn(const SDK::UObject* OptionsData, int32 InstanceIndex)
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

        const bool bNamed = SetDisplayText(Dst, L"Sprint by Default");
        printf("[AutoRunKM] nome aplicado=%d\n", bNamed ? 1 : 0);

        printf("[AutoRunKM] linha inserida apos ToggleSprint (inst=%d, idx=%d, total=%d)\n", InstanceIndex, Pos, (int)Arr->Num);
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

    AFortPlayerControllerAthena* GetLocalPlayerController()
    {
        auto world = UWorld::GetWorld();
        if (!world || !world->OwningGameInstance) return nullptr;
        auto& players = world->OwningGameInstance->LocalPlayers;
        if (players.Num() <= 0 || !players[0]) return nullptr;
        return (AFortPlayerControllerAthena*)players[0]->PlayerController;
    }

    void ApplySprintByDefault(AFortPlayerControllerAthena* pc)
    {
        if (!pc) return;
        if (VersionInfo.FortniteVersion >= 5.00) return;
        if (!pc->HasbWantsToSprint())
        {
            static bool logged = false;
            if (!logged) { logged = true; printf("[AutoRunKM] bWantsToSprint ausente no controller\n"); }
            return;
        }
        static bool loggedOn = false;
        if (bEnabled && !loggedOn) { loggedOn = true; printf("[AutoRunKM] sprint aplicado (bWantsToSprint=1)\n"); }

        static bool wasEnabled = false;

        if (bEnabled)
            pc->bWantsToSprint = true;
        else if (wasEnabled)
            pc->bWantsToSprint = false;

        wasEnabled = bEnabled;
    }

    // ---- Sprint by Default: estado proprio (nao usa mais o InvertAcceptAndBack) ----
    bool  g_bSprintByDefault = false;
    uint8 g_bLastRec = 0;
    bool  g_bHooksTried = false;

    const char* SprintPrefFile()
    {
        static char path[MAX_PATH] = { 0 };
        if (path[0]) return path;
        char base[MAX_PATH] = { 0 };
        DWORD n = GetEnvironmentVariableA("LOCALAPPDATA", base, MAX_PATH);
        if (n == 0 || n >= MAX_PATH) return "sprintdefault.txt";
        char dir[MAX_PATH] = { 0 };
        snprintf(dir, MAX_PATH, "%s\\GhostGS", base);
        CreateDirectoryA(dir, nullptr);
        snprintf(path, MAX_PATH, "%s\\sprintdefault.txt", dir);
        return path;
    }

    void LoadSprintPref()
    {
        g_bSprintByDefault = true; // SPRINT_ON_DEFAULT
        std::ifstream f(SprintPrefFile());
        if (!f) return;
        int v = 0;
        f >> v;
        g_bSprintByDefault = (v != 0);
    }

    void SaveSprintPref()
    {
        std::ofstream f(SprintPrefFile(), std::ios::trunc);
        if (f) f << (g_bSprintByDefault ? 1 : 0);
    }

    void InvertChangedDetour(SDK::UObject* ctx, SDK::FFrame& stack, void* result)
    {
        __try
        {
            int32 mode = 0;
            if (stack.Locals) mode = *(int32*)stack.Locals;
            g_bSprintByDefault = (mode != 0);
            SaveSprintPref();
            printf("[AutoRunKM] sprint by default = %d\n", g_bSprintByDefault ? 1 : 0);
        }
        __except (EXCEPTION_EXECUTE_HANDLER)
        {
            printf("[AutoRunKM] detour changed excecao\n");
        }
    }

    void GetInvertDetour(SDK::UObject* ctx, SDK::FFrame& stack, void* result)
    {
        __try
        {
            if (result) *(uint8*)result = g_bSprintByDefault ? 1 : 0;
        }
        __except (EXCEPTION_EXECUTE_HANDLER)
        {
        }
    }

    void TryHookObject(const SDK::UObject* obj)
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

    const SDK::UObject* g_SprintRow = nullptr;

    bool IsAliveObject(const SDK::UObject* obj)
    {
        if (!obj) return false;
        if (obj->Index < 0 || obj->Index >= SDK::TUObjectArray::Num()) return false;
        return SDK::TUObjectArray::GetObjectByIndex(obj->Index) == obj;
    }

    const SDK::UObject* g_SprintText = nullptr;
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

    SDK::UFunction*    g_ConvTextToString = nullptr;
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

    int32 ParseSprintOnOff(const wchar_t* s, int32 len)
    {
        if (!s || len <= 0) return -1;
        wchar_t buf[16] = { 0 };
        int32 n = len < 15 ? len : 15;
        for (int32 i = 0; i < n; i++)
        {
            wchar_t c = s[i];
            if (c >= L'A' && c <= L'Z') c = (wchar_t)(c - L'A' + L'a');
            buf[i] = c;
        }
        if (n == 2 && buf[0] == L'o' && buf[1] == L'n') return 1;
        if (n == 3 && buf[0] == L'o' && buf[1] == L'f' && buf[2] == L'f') return 0;
        if (wcscmp(buf, L"true") == 0) return 1;
        if (wcscmp(buf, L"false") == 0) return 0;
        return -1;
    }

    void MirrorRecordState()
    {
        if (!g_Record) return;
        *(uint8*)((uint8*)g_Record + kOffRecordInvert) = g_bSprintByDefault ? 1 : 0;
    }

    wchar_t g_SprintStr[64] = { 0 };
    int32   g_SprintStrLen = 0;

    int32 g_IgnoreTextTicks = 0;

    bool BuildFText(const wchar_t* s, uint8* out, int32 outSize)
    {
        if (!s || !out || outSize <= 0) return false;
        ResolveConvStringToText();
        if (!g_ConvStringToText || !g_TextLibCDO) return false;

        void* Mem = FMemory::Malloc(g_ConvSize);
        if (!Mem) return false;
        memset(Mem, 0, g_ConvSize);

        size_t Len = 0;
        while (s[Len]) Len++;

        void* StrBuf = FMemory::Malloc((Len + 1) * sizeof(wchar_t));
        if (!StrBuf) { FMemory::Free(Mem); return false; }
        memcpy(StrBuf, s, (Len + 1) * sizeof(wchar_t));

        struct FRawFStringB { void* Data; int32 Num; int32 Max; } FS;
        FS.Data = StrBuf;
        FS.Num = (int32)Len + 1;
        FS.Max = (int32)Len + 1;

        if (g_StrIsRef && g_StrSize == 8)
        {
            void* Ptr = &FS;
            memcpy((uint8*)Mem + g_OffStr, &Ptr, 8);
        }
        else
        {
            const int32 CopySize = g_StrSize < (int32)sizeof(FS) ? g_StrSize : (int32)sizeof(FS);
            memcpy((uint8*)Mem + g_OffStr, &FS, (size_t)CopySize);
        }

        g_TextLibCDO->ProcessEvent(g_ConvStringToText, Mem);

        const int32 n = g_RetSize < outSize ? g_RetSize : outSize;
        memcpy(out, (uint8*)Mem + g_OffRet, (size_t)n);
        FMemory::Free(Mem);
        return true;
    }

    bool SetWidgetText(const SDK::UObject* widget, const uint8* ftext, int32 ftextSize)
    {
        if (!widget || !ftext) return false;
        SDK::UObject* o = (SDK::UObject*)widget;
        SDK::UFunction* fn = o->GetFunction("SetText");
        if (!fn) return false;
        auto pp = fn->GetParams();
        if (pp.Size == 0 || pp.Size > 0x100) return false;

        int32 off = -1, size = 0;
        uint64 flags = 0;
        for (auto& p : pp.NameOffsetMap)
        {
            if (p.PropertyFlags & 0x400) continue;
            off = (int32)p.Offset;
            size = (int32)p.ElementSize;
            flags = p.PropertyFlags;
            break;
        }
        if (off < 0 || size <= 0 || size > 0x40) return false;
        if ((uint32)(off + size) > pp.Size) return false;

        uint8 buf[0x100] = { 0 };
        if (size == 8 && (flags & 0x80))
        {
            void* ptr = (void*)ftext;
            memcpy(buf + off, &ptr, 8);
        }
        else
        {
            const int32 cp = size < ftextSize ? size : ftextSize;
            memcpy(buf + off, ftext, (size_t)cp);
        }
        o->ProcessEvent(fn, buf);
        return true;
    }

    void SyncSprintTextToState()
    {
        if (g_IgnoreTextTicks > 0) g_IgnoreTextTicks--;
        if (!g_SprintText || !IsAliveObject(g_SprintText)) return;
        if (!g_bHaveText) return;

        const wchar_t* want = g_bSprintByDefault ? L"On" : L"Off";
        const int32 wantLen = g_bSprintByDefault ? 2 : 3;

        wchar_t cur[64] = { 0 };
        int32 curLen = 0;
        if (ReadSprintTextString(cur, 64, &curLen))
        {
            if (curLen == wantLen && memcmp(cur, want, (size_t)(wantLen + 1) * sizeof(wchar_t)) == 0)
                return;
        }

        static ULONGLONG lastForce = 0;
        const ULONGLONG nowTick = GetTickCount64();
        if (lastForce != 0 && (nowTick - lastForce) < 2000) return;
        lastForce = nowTick;

        uint8 ftext[0x40] = { 0 };
        if (!BuildFText(want, ftext, (int32)sizeof(ftext)))
        {
            printf("[AutoRunKM] sync texto: build falhou\n");
            return;
        }
        if (!SetWidgetText(g_SprintText, ftext, (int32)g_RetSize))
        {
            printf("[AutoRunKM] sync texto: set falhou\n");
            return;
        }
        memcpy(g_SprintStr, want, (size_t)(wantLen + 1) * sizeof(wchar_t));
        g_SprintStrLen = wantLen;
        g_IgnoreTextTicks = 90;
        LogSprintText("texto sincronizado", want, wantLen);
    }

    void DiagTextRotator()
    {
        printf("[AutoRunKM] === diag TextRotator ===\n");
        const int32 total = SDK::TUObjectArray::Num();
        for (int32 i = 0; i < total; i++)
        {
            const SDK::UObject* obj = SDK::TUObjectArray::GetObjectByIndex(i);
            if (!obj || !obj->Class) continue;
            auto cls = obj->Class->Name.ToString();
            if (strstr(cls.c_str(), "TextRotator") == nullptr) continue;
            if (g_SprintRow && !ChainContains(obj, g_SprintRow, 8)) continue;
            printf("[AutoRunKM] rotator obj=%p class=%s\n", obj, cls.c_str());
            int32 printed = 0;
            for (const SDK::UStruct* Clss = obj->Class; Clss && printed < 40; Clss = (const SDK::UStruct*)Clss->GetSuper())
            {
                for (const SDK::UField* f = Clss->GetChildren(); f && printed < 40; f = f->GetNext())
                {
                    auto nm = f->Name.ToString();
                    printf("[AutoRunKM] rotator field %s\n", nm.c_str());
                    printed++;
                }
            }
        }
        printf("[AutoRunKM] === fim diag rotator ===\n");
    }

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
        if (g_IgnoreTextTicks > 0)
        {
            memcpy(g_SprintStr, nowStr, sizeof(nowStr));
            g_SprintStrLen = nowLen;
            printf("[AutoRunKM] texto mudou durante janela de sincronizacao (ignorado)\n");
            return;
        }
        const int32 onOff = ParseSprintOnOff(nowStr, nowLen);
        memcpy(g_SprintStr, nowStr, sizeof(nowStr));
        g_SprintStrLen = nowLen;
        if (onOff < 0)
        {
            LogSprintText("texto novo nao reconhecido", nowStr, nowLen);
            return;
        }
        if (g_bSprintByDefault == (onOff != 0))
        {
            printf("[AutoRunKM] opcao ja estava em %d\n", onOff);
            return;
        }
        g_bSprintByDefault = (onOff != 0);
        SaveSprintPref();
        printf("[AutoRunKM] toggle pela opcao = %d\n", g_bSprintByDefault ? 1 : 0);
        MirrorRecordState();
        LogSprintText("texto novo", g_SprintStr, g_SprintStrLen);
    }

    void DiagWidgets()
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
            for (const SDK::UField* f = obj->Class->GetChildProperties(); f && printed < 40; f = f->FField_GetNext())
            {
                const uint64 flags = *(const uint64*)((const uint8*)f + SDK::Offsets::PropertyFlags);
                if ((flags & 0x20000) == 0) continue;
                const uint32 off = *(const uint32*)((const uint8*)f + SDK::Offsets::Offset_Internal);
                const uint8 val = *(const uint8*)((const uint8*)obj + off);
                auto pn = f->GetName().ToString();
                printf("[AutoRunKM] diag   bool %s off=0x%X raw=0x%02X\n", pn.c_str(), off, (int)val);
                printed++;
            }
        }
        printf("[AutoRunKM] === fim diag (encontrados=%d) ===\n", found);
    }

    void Tick()
    {
        __try
        {
            TickCount++;

            if ((TickCount % 60) == 0)
                TryAddRows();

            if ((TickCount % 120) == 0 && !g_Record)
                g_Record = FindRecord();

            if (!g_Record) return;
            if (!bLoggedRecord) { bLoggedRecord = true; printf("[AutoRunKM] record encontrado\n"); MirrorRecordState(); }

            InstallSprintHooks();

            if (g_bSprintByDefault != bEnabled)
            {
                bEnabled = g_bSprintByDefault;
                printf("[AutoRunKM] estado=%d\n", bEnabled ? 1 : 0);
            }

            static bool f8Down = false;
            const bool f8Now = (GetAsyncKeyState(VK_F8) & 0x8000) != 0;
            if (f8Now && !f8Down)
            {
                g_bSprintByDefault = !g_bSprintByDefault;
                SaveSprintPref();
                printf("[AutoRunKM] hotkey toggle = %d\n", g_bSprintByDefault ? 1 : 0);
                MirrorRecordState();
            }
            f8Down = f8Now;

            static bool f9Down = false;
            const bool f9Now = (GetAsyncKeyState(VK_F9) & 0x8000) != 0;
            if (f9Now && !f9Down)
            {
                DiagWidgets();
            }
            f9Down = f9Now;

            PollCheckBox();
            MirrorRecordState(); // MIRROR_EVERY_TICK
            SyncSprintTextToState();

            static bool f10Down = false;
            const bool f10Now = (GetAsyncKeyState(VK_F10) & 0x8000) != 0;
            if (f10Now && !f10Down)
                DiagTextRotator();

            ApplySprintByDefault(GetLocalPlayerController());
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
        LoadSprintPref();
        InstallSprintHooks();
    }
}

bool bEOREnabled = false;
bool bDisablePreEdits = false;
inline void* (*SelectResetOG)(void*) = nullptr;
inline void* (*SelectEditOG)(void*) = nullptr;
inline void (*PerformBuildingEditInteractionOG)(void*) = nullptr;
inline void (*CompleteBuildingEditInteraction)(void*) = nullptr;

void* SelectEdit(void* a1)
{
    void* result = SelectEditOG(a1);

    if (bEOREnabled)
        CompleteBuildingEditInteraction(a1);

    return result;
}

void* SelectReset(void* a1)
{
    void* result = SelectResetOG(a1);

    if (bEOREnabled)
        CompleteBuildingEditInteraction(a1);

    return result;
}
void PerformBuildingEditInteraction(AFortPlayerControllerAthena* _this)
{
    if (bDisablePreEdits && _this->TargetedBuilding->IsA<ABuildingPlayerPrimitivePreview>())
        return;

    return PerformBuildingEditInteractionOG(_this);
}

void ClientThread()
{
    bool bPressed = false;
    while (true)
    {
        if (UWorld::GetWorld() && UWorld::GetWorld()->OwningGameInstance)
        {
            auto& LocalPlayers = UWorld::GetWorld()->OwningGameInstance->LocalPlayers;

            if (LocalPlayers.Num() > 0)
            {
                auto PlayerController = (AFortPlayerControllerAthena*)LocalPlayers[0]->PlayerController;

                if (PlayerController && !PlayerController->CheatManager)
                {
                    PlayerController->CheatManager = (UFortCheatManager*)UGameplayStatics::SpawnObject(PlayerController->CheatClass.Get(), PlayerController);
                    PlayerController->CheatManager->ObjectFlags &= ~0x1000000;
                    TUObjectArray::GetItemByIndex(PlayerController->CheatManager->Index)->Flags &= ~0x4000000;
                }
            }
        }

        if (!bPressed && GetAsyncKeyState(VK_F3))
        {
            bPressed = true;

            bEOREnabled ^= 1;
        }
        else if (!bPressed && GetAsyncKeyState(VK_F4))
        {
            bPressed = true;

            bDisablePreEdits ^= 1;
        }
        /*else if (!bPressed && GetAsyncKeyState(VK_F2))
        {
                bPressed = true;
                //bEnableResetOnRelease ^= 1;
        }*/
        else if (!GetAsyncKeyState(VK_F3) && !GetAsyncKeyState(VK_F4))
            bPressed = false;

        SettingsAutoRun::Tick();

        Sleep(33); // thread runs at 30tps
    }
}

void Client::Init()
{
    SettingsAutoRun::Init();
    UEngine::GetEngine()->GameViewport->ViewportConsole = UGameplayStatics::SpawnObject(UEngine::GetEngine()->ConsoleClass, UEngine::GetEngine()->GameViewport);

    if (VersionInfo.FortniteVersion >= 10 || FConfiguration::bForceRespawns)
    {
        auto PrimarySlot = uint8_t(EPlaylistUIExtensionSlot::StaticEnum() ? EPlaylistUIExtensionSlot::GetPrimary() : EUIExtensionSlot::GetPrimary());

        TArray<FUIExtension> ArenaExtensions, ShowdownExtensions;

        FUIExtension ArenaUIExtension{};
        ArenaUIExtension.Slot = PrimarySlot;
        if (VersionInfo.FortniteVersion < 23)
            ArenaUIExtension.WidgetClass.ObjectID.AssetPathName = FName(L"/Game/UI/Competitive/Arena/ArenaScoringHUD.ArenaScoringHUD_C");
        else
        {
            auto& PackageName = *(FName*)(__int64(&ArenaUIExtension.WidgetClass) + (VersionInfo.EngineVersion < 5.3 ? 0x10 : 0x8));
            auto& AssetName = *(FName*)(__int64(&ArenaUIExtension.WidgetClass) + (VersionInfo.EngineVersion < 5.3 ? 0x14 : 0xC));
            auto& SubPathString = *(FString*)(__int64(&ArenaUIExtension.WidgetClass) + (VersionInfo.EngineVersion < 5.3 ? 0x18 : 0x10));

            PackageName = FName(L"/Game/UI/Competitive/Arena/ArenaScoringHUD");
            AssetName = FName(L"ArenaScoringHUD_C");
            SubPathString = FString();
        }

        FUIExtension ShowdownUIExtension{};
        ShowdownUIExtension.Slot = PrimarySlot;
        if (VersionInfo.FortniteVersion < 23)
            ShowdownUIExtension.WidgetClass.ObjectID.AssetPathName = FName(L"/Game/UI/Frontend/Showdown/ShowdownScoringHUD.ShowdownScoringHUD_C");
        else
        {
            auto& PackageName = *(FName*)(__int64(&ShowdownUIExtension.WidgetClass) + (VersionInfo.EngineVersion < 5.3 ? 0x10 : 0x8));
            auto& AssetName = *(FName*)(__int64(&ShowdownUIExtension.WidgetClass) + (VersionInfo.EngineVersion < 5.3 ? 0x14 : 0xC));
            auto& SubPathString = *(FString*)(__int64(&ShowdownUIExtension.WidgetClass) + (VersionInfo.EngineVersion < 5.3 ? 0x18 : 0x10));

            PackageName.ComparisonIndex = FName(L"/Game/UI/Frontend/Showdown/ShowdownScoringHUD").ComparisonIndex;
            AssetName.ComparisonIndex = FName(L"ShowdownScoringHUD_C").ComparisonIndex;
            SubPathString = FString();
        }

        auto PlaylistClass = FindClass("FortPlaylistAthena");

        for (int i = 0; i < TUObjectArray::Num(); i++)
        {
            auto Object = TUObjectArray::GetObjectByIndex(i);

            if (Object && Object->IsA((UClass*)PlaylistClass))
            {
                auto Playlist = (UFortPlaylistAthena*)Object;

                if (FConfiguration::bForceRespawns)
                {
                    if (Playlist->HasbRespawnInAir())
                        Playlist->bRespawnInAir = true;
                    if (Playlist->HasRespawnHeight())
                    {
                        Playlist->RespawnHeight.Curve.CurveTable = nullptr;
                        Playlist->RespawnHeight.Curve.RowName = FName();
                        Playlist->RespawnHeight.Value = 20000;
                    }
                    if (Playlist->HasRespawnTime())
                    {
                        Playlist->RespawnTime.Curve.CurveTable = nullptr;
                        Playlist->RespawnTime.Curve.RowName = FName();
                        Playlist->RespawnTime.Value = 3;
                    }
                    Playlist->RespawnType = 1; // InfiniteRespawnExceptStorm
                    if (Playlist->HasbAllowJoinInProgress())
                        Playlist->bAllowJoinInProgress = true;
                    // if (Playlist->HasbForceRespawnLocationInsideOfVolume())
                    //	Playlist->bForceRespawnLocationInsideOfVolume = true;
                    if (Playlist->HasbForceCameraFadeOnRespawn())
                        Playlist->bForceCameraFadeOnRespawn = true;
                }
                if (VersionInfo.FortniteVersion >= 10)
                {
                    auto Name = Object->Name.ToString();
                    if (Name.contains("Showdown"))
                        Playlist->UIExtensions.Add(Name.contains("ShowdownAlt") ? ArenaUIExtension : ShowdownUIExtension);
                }
            }
        }
    }

    if (VersionInfo.FortniteVersion < 24.30)
    {
        auto EditModeInputComponent = Memcury::Scanner::FindStringRef<const wchar_t*>(L"EditModeInputComponent0");

        auto rdataSect = Memcury::PE::Section::GetSection(".rdata");
        for (int i = 1; i < 0x5000; i++)
        {
            auto Addr = (uint8_t*)EditModeInputComponent.Get() + i;

            if (*Addr == 0x48 && *(Addr + 1) == 0x8D)
            {
                auto Rel = Memcury::Scanner(Addr).RelativeOffset(3);

                if (rdataSect.isInSection(Rel.Get()) && strcmp((char*)Rel.Get(), "CompleteBuildingEditInteraction") == 0)
                {
                    CompleteBuildingEditInteraction = Memcury::Scanner(Addr).ScanFor({ 0x48, 0x8D }, false).RelativeOffset(3).GetAs<void (*)(void*)>();
                    break;
                }
            }
        }

        auto SelectEditScanner = EditModeInputComponent;
        SelectEditScanner.ScanFor({ 0x48, 0x8D, 0x05 }, true, 1);

        if (VersionInfo.FortniteVersion < 24.30)
        {
            auto SelectResetScanner = SelectEditScanner;
            auto SelectResetAddr = SelectResetScanner.ScanFor({ 0x48, 0x8D, 0x05 }, true).RelativeOffset(3).Get();

            Hooking::Hook(SelectResetAddr, SelectReset, SelectResetOG);
        }

        if (VersionInfo.FortniteVersion < 11)
        {
            auto SelectEditAddr = SelectEditScanner.RelativeOffset(3).Get();

            Hooking::Hook(SelectEditAddr, SelectEdit, SelectEditOG);
        }

        if (VersionInfo.FortniteVersion < 15.20)
        {
            auto rdataSect = Memcury::PE::Section::GetSection(".rdata");
            for (int i = 1; i < 0x5000; i++)
            {
                auto Addr = (uint8_t*)EditModeInputComponent.Get() - i;

                if (*Addr == 0x48 && *(Addr + 1) == 0x8D)
                {
                    auto Rel = Memcury::Scanner(Addr).RelativeOffset(3);

                    if (rdataSect.isInSection(Rel.Get()) && strcmp((char*)Rel.Get(), "PerformBuildingEditInteraction") == 0)
                    {
                        auto PerformBuildingEditInteractionAddr = Memcury::Scanner(Addr).ScanFor({ 0x48, 0x8D }, false).RelativeOffset(3).Get();

                        Hooking::Hook(PerformBuildingEditInteractionAddr, PerformBuildingEditInteraction, PerformBuildingEditInteractionOG);
                        break;
                    }
                }
            }
        }
        // MH_EnableHook(MH_ALL_HOOKS);
    }

    CreateThread(0, 0, (LPTHREAD_START_ROUTINE)ClientThread, 0, 0, 0);
}
