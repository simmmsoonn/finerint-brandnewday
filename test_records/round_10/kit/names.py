"""names.py /path/to/repo name [name ...]   was this name ever used? Ignores capitals, spaces and punctuation"""
import sys,glob,re,os
R=os.path.join(sys.argv[1],"")
fs=[R+"test_log.md",R+"due_diligence_agent_finance_reference_1.md"]+glob.glob(R+"test_records/**/*.md",recursive=True)
for n in sys.argv[2:]:
    k=re.sub(r"[^a-z0-9\u4e00-\u9fff]","",n.lower()); h=[]
    for f in fs:
        for i,l in enumerate(open(f,encoding="utf8"),1):
            if k in re.sub(r"[^a-z0-9\u4e00-\u9fff]","",l.lower()): h.append(f"{f[len(R):]}:{i}")
    print(n,len(h),h[:6])
