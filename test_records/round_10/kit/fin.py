"""Finance reference v7 helpers. floating = ALL borrowings except leases (A3.5). Same units in, ratios out. None = not found."""
def lender(name,ebitda,tax,mcapex,interest,due,leases_due=0,cash=0,lines=0,capex=0,div=0,floating=0,
           ebit=None,netdebt=None,debt=None,equity=None,perps=0,liab=None,assets=None,ca=None,cl=None,inv=0,
           ocf=None,ocf_prev=None,demand=None,show=True):
    def core(e,i,ln=lines,d=due):
        left=e-tax-i
        l16=(e-tax-mcapex)/i if i else float("inf")
        l17=(cash+ln+max(left,0))/(d+leases_due+capex+div+max(-left,0))
        return l16,l17
    r={}
    r["L1"]=(ebitda-tax-mcapex)/(interest+due)
    r["L16"],r["L17"]=core(ebitda,interest)
    r["L17 no lines"]=core(ebitda,interest,0)[1]
    if demand is not None: r["L17 on demand"]=core(ebitda,interest,lines,demand)[1]
    for n,cut,up in(("Down",.8 if ebitda>=0 else 1.2,.01),("Severe",.65 if ebitda>=0 else 1.35,.02)):
        a,b=core(ebitda*cut,interest+floating*up); r[f"L16 {n}"],r[f"L17 {n}"]=a,b
    if ebit is not None: r["L2"]=ebit/interest
    r["L13"]=ebitda/interest
    if netdebt is not None and ebitda>0: r["L3"]=netdebt/ebitda
    if debt is not None and ebitda>0: r["L4"]=debt/ebitda
    r["L5"]=(cash+lines)/due if due else None
    if equity is not None and netdebt is not None: r["L8"]=(netdebt+perps)/(equity-perps) if equity-perps>0 else "n/m"
    if liab and assets: r["L9"]=liab/assets
    if ca and cl: r["L6"]=ca/cl; r["L7"]=(ca-inv)/cl
    if ocf is not None: r["L18"]=(ocf,ocf_prev)
    if show: print(f"{name}: "+", ".join(f"{k} {v:.2f}x" if isinstance(v,float) else f"{k} {v}" for k,v in r.items()))
    return r
def annuity(p,rate,years):
    """yearly interest, principal for monthly level payments"""
    m=rate/12;n=int(years*12);pay=p*m/(1-(1+m)**-n);b=p;out=[]
    for y in range(int(years)):
        i=q=0
        for _ in range(12):
            x=b*m;i+=x;q+=pay-x;b-=pay-x
        out.append((i,q))
    return out
def t3(name,flow,loan,other,cash=0,lines=0):
    """flow: yearly EBITDA-tax-mcapex; loan: [(int,prin)]; other: [(int,prin)] per year"""
    a=[flow/((i+q)+(oi+oq)) for (i,q),(oi,oq) in zip(loan,other)]
    c=cash+lines;b=[]
    for (i,q),(oi,oq) in zip(loan,other):
        use=i+q+oi+oq; b.append((flow+c)/use); c=max(flow+c-use,0)
    print(f"  T3 {name}: business cash "+" ".join(f"{x:.2f}" for x in a)+" | with cash "+" ".join(f"{x:.2f}" for x in b)); return a,b
def val(f,g0,r,gt=.03,shift=0):
    g1=g0+shift;v=0
    for t in range(1,11):
        g=g1+(gt-g1)*(t-1)/9;f*=1+g;v+=f/(1+r)**t
    return v+f*(1+gt)/(r-gt)/(1+r)**10
def dcf(name,fcf,g,r,netcash,minority,shares,fx,price):
    """r already floored at 8%"""
    def ret(v,rr=r): return (v*(1-.00217)/price)**(1/3)*(1+rr)-1 if v>0 else None
    sh=lambda ev:(ev+netcash-minority)/shares*fx
    bear,base,bull=(sh(val(fcf,g,r,shift=s)) for s in(-.05,0,.05)); w=.25*bear+.5*base+.25*bull
    lo,hi=-.5,3
    for _ in range(80):
        m=(lo+hi)/2; v=sh(.25*val(fcf,m,r,shift=-.05)+.5*val(fcf,m,r)+.25*val(fcf,m,r,shift=.05))
        lo,hi=(m,hi) if v<price else (lo,m)
    z=sh(.25*val(fcf,0,r,shift=-.05)+.5*val(fcf,0,r)+.25*val(fcf,0,r,shift=.05))
    f=lambda x:"n/m" if x is None else f"{x:.1%}"
    print(f"{name}: bear {bear:.2f} base {base:.2f} bull {bull:.2f} weighted {w:.2f} | return {f(ret(w))} bear {f(ret(bear))} | price needs g {m:.1%} | at 0% growth {z:.2f} {f(ret(z))}")
    return w,ret(w),ret(bear)
