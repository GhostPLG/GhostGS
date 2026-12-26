import sys

base = "ErbiumClient/ErbiumClient"

# 1) header: adicionar bWantsToSprint
hp = base + "/Public/FortPlayerControllerAthena.h"
h = open(hp, encoding="utf-8").read()

if "bWantsToSprint" not in h:
    anchor = "    DEFINE_BITFIELD_PROP(bInfiniteAmmo);"
    if anchor not in h:
        print("ancora header nao encontrada")
        sys.exit(1)
    h = h.replace(anchor, anchor + chr(10) + "    DEFINE_BITFIELD_PROP(bWantsToSprint);", 1)
    open(hp, "w", encoding="utf-8").write(h)
    print("header atualizado")
else:
    print("header ja ok")

# 2) cpp
cp = base + "/Private/Client.cpp"
s = open(cp, encoding="utf-8").read()

if "ApplySprintByDefault" in s:
    print("cpp ja aplicado")
    sys.exit(0)

helpers = r'''    AFortPlayerControllerAthena* GetLocalPlayerController()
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
        if (!pc->HasbWantsToSprint()) return;

        static bool wasEnabled = false;

        if (bEnabled)
            pc->bWantsToSprint = true;
        else if (wasEnabled)
            pc->bWantsToSprint = false;

        wasEnabled = bEnabled;
    }

'''

marker = "    void Tick()"
i = s.find(marker)
if i < 0:
    print("ancora Tick nao encontrada")
    sys.exit(1)
s = s[:i] + helpers + s[i:]

k = s.find("[AutoRunKM] estado=")
if k < 0:
    print("ancora estado nao encontrada")
    sys.exit(1)

close = chr(10) + "            }" + chr(10)
e = s.find(close, k)
if e < 0:
    print("fim do bloco estado nao encontrado")
    sys.exit(1)

pos = e + len(close)
s = s[:pos] + chr(10) + "            ApplySprintByDefault(GetLocalPlayerController());" + chr(10) + s[pos:]

open(cp, "w", encoding="utf-8").write(s)
print("Client.cpp atualizado")
