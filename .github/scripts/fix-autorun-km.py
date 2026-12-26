import sys

path = "ErbiumClient/ErbiumClient/Private/Client.cpp"
src = open(path, encoding="utf-8").read()

if "FMemory::Malloc" in src:
    print("ja corrigido")
    sys.exit(0)

old = "void* NewData = malloc((size_t)NewMax * kSettingDataSize);"
new = "void* NewData = FMemory::Malloc((size_t)NewMax * kSettingDataSize);"

if old not in src:
    print("linha do malloc nao encontrada")
    sys.exit(1)

src = src.replace(old, new)

open(path, "w", encoding="utf-8").write(src)
print("Client.cpp corrigido")
