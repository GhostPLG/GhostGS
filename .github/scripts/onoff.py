import sys

cp = "ErbiumClient/ErbiumClient/Private/Client.cpp"
s = open(cp, encoding="utf-8").read()

if "ParseSprintOnOff" in s:
    print("ja aplicado")
    sys.exit(0)

helpers = r'''    int32 ParseSprintOnOff(const wchar_t* s, int32 len)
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

'''

anchor = "    wchar_t g_SprintStr[64] = { 0 };"
if anchor not in s:
    print("ancora g_SprintStr nao encontrada")
    sys.exit(1)
s = s.replace(anchor, helpers + anchor, 1)

old = '''        memcpy(g_SprintStr, nowStr, sizeof(nowStr));
        g_SprintStrLen = nowLen;
        g_bSprintByDefault = !g_bSprintByDefault;
        SaveSprintPref();
        printf("[AutoRunKM] toggle pela opcao = %d\\n", g_bSprintByDefault ? 1 : 0);'''

new = '''        const int32 onOff = ParseSprintOnOff(nowStr, nowLen);
        memcpy(g_SprintStr, nowStr, sizeof(nowStr));
        g_SprintStrLen = nowLen;
        if (onOff < 0)
        {
            LogSprintText("texto novo nao reconhecido", nowStr, nowLen);
            return;
        }
        if (g_bSprintByDefault == (onOff != 0))
        {
            printf("[AutoRunKM] opcao ja estava em %d\\n", onOff);
            return;
        }
        g_bSprintByDefault = (onOff != 0);
        SaveSprintPref();
        printf("[AutoRunKM] toggle pela opcao = %d\\n", g_bSprintByDefault ? 1 : 0);'''

if old not in s:
    print("ancora do toggle nao encontrada")
    sys.exit(1)
s = s.replace(old, new, 1)

f8 = 'printf("[AutoRunKM] hotkey toggle = %d\\n", g_bSprintByDefault ? 1 : 0);'
if f8 not in s:
    print("ancora do hotkey nao encontrada")
    sys.exit(1)
s = s.replace(f8, f8 + "\n                MirrorRecordState();", 1)

rec = 'printf("[AutoRunKM] record encontrado\\n");'
if rec in s:
    s = s.replace(rec, rec + " MirrorRecordState();", 1)

open(cp, "w", encoding="utf-8").write(s)
print("Client.cpp atualizado (onoff)")
