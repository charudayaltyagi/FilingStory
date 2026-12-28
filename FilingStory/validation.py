"""Schema checks, strict normalization and provenance for FilingStory."""
import json, re, math
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

UNITS = {"rupees": Decimal(1), "lakhs": Decimal(100000), "crores": Decimal(10000000)}
UNIT_ALIASES = {"rupee":"rupees","inr":"rupees","rs":"rupees","lakh":"lakhs","lac":"lakhs","lacs":"lakhs","crore":"crores"}
FORMS = {s.casefold():s for s in ("Incorporation","Accounts","Annual return","Share allotment","Loan registered","Loan repaid","Director left","Director joined")}
MAX_RECORDS = 50000
MAX_AMOUNT = Decimal("9007199254740991")

class InputError(Exception):
    """An actionable, safe error for the interface."""

def clean_string(x):
    return x.strip() if isinstance(x,str) and x.strip() else None

def issue(out, severity, title, detail, action, refs=(), path=None):
    out.append(dict(severity=severity,title=title,detail=detail,action=action,refs=list(dict.fromkeys(refs)),path=path))

def _strict_pairs(pairs):
    obj={}
    for k,v in pairs:
        if k in obj:
            raise InputError(f'The JSON contains the same property twice ("{k[:100]}"). Remove the duplicate key so no value is silently overwritten.')
        obj[k]=v
    return obj

def load_input(text):
    if not isinstance(text,str) or not text.strip():
        return None
    try:
        data=json.loads(text.lstrip("\ufeff"),object_pairs_hook=_strict_pairs,
                        parse_constant=lambda _: (_ for _ in ()).throw(InputError("JSON contains a non-finite number. Use a finite number or null.")))
    except json.JSONDecodeError as exc:
        raise InputError(f"Invalid JSON near line {exc.lineno}, column {exc.colno}. Check for missing commas, quotes or brackets.") from None
    except (RecursionError,ValueError,OverflowError):
        raise InputError("The JSON is too deeply nested or contains an unsupported number.") from None
    if not isinstance(data,dict):
        raise InputError("Expected one company JSON object with a company name and a filings array.")
    if not data:
        return None
    if not clean_string(data.get("company")) and not (isinstance(data.get("company"),dict) and clean_string(data["company"].get("name"))):
        raise InputError('The company name is missing. Include a non-empty "company" string or a company object with a "name".')
    if not isinstance(data.get("filings"),list):
        raise InputError('The required "filings" section must be an array of filing records.')
    if len(data["filings"])>MAX_RECORDS:
        raise InputError(f"The file has more than {MAX_RECORDS:,} filings. Split it into smaller extracts to keep the browser responsive.")
    return data

def parse_date(value):
    if not isinstance(value,str): return None,False
    v=value.strip()
    for pattern,fmt in [(r"\d{4}-\d{2}-\d{2}","%Y-%m-%d"),(r"\d{2}/\d{2}/\d{4}","%d/%m/%Y")]:
        if re.fullmatch(pattern,v):
            try:
                result=datetime.strptime(v,fmt).date()
                return result.isoformat(),result.isoformat()!=value
            except ValueError: return None,False
    return None,False

def parse_fy(value):
    if not isinstance(value,str): return None
    m=re.fullmatch(r"(\d{4})[-–](\d{2}|\d{4})",value.strip())
    if not m:return None
    y=int(m.group(1)); end=m.group(2)
    if not 1800<=y<=9998 or int(end)!=((y+1)%100 if len(end)==2 else y+1):return None
    return y

def fy_label(y):return f"{y:04d}-{(y+1)%100:02d}"

def amount(value):
    # Strings are accepted only when their separators are unambiguous.
    if isinstance(value,bool) or value is None:return None,False
    if isinstance(value,str):
        s=value.strip()
        if not re.fullmatch(r"[+-]?(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3})(?:\.\d+)?",s):
            return None,False
        s=s.replace(",","")
        converted=True
    elif isinstance(value,(int,float)):
        s=str(value); converted=False
    else:return None,False
    try:
        n=Decimal(s)
        return (n,converted) if n.is_finite() and abs(n)<=MAX_AMOUNT else (None,False)
    except InvalidOperation:return None,False

def expected_number(record,key,issues,*,integer=False,nonnegative=False,factor=Decimal(1)):
    raw=record["raw"]; i=record["index"]
    v=raw.get(key)
    path=f"filings[{i}].{key}"
    n,converted=amount(v)
    if n is None or abs(n*factor)>MAX_AMOUNT or (integer and n!=n.to_integral_value()):
        issue(issues,"warning",f"Missing or invalid {key}",f"The field must contain a finite {'whole ' if integer else ''}number in a supported format. It cannot be used in calculations.", "Skipped field",[i],path)
        return None
    if converted:
        issue(issues,"info","Numeric string normalized",f"The string in {key} was parsed as a number without changing its value.","Cleaned",[i],path)
    n *= factor
    if nonnegative and n<0:
        issue(issues,"critical",f"Negative {key}",f"The reported {key} is negative. The original value is retained for review.","Kept with warning",[i],path)
        record["warning"]=True
    return float(n)

def normalize(data,today,issues):
    records=[]
    normalized_date_refs=[]
    mixed_unit_refs=[]
    units_found=set()
    date_frontier=None; out_of_order=[]
    losses=[]
    for i,raw in enumerate(data["filings"]):
        r=dict(index=i,id=None,form="Unknown filing",date=None,fy=None,raw=raw,eligible=True,duplicate=False,warning=False,values={})
        records.append(r)
        if not isinstance(raw,dict):
            issue(issues,"critical","Invalid filing record","A filing must be a JSON object; this entry cannot be interpreted.","Skipped record",[i],f"filings[{i}]")
            r["eligible"]=False;continue
        r["id"]=clean_string(raw.get("id"))
        if not r["id"]:
            issue(issues,"warning","Missing filing ID","No source tag was supplied. The original JSON record path is used instead.","Kept with warning",[i],f"filings[{i}].id")
        f=clean_string(raw.get("form"))
        if not f:
            issue(issues,"warning","Missing filing type","The record is kept as an unknown filing; no event meaning is inferred.","Kept with warning",[i],f"filings[{i}].form")
        else:
            r["form"]=FORMS.get(f.casefold(),f)
            if f.casefold() not in FORMS:
                issue(issues,"info","Unrecognized filing type","The original filing is available, but the app does not infer its meaning.","Kept with warning",[i])
        r["date"],changed=parse_date(raw.get("filed"))
        if changed:normalized_date_refs.append(i)
        if not r["date"]:
            issue(issues,"warning","Missing or invalid filing date","The filing is listed under undated records and is excluded from historical calculations.","Skipped date",[i],f"filings[{i}].filed")
            r["eligible"]=False
        elif r["date"]>today:
            issue(issues,"warning","Future filing date",f"The reported date is after {today}. It is shown as future-dated, not treated as a historical event.","Kept with warning",[i],f"filings[{i}].filed")
            r["eligible"]=False;r["warning"]=True;r["future"]=True
        if r["date"]:
            if date_frontier and r["date"]<date_frontier:out_of_order.append(i)
            date_frontier=max(date_frontier or r["date"],r["date"])
        r["fy"]=parse_fy(raw.get("financial_year"))
        if r["fy"] is None and (r["form"] in ("Accounts","Annual return") or raw.get("financial_year") is not None):
            issue(issues,"warning","Missing or invalid financial year","Financial-year values must identify consecutive years, e.g. 2024-25. No year was guessed.","Skipped year",[i],f"filings[{i}].financial_year")
            if r["form"]=="Accounts":r["eligible"]=False
        elif r["fy"] is not None and r["form"] in ("Accounts","Annual return"):
            end=f"{r['fy']+1:04d}-03-31"
            if r["date"] and r["date"]<end:
                issue(issues,"warning","Filing predates financial year end","The filing date is before the end of its stated financial year. Confirm the period and date.","Kept with warning",[i])
                r["warning"]=True
            if end>today:
                issue(issues,"warning","Future financial year end","This financial period has not ended as of the analysis date; it is excluded from the annual performance chart.","Skipped year",[i])
                if r["form"]=="Accounts":r["eligible"]=False
        if isinstance(raw.get("note"),(dict,list,int,float,bool)):
            issue(issues,"warning","Unexpected filing note type","The optional note is not text. Its original value is available in the source; it is not used to infer revisions.","Kept with warning",[i],f"filings[{i}].note")
        v=r["values"]; form=r["form"]
        if form=="Accounts":
            unit=clean_string(raw.get("unit"))
            normalized=UNIT_ALIASES.get(unit.casefold(),unit.casefold()) if unit else None
            factor=UNITS.get(normalized); r["unit"]=normalized
            if factor is None:
                issue(issues,"critical","Unknown financial unit","Revenue and profit cannot be converted to INR because the unit is missing or unsupported. Original values are preserved.","Skipped financial values",[i],f"filings[{i}].unit")
                r["eligible"]=False
                # Still examine numeric fields, without inventing a unit.
                for key in ("revenue","profit"):expected_number(r,key,issues)
            else:
                mixed_unit_refs.append(i);units_found.add(normalized)
                if normalized!=unit:issue(issues,"info","Unit label normalized",f"The unit label was interpreted explicitly as {normalized}.","Cleaned",[i],f"filings[{i}].unit")
                v["revenue"]=expected_number(r,"revenue",issues,nonnegative=True,factor=factor)
                v["profit"]=expected_number(r,"profit",issues,factor=factor)
                if v["profit"] is not None and v["profit"]<0:losses.append(i)
        elif form=="Incorporation":
            ds=raw.get("directors")
            if not isinstance(ds,list) or not ds or any(not clean_string(n) for n in ds):
                issue(issues,"warning","Missing or invalid incorporation directors","A director list was not fully reported; only valid names are displayed.","Kept with warning",[i],f"filings[{i}].directors")
            v["directors"]=[n.strip() for n in ds if clean_string(n)] if isinstance(ds,list) else []
            if len({n.casefold() for n in v["directors"]})!=len(v["directors"]):
                issue(issues,"warning","Duplicate director names","The same director name occurs more than once in the incorporation record.","Kept with warning",[i])
            v["capital_inr"]=expected_number(r,"capital_inr",issues,nonnegative=True)
        elif form=="Annual return":
            v["shareholders"]=expected_number(r,"shareholders",issues,integer=True,nonnegative=True)
        elif form=="Share allotment":
            v["shares"]=expected_number(r,"shares",issues,integer=True,nonnegative=True)
            v["raised_inr"]=expected_number(r,"raised_inr",issues,nonnegative=True)
        elif form in ("Director joined","Director left"):
            v["name"]=clean_string(raw.get("name"))
            if not v["name"]:issue(issues,"warning","Missing director name","The named director could not be identified.","Kept with warning",[i],f"filings[{i}].name")
        elif form in ("Loan registered","Loan repaid"):
            v["lender"]=clean_string(raw.get("lender"))
            if not v["lender"]:issue(issues,"warning","Missing lender","Loan relationships cannot be reliably compared without a lender.","Kept with warning",[i],f"filings[{i}].lender")
            v["amount_inr"]=expected_number(r,"amount_inr",issues,nonnegative=True)
    if normalized_date_refs:issue(issues,"info","Date format normalized","Supported dates (including DD/MM/YYYY interpreted as day/month/year) were converted to YYYY-MM-DD internally. Original date strings remain available.","Cleaned",normalized_date_refs)
    if out_of_order:issue(issues,"info","Unsorted filing dates","These records appear after a later date in the input; the timeline is sorted by filing date.","Cleaned",out_of_order)
    if len(units_found)>1:issue(issues,"info","Mixed currency units",f"Explicit units ({', '.join(sorted(units_found))}) were converted to INR rupees; chart display uses one consistent unit.","Cleaned",mixed_unit_refs)
    if losses:issue(issues,"info","Reported net losses","Negative profits are legitimate losses, not automatically data errors.","Retained",losses)
    return records
