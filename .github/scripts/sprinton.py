import sys

cp = "ErbiumClient/ErbiumClient/Private/Client.cpp"
s = open(cp, encoding="utf-8").read()

if "SPRINT_ON_DEFAULT" in s:
    print("ja aplicado")
    sys.exit(0)

old1 = """    void LoadSprintPref()
    {
        std::ifstream f(SprintPrefFile());
        if (!f) return;"""

new1 = """    void LoadSprintPref()
    {
        g_bSprintByDefault = true; // SPRINT_ON_DEFAULT
        std::ifstream f(SprintPrefFile());
        if (!f) return;"""

if old1 not in s:
    print("ancora LoadSprintPref nao encontrada")
    sys.exit(1)
s = s.replace(old1, new1, 1)

old2 = "        if (!pc->HasbWantsToSprint()) return;"
new2 = ("        if (!pc->HasbWantsToSprint())\n"
        "        {\n"
        "            static bool logged = false;\n"
        "            if (!logged) { logged = true; printf(\"[AutoRunKM] bWantsToSprint ausente no controller\\n\"); }\n"
        "            return;\n"
        "        }\n"
        "        static bool loggedOn = false;\n"
        "        if (bEnabled && !loggedOn) { loggedOn = true; printf(\"[AutoRunKM] sprint aplicado (bWantsToSprint=1)\\n\"); }")

if old2 not in s:
    print("ancora HasbWantsToSprint nao encontrada")
    sys.exit(1)
s = s.replace(old2, new2, 1)

open(cp, "w", encoding="utf-8").write(s)
print("Client.cpp atualizado (sprint on por padrao + diag)")
