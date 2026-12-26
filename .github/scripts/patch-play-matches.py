import sys

path = "Erbium/FortniteGame/Private/FortQuestManager.cpp"
src = open(path, encoding="utf-8").read()

if "play matches objective matched" in src:
    print("ja aplicado")
    sys.exit(0)

key = "placement candidate | quest=%s | objective=%s"
i = src.find(key)
if i < 0:
    print("log de placement candidate nao encontrado")
    sys.exit(1)

end = src.find(";", i)
if end < 0:
    print("fim da instrucao nao encontrado")
    sys.exit(1)

block = '''

            if (ObjectiveName == "daily_athena_play_matches_v3" ||
                ObjectiveName == "daily_athena_play_matches" ||
                ObjectiveName == "athena_battlepass_play_matches")
            {
                Diagnostics::Log("[Quests] play matches objective matched | objective=%s", ObjectiveName.c_str());
                ProgressQuest(this, FortPC, Quest, Objective.BackendName, 1, nullptr);
                continue;
            }'''

src = src[: end + 1] + block + src[end + 1 :]
open(path, "w", encoding="utf-8").write(src)
print("FortQuestManager.cpp atualizado: play_matches reportado no fim da partida")
