"""split.py /path/to/repo   checks that the rules are the frozen ones, then cuts them into rules/"""
import os,sys,hashlib
FROZEN="b1a50572a014604f4707e48d5cf07abddfa8bc813745e4382e53511e17a38378"  # rule version 12, plan.md
b=open(os.path.join(sys.argv[1],"due_diligence_agent_finance_reference_1.md"),"rb").read()
if hashlib.sha256(b).hexdigest()!=FROZEN: sys.exit("STOP: this isn't the frozen version 12. Use the branch finance/version-12 without changes.")
t=b.decode()
def sec(a,b): return t[t.index("\n"+a):t.index("\n"+b)]
os.makedirs("rules",exist_ok=True)
w=lambda n,s:open("rules/"+n,"w").write(s)
w("1_common_A1.3_A2.md",sec("### A1.3","## A3. "))
w("2_lending_A3.md",sec("## A3. ","## A4. "))
w("3_shares_banks_insurers_A4.md",sec("## A4. ","## A5. "))
w("4_startups_A5.md",sec("## A5. ","## A6. "))
w("5_cash_A6_bonds_A7_funds_A8_gold_A9_alternatives_A10.md",sec("## A6. ","## A11. "))
w("6_audit_opinions_A11.9_and_pass_standard_C5.md",sec("### A11.9","### A11.10")+"\n"+t[t.index("**When a round passes"):t.index("**When a rule passes")])

print("Frozen version 12 confirmed. Files:",*sorted(os.listdir("rules")),sep="\n  ")
