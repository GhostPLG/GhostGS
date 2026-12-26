import sys

cp = "ErbiumClient/ErbiumClient/Private/Client.cpp"
s = open(cp, encoding="utf-8").read()

if "InvertChangedDetour" in s:
    print("ja aplicado")
    sys.exit(0)

# 1) includes
if "<fstream>" not in s:
    s = s.replace("#include <windows.h>", "#include <windows.h>\n#include <fstream>", 1)

# 2) novo bloco de estado/hooks antes de "    void Tick()"
block = r'''    // ---- Sprint by Default: estado proprio (nao usa mais o InvertAcceptAndBack) ----
    bool  g_bSprintByDefault = false;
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

    void InstallSprintHooks()
    {
        if (g_bHooksTried) return;
        g_bHooksTried = true;

        const SDK::UClass* cls = SDK::FindClass("FortOptionsMenuSetting");
        if (!cls) { printf("[AutoRunKM] hook: classe FortOptionsMenuSetting nao encontrada\n"); return; }

        const SDK::UObject* cdo = cls->GetDefaultObj();
        if (!cdo) { printf("[AutoRunKM] hook: sem CDO\n"); return; }

        SDK::UFunction* changed = cdo->GetFunction("InvertAcceptAndBackChanged");
        SDK::UFunction* getter  = cdo->GetFunction("GetInvertAcceptAndBack");
        if (!changed || !getter)
        {
            printf("[AutoRunKM] hook: funcoes ausentes changed=%d getter=%d\n",
                changed ? 1 : 0, getter ? 1 : 0);
            return;
        }

        if (changed->GetNativeFunc()) changed->SetNativeFunc((void*)InvertChangedDetour);
        if (getter->GetNativeFunc())  getter->SetNativeFunc((void*)GetInvertDetour);

        printf("[AutoRunKM] hooks instalados\n");
    }

'''

anchor = "    void Tick()"
if anchor not in s:
    print("ancora Tick nao encontrada")
    sys.exit(1)
s = s.replace(anchor, block + anchor, 1)

# 3) Init: carregar pref e instalar hooks
init_anchor = "        printf(\"[AutoRunKM] init\\n\");"
if init_anchor not in s:
    print("ancora init nao encontrada")
    sys.exit(1)
s = s.replace(init_anchor, init_anchor + "\n        LoadSprintPref();\n        InstallSprintHooks();", 1)

# 4) Tick: trocar leitura do record pelo estado proprio
a = s.find("            const bool bNow =")
b = s.find("ApplySprintByDefault(GetLocalPlayerController());")
if a < 0 or b < 0 or b < a:
    print("ancoras do estado nao encontradas")
    sys.exit(1)
b_end = b + len("ApplySprintByDefault(GetLocalPlayerController());")

new_state = ("            InstallSprintHooks();\n"
             "\n"
             "            if (g_bSprintByDefault != bEnabled)\n"
             "            {\n"
             "                bEnabled = g_bSprintByDefault;\n"
             "                printf(\"[AutoRunKM] estado=%d\\n\", bEnabled ? 1 : 0);\n"
             "            }\n"
             "\n"
             "            ApplySprintByDefault(GetLocalPlayerController());")

s = s[:a] + new_state + s[b_end:]

open(cp, "w", encoding="utf-8").write(s)
print("Client.cpp atualizado (estado proprio + hooks)")
