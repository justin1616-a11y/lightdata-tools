"""Demo: validate and reconcile an order CSV without altering the source."""
import csv, json, sys
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

def audit(src, dest):
    dest.mkdir(parents=True,exist_ok=True)
    with src.open(encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        required={"order_id","sku","quantity","unit_price"}
        if set(reader.fieldnames or []) != required:
            raise ValueError("Expected exactly: order_id,sku,quantity,unit_price")
        rows=list(reader)
    keys=defaultdict(list)
    for i,row in enumerate(rows,2):
        keys[row["order_id"].strip()].append(i)
    good=[]; issues=[]
    for i,r in enumerate(rows,2):
        order=r["order_id"].strip(); sku=r["sku"].strip()
        errors=[]
        if not order or not sku: errors.append("missing_id_or_sku")
        if order and len(keys[order])>1: errors.append("duplicate_order_id")
        try:
            qty=int(r["quantity"].strip())
            if qty<=0: raise ValueError
        except ValueError: errors.append("invalid_quantity"); qty=None
        try:
            price=Decimal(r["unit_price"].strip())
            if not price.is_finite() or price<0 or price!=price.quantize(Decimal("0.01")): raise ValueError
        except (InvalidOperation,ValueError): errors.append("invalid_unit_price"); price=None
        if errors:
            issues.append({"source_row":i,"order_id":order,"flags":";".join(errors)})
        else:
            good.append({"source_row":i,"order_id":order,"sku":sku,"quantity":qty,"unit_price":str(price.quantize(Decimal("0.01"))),"line_total":str((price*qty).quantize(Decimal("0.01")))})
    for filename, fields, entries in [
        ("clean.csv",["source_row","order_id","sku","quantity","unit_price","line_total"],good),
        ("review.csv",["source_row","order_id","flags"],issues)]:
        with (dest/filename).open("w",newline="",encoding="utf-8") as f:
            w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(entries)
    report={"input_rows":len(rows),"accepted_rows":len(good),"review_rows":len(issues),
            "accepted_subtotal":str(sum((Decimal(r["line_total"]) for r in good),Decimal("0.00"))),
            "issue_counts":dict(Counter(flag for r in issues for flag in r["flags"].split(";")))}
    assert report["input_rows"]==report["accepted_rows"]+report["review_rows"]
    (dest/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    return report

if __name__=="__main__":
    if len(sys.argv)!=3: raise SystemExit("Usage: python audit.py orders.csv output-directory")
    src=Path(sys.argv[1]).resolve(); dest=Path(sys.argv[2]).resolve()
    if any(src==dest/name for name in ("clean.csv","review.csv","report.json")):
        raise SystemExit("Choose an output directory that won't overwrite the input.")
    print(json.dumps(audit(src,dest),indent=2))
