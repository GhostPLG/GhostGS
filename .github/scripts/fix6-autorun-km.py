import sys

path = "ErbiumClient/ErbiumClient/Private/Client.cpp"
src = open(path, encoding="utf-8").read()

if "SetDisplayText" in src:
    print("ja aplicado")
    sys.exit(0)

anchor = "    void EnsureRowOn(const SDK::UObject* OptionsData, int32 InstanceIndex)"
if anchor not in src:
    print("ancora EnsureRowOn nao encontrada")
    sys.exit(1)

block = r'''    // ---- FText via KismetTextLibrary::Conv_StringToText ----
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

'''

src = src.replace(anchor, block + anchor, 1)

call_anchor = '        printf("[AutoRunKM] linha inserida apos ToggleSprint'
i = src.find(call_anchor)
if i < 0:
    print("anchor do printf nao encontrado")
    sys.exit(1)

call_block = '        const bool bNamed = SetDisplayText(Dst, L"Sprint by Default");\n        printf("[AutoRunKM] nome aplicado=%d\\n", bNamed ? 1 : 0);\n\n'
src = src[:i] + call_block + src[i:]

open(path, "w", encoding="utf-8").write(src)
print("Client.cpp atualizado (rename via Conv_StringToText)")
