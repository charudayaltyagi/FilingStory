"""Cross-record validation, financial selection and deterministic story."""
import json, math
from collections import defaultdict
from datetime import date
from validation import InputError, clean_string, issue, load_input, normalize, fy_label

def check_records(records, issues):
    ids=defaultdict(list); identical={}
    for r in records:
        if not isinstance(r["raw"],dict):continue
        normalized=dict(r["raw"])
        if r["date"]:normalized["filed"]=r["date"]
        # Use canonical normalized content; retain every original source.
        key=json.dumps(normalized,sort_keys=True,ensure_ascii=True,separators=(",",":"))
        if key in identical:
            original=identical[key]; r["duplicate"]=True;r["eligible"]=False
            issue(issues,"warning","Duplicate filing","These filings are identical after date normalization. The timeline and calculations count only the first record.","Cleaned",[original,r["index"]])
        else:
            identical[key]=r["index"]
            if r["id"]:ids[r["id"]].append(r)
    for tag,group in ids.items():
        if len(group)>1:
            for r in group:r["eligible"]=False;r["warning"]=True
            issue(issues,"critical","Conflicting filing ID","Multiple different records share the same filing ID. All are kept, but excluded from historical calculations.","Skipped conflicting records",[r["index"] for r in group])
    usable=[r for r in records if not r["duplicate"] and isinstance(r["raw"],dict)]
    incs=[r for r in usable if r["form"]=="Incorporation" and r["eligible"] and r["date"]]
    incorporation=None
    if len(incs)==1:incorporation=incs[0]
    elif len(incs)>1:
        issue(issues,"critical","Conflicting incorporation records","Multiple incorporation events exist. No single incorporation date was assumed.","Flagged",[r["index"] for r in incs])
    else:issue(issues,"warning","Incorporation date unavailable","Chronology before incorporation cannot be checked without a valid incorporation record.","Flagged")
    if incorporation:
        bad=[r for r in usable if r["date"] and r["date"]<incorporation["date"]]
        for r in bad:r["eligible"]=False;r["warning"]=True
        if bad:issue(issues,"critical","Filing before incorporation","These records predate the reported incorporation. They remain visible but are excluded from historical calculations.","Kept with warning",[incorporation["index"]]+[r["index"] for r in bad])
    ordered=sorted(usable,key=lambda r:(r["date"] is None,r["date"] or "",r["index"]))
    # Names are not verified identities. Never infer a date or unique person.
    active=set(n.casefold() for n in incorporation["values"].get("directors",[])) if incorporation else None
    director_records=[r for r in ordered if r["form"] in ("Incorporation","Director left","Director joined")]
    no_din=[r["index"] for r in director_records if not r["raw"].get("din") and not r["raw"].get("director_din")]
    if no_din:issue(issues,"info","Director identities not verified","Director names are supplied without unique DIN identifiers in these records. Director history is based on reported names only.","Kept with limitation",no_din)
    if active is not None:
        for r in ordered:
            if not r["eligible"] or r["form"] not in ("Director joined","Director left"):continue
            name=r["values"].get("name")
            if not name:continue
            k=name.casefold()
            if r["form"]=="Director joined":
                if k in active:issue(issues,"warning","Possible duplicate director appointment","A matching director name already appears in the known director history. Names alone do not verify identity.","Kept with warning",[r["index"]])
                active.add(k)
            else:
                if k not in active:issue(issues,"warning","Director departure without known appointment","This name does not match the available appointment history; the extract may be incomplete.","Kept with warning",[r["index"]])
                active.discard(k)
    # Compare lender/amount only as possible matches, not as verified loan identities.
    loans=defaultdict(list); repayments=[]
    def loan_key(r):
        v=r["values"]; lender=v.get("lender"); amount=v.get("amount_inr")
        return (lender.casefold(),amount) if lender and amount is not None else None
    for r in ordered:
        if not r["eligible"]:continue
        if r["form"]=="Loan registered" and loan_key(r):loans[loan_key(r)].append(r)
        elif r["form"]=="Loan repaid" and loan_key(r):repayments.append(r)
    # Binary search per lender/amount to avoid quadratic scans on long inputs.
    from bisect import bisect_right
    loan_dates={k:[r["date"] for r in rs] for k,rs in loans.items()}
    for r in repayments:
        matches=loans.get(loan_key(r),[])
        n=bisect_right(loan_dates.get(loan_key(r),[]),r["date"])
        if n==0 and matches:
            issue(issues,"critical","Possible loan chronology contradiction","A matching lender and amount are registered after this repayment. No unique loan ID proves they are the same loan; do not infer a balance.","Kept with warning",[r["index"],matches[0]["index"]])
            r["warning"]=True;matches[0]["warning"]=True
        elif n==0:
            issue(issues,"warning","Repayment without matching registration","The supplied records do not establish a matching earlier registration. The extract may be incomplete.","Kept with warning",[r["index"]])
    return ordered,incorporation

def finances(ordered,incorporation,issues):
    groups=defaultdict(list); known_years=set()
    for r in ordered:
        if r["form"]!="Accounts" or r["fy"] is None:continue
        known_years.add(r["fy"])
        if r["eligible"]:groups[r["fy"]].append(r)
    if not known_years:
        issue(issues,"warning","No usable financial years","No account periods were reported in a supported format.","Flagged")
        return []
    first=min(known_years); last=max(known_years)
    if incorporation:
        y,m,_=map(int,incorporation["date"].split("-"))
        first=min(first,y if m>=4 else y-1)
    # Prevent unreasonable date spans from producing thousands of empty chart cells.
    if last-first>150:
        issue(issues,"warning","Unusually wide financial-year range","Only explicitly reported financial years are shown; unresolved gaps remain noted.","Kept with warning")
        years=sorted(known_years)
    else:years=list(range(first,last+1))
    allrows=[]; missing=[]
    for y in years:
        group=groups[y]; pick=None
        if len(group)==1:pick=group[0]
        elif len(group)>1:
            revised=[r for r in group if isinstance(r["raw"].get("note"),str) and r["raw"]["note"].strip().casefold()=="revised"]
            latest=max(r["date"] for r in group)
            latest_revised=[r for r in revised if r["date"]==latest]
            if len(latest_revised)==1 and all(r["date"]<latest for r in group if r is not latest_revised[0]):
                pick=latest_revised[0]
                for r in group:
                    if r is not pick:r["superseded"]=True
                issue(issues,"info","Revised accounts selected",f"FY {fy_label(y)} has an explicitly revised statement filed after the earlier accounts. The revised record is used for calculations.","Cleaned; revision retained",[r["index"] for r in group])
            elif len({(r["values"].get("revenue"),r["values"].get("profit")) for r in group})==1 and all(r.get("unit") for r in group):
                pick=group[0]
                issue(issues,"warning","Repeated accounts for the same year",f"FY {fy_label(y)} has matching normalized financial values in multiple filings. Values are counted once; all filings remain visible.","Cleaned",[r["index"] for r in group])
            else:
                issue(issues,"critical","Unresolved conflicting accounts",f"FY {fy_label(y)} contains different accounts without a clear later explicit revision. No values were chosen.","Skipped year",[r["index"] for r in group])
        row=dict(year=y,label=fy_label(y),revenue=None,profit=None,revenue_yoy=None,profit_yoy=None,revenue_delta=None,profit_delta=None,refs=[],comparison_refs=[],warning=False,state="Not reported")
        if pick:
            row.update(revenue=pick["values"].get("revenue"),profit=pick["values"].get("profit"),refs=[pick["index"]],warning=pick["warning"],state="Reported")
            if row["revenue"] is None and row["profit"] is None:row["state"]="Unavailable"
        elif y in known_years:row["state"]="Unavailable";row["refs"]=[r["index"] for r in ordered if r["form"]=="Accounts" and r["fy"]==y]
        else:missing.append(fy_label(y))
        allrows.append(row)
    if missing:issue(issues,"warning","Missing accounts years",f"No Accounts filing is present for FY {', '.join(missing)} within the available history. Gaps are not treated as zero or as proof of non-compliance.","Flagged",path="filings")
    returns={r["fy"] for r in ordered if r["form"]=="Annual return" and r["fy"] is not None}
    missing_returns=[fy_label(y) for y in years if y not in returns]
    if missing_returns:issue(issues,"warning","Incomplete annual return coverage",f"No Annual return record appears for FY {', '.join(missing_returns)} in this extract. This is not a finding of statutory non-compliance.","Flagged",path="filings")
    prev=None
    for row in allrows:
        if prev and row["year"]==prev["year"]+1:
            if any(prev[k] is not None and row[k] is not None for k in ("revenue","profit")):
                row["comparison_refs"]=list(prev["refs"])
            for metric in ("revenue","profit"):
                a,b=prev[metric],row[metric]
                if a is None or b is None:continue
                row[metric+"_delta"]=b-a
                # A loss, zero denominator, or sign transition should not masquerade as ordinary growth.
                if a>0 and b>=0:
                    pct=(b-a)/a*100
                    if math.isfinite(pct):row[metric+"_yoy"]=pct
                    if pct<=-80 or pct>=500:
                        row["warning"]=True;prev["warning"]=True
                        issue(issues,"warning",f"Unusual {metric} change",f"FY {row['label']} {metric} changed {pct:+,.2f}% from the prior year. This rule flags drops of 80% or more and increases of 500% or more; the original values are not changed.","Kept with warning",prev["refs"]+row["refs"])
        prev=row
    # Growth uses both values: carry warning context from either endpoint.
    for i,row in enumerate(allrows):
        row["growth_warning"]=row["warning"] or (i>0 and allrows[i-1]["warning"] and row["year"]==allrows[i-1]["year"]+1)
    return allrows

def analyze(text,today=None):
    today=today or date.today().isoformat()
    data=load_input(text)
    if data is None:return {"state":"empty"}
    company=data["company"]; meta=company if isinstance(company,dict) else {}
    name=meta.get("name") if meta else company
    name=name.strip()
    records_raw=data["filings"]
    if not records_raw:return {"state":"empty","company":name}
    issues=[]
    cin=clean_string(data.get("cin")) or clean_string(meta.get("cin"))
    status=clean_string(data.get("status")) or clean_string(meta.get("status"))
    address=clean_string(data.get("registered_office")) or clean_string(meta.get("registered_office")) or clean_string(data.get("address")) or clean_string(meta.get("address"))
    for field,value,key in [("CIN",cin,"cin"),("Company status",status,"status"),("Registered office",address,"registered_office")]:
        if not value:issue(issues,"warning",f"{field} not reported",f"The JSON has no reported {field.lower()}. No value or status is inferred.","Flagged",path=f"{key} or company.{key}")
    if cin:
        import re
        if not re.fullmatch(r"[LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}",cin.upper()):
            issue(issues,"warning","Unexpected CIN format","The CIN does not match the typical 21-character format. The original value is retained, not verified.","Kept with warning",path="cin")
    records=normalize(data,today,issues)
    ordered,inc=check_records(records,issues)
    rows=finances(ordered,inc,issues)
    for row in rows:
        if row["warning"]:
            for idx in row["refs"]:records[idx]["warning"]=True
    reported=[r for r in rows if r["revenue"] is not None or r["profit"] is not None]
    latest=reported[-1] if reported else None; earliest=reported[0] if reported else None
    sources=[]
    if inc:sources.append(inc["index"])
    if earliest:sources+=earliest["refs"]
    if latest:sources+=latest["refs"]
    if latest and latest["warning"]:
        sources+=([r["refs"][0] for r in rows if r["warning"] and r["refs"]])[-3:]
    note=clean_string(data.get("note"))
    timeline=defaultdict(list)
    for r in ordered:
        group="Undated / invalid date" if not r["date"] else ("Future-dated" if r.get("future") else r["date"][:4])
        timeline[group].append(r["index"])
    # Include malformed raw records in the audit timeline under undated, not omitted.
    for r in records:
        if not isinstance(r["raw"],dict):timeline["Undated / invalid date"].append(r["index"])
    timeline=[{"year":key,"refs":timeline[key]} for key in sorted(timeline,key=lambda x:(not x.isdigit(),x))]
    loss_years=[r["label"] for r in rows if r["profit"] is not None and r["profit"]<0]
    quality={s:sum(i["severity"]==s for i in issues) for s in ("critical","warning","info")}
    return dict(state="ready",company=dict(name=name,cin=cin,status=status,address=address,note=note,incorporation=inc["date"] if inc else None,inc_ref=inc["index"] if inc else None,capital=inc["values"].get("capital_inr") if inc else None),
                records=records,metadata={k:v for k,v in data.items() if k!="filings"},years=rows,latest=latest,earliest=earliest,loss_years=loss_years,sources=list(dict.fromkeys(sources)),
                timeline=timeline,issues=issues,quality=quality,unique_count=sum(not r["duplicate"] for r in records),analysis_date=today)

def analyze_json(text,today=None):
    try:return json.dumps(analyze(text,today),ensure_ascii=True,allow_nan=False)
    except InputError as e:return json.dumps({"state":"error","message":str(e)})
    except (RecursionError,ValueError,OverflowError):return json.dumps({"state":"error","message":"This JSON is too complex or contains an unsupported numeric value. Try a smaller, simpler extract."})
