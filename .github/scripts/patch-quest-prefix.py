import re
import sys

path = "Erbium/FortniteGame/Private/FortQuestManager.cpp"
src = open(path, encoding="utf-8").read()
orig = src

decl = "auto QuestName = QuestDefinition->Name.ToString();"
if decl not in src:
    print("declaracao de QuestName nao encontrada")
    sys.exit(1)

if "QuestNameUpper" not in src:
    insertion = decl + (
        "\n        std::string QuestNameUpper = QuestName;"
        "\n        for (auto& Ch : QuestNameUpper)"
        "\n            if (Ch >= 'a' && Ch <= 'z') Ch = (char)(Ch - 32);"
    )
    src = src.replace(decl, insertion, 1)

pattern = re.compile(
    r'if \(QuestName\.find\("AthenaDaily", 0\) != 0 &&\s*\n\s*'
    r'QuestName\.find\("Athena_BattlePass_", 0\) != 0\)\s*\n\s*return;'
)
replacement = (
    'if (QuestNameUpper.rfind("ATHENADAILY", 0) != 0 &&\n'
    '            QuestNameUpper.rfind("ATHENA_BATTLEPASS", 0) != 0 &&\n'
    '            QuestNameUpper.rfind("ATHENABATTLEPASS", 0) != 0)\n'
    '            return;'
)
src, count = pattern.subn(replacement, src)
if count == 0:
    print("padrao do filtro de nome nao encontrado")
    sys.exit(1)

if src == orig:
    print("nada alterado")
    sys.exit(1)

open(path, "w", encoding="utf-8").write(src)
print("FortQuestManager.cpp atualizado (filtro de nome case-insensitive)")
