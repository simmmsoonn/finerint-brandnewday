"""get.py name url [name url ...]   download, and put the text in txt/name.txt (pages marked)
get.py all                       every document of sources.json that isn't there yet
SEC asks automated users for a contact address: export SEC_CONTACT="you@example.com" first"""
import sys,subprocess,os,re,html,json
from concurrent.futures import ThreadPoolExecutor
os.makedirs("dl",exist_ok=True); os.makedirs("txt",exist_ok=True)
def one(a):
    n,u=a; f=f"dl/{n}"; 
    if any(b in u for b in("hkex","irasia","aconnect.com.hk","ir-cloud","wisdomir","moomoo","futunn","dfcfw")): return n+" REFUSED: HKEX or mirror"
    who=os.environ.get("SEC_CONTACT","")
    if "sec.gov" in u and "@" not in who: return n+" STOPPED: set SEC_CONTACT first"
    ua="FinanceResearch "+who if "sec.gov" in u else "Mozilla/5.0"
    if not os.path.exists(f):
        q=subprocess.run(["curl","-sL",*(["--compressed"] if "sec.gov" in u else []),"-m","180","-A",ua,"-o",f,"-w","%{http_code}",u],capture_output=True,text=True); c=q.stdout
        if q.returncode:  # a download that ran out of time leaves half a file
            if os.path.exists(f): os.remove(f)
            return f"{n} {c} FAILED, curl error {q.returncode}. Run it again"
    else: c="cached"
    if not os.path.exists(f): return f"{n} {c} FAILED, empty answer"
    if c not in("200","cached"): os.remove(f); return f"{n} {c} FAILED, nothing saved"
    b=open(f,"rb").read()
    if b[:4]==b"%PDF":
        import pymupdf as fitz
        try: d=fitz.open(f); t="".join(f"\n--- p{i+1}\n"+p.get_text(sort=True) for i,p in enumerate(d))
        except Exception as e: return f"{n} {c} bad pdf {e}"
        k=len(d)
    else:
        t=b.decode("utf8","ignore"); t=re.sub(r"(?is)<(script|style).*?</\1>","",t)
        t=re.sub(r"(?i)</t[dh]>"," | ",t); t=re.sub(r"(?i)</(tr|p|div|h\d)>|<br[^>]*>","\n",t); t=html.unescape(re.sub(r"<[^>]+>","",t))
        t=re.sub(r"[ \t\xa0]+"," ",t); t=re.sub(r"(\| )+","| ",t); t=re.sub(r"\n\s*\n+","\n",t); k="html"
    open(f"txt/{n}.txt","w").write(t); return f"{n} {c} pages={k} chars={len(t)}"
a=sys.argv[1:]
if a==["all"]: a=[x for n,u in json.load(open("sources.json")).items() if not os.path.exists(f"txt/{n}.txt") for x in (n,u)]
with ThreadPoolExecutor(4) as x:
    for r in x.map(one,zip(a[::2],a[1::2])): print(r,flush=True)
