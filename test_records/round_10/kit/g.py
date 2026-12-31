import re,sys
pat=re.compile(sys.argv[1],re.I); lim=int(sys.argv[2])
for n in sys.argv[3:]:
    print("===",n); k=0; page=0
    for i,l in enumerate(open(f"txt/{n}.txt",errors="ignore"),1):
        m=re.match(r"--- p(\d+)",l)
        if m: page=m[1]
        if pat.search(l) and k<lim: k+=1; print(f"p{page} {i}: "+re.sub(r"\s+"," ",l)[:200])
