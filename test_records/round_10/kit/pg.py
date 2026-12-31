"""pg.py name p1[-p2],... [regex]: squeezed lines of given pdf pages"""
import sys,re
t=open(f"txt/{sys.argv[1]}.txt").read(); P=dict((int(a),b) for a,b in re.findall(r"--- p(\d+)\n(.*?)(?=\n--- p\d+\n|\Z)",t,re.S))
rx=re.compile(sys.argv[3],re.I) if len(sys.argv)>3 else None
for r in sys.argv[2].split(","):
    a,_,b=r.partition("-")
    for p in range(int(a),int(b or a)+1):
        print(f"[p{p}]")
        for l in P.get(p,"").split("\n"):
            l=re.sub(r"\s+"," ",l).strip()
            if l and re.search(r"\d",l) and (not rx or rx.search(l)): print(l[:165])
