import sys

cp = "ErbiumClient/ErbiumClient/Private/Client.cpp"
src = open(cp, encoding="utf-8").read()
lines = src.split("\n")

changed = False
out = []
for ln in lines:
    if ln.strip() == "DiagRowChildren();":
        changed = True
        continue
    out.append(ln)

res = []
i = 0
while i < len(out):
    ln = out[i]
    if ln.strip().startswith("if (f9Now") and len(res) > 0:
        # coletar bloco ate f9Down
        j = i + 1
        body = []
        while j < len(out) and out[j].strip() != "f9Down = f9Now;":
            body.append(out[j])
            j += 1
        has_brace = any(b.strip() == "{" for b in body)
        if not has_brace:
            res.append("            if (f9Now && !f9Down)")
            res.append("            {")
            for b in body:
                res.append(b)
            res.append("            }")
            changed = True
        else:
            res.append(ln)
            for b in body:
                res.append(b)
        i = j
        continue
    res.append(ln)
    i += 1

if not changed:
    print("nada a fazer")
    sys.exit(0)

open(cp, "w", encoding="utf-8").write("\n".join(res))
print("Client.cpp atualizado (fixf9)")
