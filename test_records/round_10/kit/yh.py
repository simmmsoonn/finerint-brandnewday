import json,subprocess,datetime as d,urllib.parse as u
from concurrent.futures import ThreadPoolExecutor
ts=lambda x:int(d.datetime.fromisoformat(x).replace(tzinfo=d.timezone.utc).timestamp())
def get(url): return json.loads(subprocess.run(["curl","-s","-m","20","-A","Mozilla/5.0",url],capture_output=True,text=True).stdout)
def hist(s,a,b,iv="1d",adj=False):
    r=get(f"https://query1.finance.yahoo.com/v8/finance/chart/{u.quote(s)}?period1={ts(a)}&period2={ts(b)+86400}&interval={iv}")["chart"]["result"][0]
    c=r["indicators"]["adjclose"][0]["adjclose"] if adj else r["indicators"]["quote"][0]["close"]
    return {d.datetime.fromtimestamp(t,d.timezone.utc).date().isoformat():x for t,x in zip(r["timestamp"],c) if x}
def px(s,day):
    a=(d.date.fromisoformat(day)-d.timedelta(8)).isoformat(); h=hist(s,a,day); return h[max(h)]
def beta(s,day,idx="^HSI"):
    a=(d.date.fromisoformat(day)-d.timedelta(1826)).isoformat(); wk=lambda h:{d.date.fromisoformat(k).isocalendar()[:2]:v for k,v in h.items()}
    x=wk(hist(s,a,day,"1wk",True)); y=wk(hist(idx,a,day,"1wk",True)); k=sorted(set(x)&set(y)); 
    X=[x[k[i]]/x[k[i-1]]-1 for i in range(1,len(k))]; Y=[y[k[i]]/y[k[i-1]]-1 for i in range(1,len(k))]
    mx,my=sum(X)/len(X),sum(Y)/len(Y); return sum((p-mx)*(q-my) for p,q in zip(X,Y))/sum((q-my)**2 for q in Y),len(X)
def fund(s,items,a="2021-01-01",b="2026-12-01"):
    t=",".join("annual"+i for i in items)
    r=get(f"https://query1.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/{u.quote(s)}?type={t}&period1={ts(a)}&period2={ts(b)}")["timeseries"]["result"]; o={}
    for z in r:
        k=z["meta"]["type"][0]
        for e in z.get(k) or []:
            if e: o.setdefault(e["asOfDate"],{})[k[6:]]=e["reportedValue"]["raw"]; o[e["asOfDate"]]["cur"]=e.get("currencyCode")
    return dict(sorted(o.items()))
