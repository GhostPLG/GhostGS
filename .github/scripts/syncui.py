import sys

cp = "ErbiumClient/ErbiumClient/Private/Client.cpp"
s = open(cp, encoding="utf-8").read()

if "SyncSprintTextToState" in s:
    print("ja aplicado")
    sys.exit(0)

block = r'''    int32 g_IgnoreTextTicks = 0;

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

'''

anchor = "    void PollCheckBox()"
if anchor not in s:
    print("ancora PollCheckBox nao encontrada")
    sys.exit(1)
s = s.replace(anchor, block + anchor, 1)

old = "        const int32 onOff = ParseSprintOnOff(nowStr, nowLen);"
new = ('''        if (g_IgnoreTextTicks > 0)
        {
            memcpy(g_SprintStr, nowStr, sizeof(nowStr));
            g_SprintStrLen = nowLen;
            printf("[AutoRunKM] texto mudou durante janela de sincronizacao (ignorado)\\n");
            return;
        }
''' + old)
if old not in s:
    print("ancora onOff nao encontrada")
    sys.exit(1)
s = s.replace(old, new, 1)

old2 = "            MirrorRecordState(); // MIRROR_EVERY_TICK"
if old2 not in s:
    print("ancora MIRROR_EVERY_TICK nao encontrada")
    sys.exit(1)

add = (old2
       + "\n            SyncSprintTextToState();"
       + "\n\n            static bool f10Down = false;"
       + "\n            const bool f10Now = (GetAsyncKeyState(VK_F10) & 0x8000) != 0;"
       + "\n            if (f10Now && !f10Down)")
s = s.replace(old2, add, 1)

old3 = "            if (f10Now && !f10Down)"
idx = s.find(old3)
if idx < 0:
    print("ancora f10 nao encontrada")
    sys.exit(1)
insert_at = idx + len(old3)
s = s[:insert_at] + "\n                DiagTextRotator();" + s[insert_at:]

open(cp, "w", encoding="utf-8").write(s)
print("Client.cpp atualizado (syncui)")
