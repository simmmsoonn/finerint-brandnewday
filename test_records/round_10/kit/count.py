"""count.py lock 1          join check1/summary_A..D.json, print its fingerprint, move check1 to locked/
count.py lock 2          the same for check2
count.py result          compare the two checks with the rule of rounds 8 and 9
count.py record REPO     write first_check.md and second_check.md, and print the table for the test log"""
import json,hashlib,os,re,shutil,sys
KEYS="case entity decision row key_figures high_families warnings crucial_missing full_test evidence_supports why_supported_or_not rule_problems".split()
def lock(n):
    d=[]
    for x in "ABCD": d+=json.load(open(f"check{n}/summary_{x}.json",encoding="utf8"))
    d.sort(key=lambda c:int(c["case"]))
    assert [int(c["case"]) for c in d]==list(range(1,31)),"cases missing or double"
    for c in d:
        assert set(KEYS)<=set(c),(c["case"],"key missing",set(KEYS)-set(c))
        assert c["evidence_supports"] in("yes","doubtful","no"),(c["case"],c["evidence_supports"])
    s=json.dumps(d,indent=1,ensure_ascii=False); os.makedirs("locked",exist_ok=True)
    assert not os.path.exists(f"locked/lock{n}.json"),"already locked"
    open(f"locked/lock{n}.json","w",encoding="utf8").write(s); shutil.move(f"check{n}",f"locked/check{n}")
    print(f"Check {n} locked. SHA-256: {hashlib.sha256(s.encode()).hexdigest()}")
load=lambda n: json.load(open(f"locked/lock{n}.json",encoding="utf8"))
def rows():
    for x,y in zip(load(1),load(2)):
        s=(x["evidence_supports"],y["evidence_supports"]); agree=x["decision"].strip()==y["decision"].strip()
        yield x,y,s,agree,agree and "no" not in s and s!=("doubtful","doubtful")
def result():
    r=list(rows())
    for x,y,s,agree,ok in r: print(x["case"],x["entity"][:36],"|",x["decision"],"|",y["decision"],"|",*s,"|","PASS" if ok else "NO")
    print("\nCases that pass (before point 1, see README):",sum(o[4] for o in r),"of 30, target 27")
    print("Point 2, full tests in both checks:",sum(bool(o[0]["full_test"] and o[1]["full_test"]) for o in r),"of 30, at least 25")
    print("Point 3, wrong or doubtful for both:",[o[0]["case"] for o in r if "no" in o[2] or o[2]==("doubtful","doubtful")])
    print("Point 4, same decision:",sum(o[3] for o in r),"of 30, at least 27")
    print("Point 1, look at these by hand:",[(o[0]["case"],o[0]["decision"],o[0]["crucial_missing"]) for o in r if not (o[0]["full_test"] and o[1]["full_test"])])
def cl(s):
    s="none" if s in(None,"",[]) else "; ".join(map(str,s)) if isinstance(s,list) else str(s)
    return re.sub(r"\s*[\u2013\u2014]\s*"," to ",s.strip())
def record(repo):
    for n,w in((1,"first"),(2,"second")):
        o=[f"# Round 10, {w} check\n\nAI check of rule version 12. Written before the two checks were compared. Known errors are listed in the test log, not corrected here.\n"]
        for c in load(n): o.append(f"## {c['case']}. {c['entity']}\n\n**{c['decision']}.** {cl(c['row'])}\n\n- **Figures:** {cl(c['key_figures'])}\n- **High:** {cl(c['high_families'])}\n- **Warnings:** {cl(c['warnings'])}\n- **Crucial figures missing:** {cl(c['crucial_missing'])} Full test: {'yes' if c['full_test'] else 'no'}\n- **Does the evidence support it?** {c['evidence_supports'].capitalize()}. {cl(c['why_supported_or_not'])}\n- **Rule problems:** {cl(c['rule_problems'])}\n")
        open(os.path.join(repo,"test_records/round_10",f"{w}_check.md"),"w",encoding="utf8").write("\n".join(o))
    print("| # | Case | First check | Second check | Evidence supports it? | Passes? |\n|---|---|---|---|---|---|")
    for x,y,s,agree,ok in rows(): print(f"| {x['case']} | {x['entity']} | {x['decision']} | {y['decision']} | {s[0]} / {s[1]} | {'Yes' if ok else '**No**'} |")
a=sys.argv[1:]
if a[:1]==["lock"] and a[1:] in(["1"],["2"]): lock(a[1])
elif a==["result"]: result()
elif a[:1]==["record"] and len(a)==2: record(a[1])
else: print(__doc__)
