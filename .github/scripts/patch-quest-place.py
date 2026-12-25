import sys

path = "Erbium/FortniteGame/Private/FortQuestManager.cpp"
src = open(path, encoding="utf-8").read()
marker = "void UFortQuestManager::ProgressPlacementObjectives"
idx = src.find(marker)
if idx < 0:
    print("ProgressPlacementObjectives nao encontrada")
    sys.exit(1)

end = src.find("\nvoid UFortQuestManager::", idx + 10)
if end < 0:
    end = len(src)
block = src[idx:end]

pairs = [
    ('ObjectiveName == "daily_athena_solo_top50"',
     '(ObjectiveName == "daily_athena_solo_top50" || ObjectiveName == "daily_athena_solo_top50_v2")'),
    ('ObjectiveName == "daily_athena_solo_top25_v2"',
     '(ObjectiveName == "daily_athena_solo_top25_v2" || ObjectiveName == "daily_athena_solo_top25")'),
    ('ObjectiveName == "daily_athena_squad_top12"',
     '(ObjectiveName == "daily_athena_squad_top12" || ObjectiveName == "daily_athena_squad_top12_v2")'),
    ('ObjectiveName == "daily_athena_squad_top6_v2"',
     '(ObjectiveName == "daily_athena_squad_top6_v2" || ObjectiveName == "daily_athena_squad_top6")'),
]

changed = 0
for old, new in pairs:
    if old in block:
        block = block.replace(old, new, 1)
        changed += 1

if changed == 0:
    print("nenhum nome de objetivo encontrado")
    sys.exit(1)

src = src[:idx] + block + src[end:]
open(path, "w", encoding="utf-8").write(src)
print("FortQuestManager.cpp atualizado: %d nomes de colocacao" % changed)
