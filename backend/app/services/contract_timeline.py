"""Compare identical expiry/strike/side contracts; missing values stay missing."""
def compare_contracts(current, previous):
    if current["symbol"]!=previous["symbol"] or current["expiry"]!=previous["expiry"]:
        return []
    old={r["strike"]:r for r in previous["rows"]}
    result=[]
    for row in current["rows"]:
        baseline=old.get(row["strike"])
        if baseline is None:continue
        for side in ("ce","pe"):
            values={}
            for field in ("oi","ltp","iv"):
                a=row.get(side+"_"+field);b=baseline.get(side+"_"+field)
                values[field+"_change"]=round(a-b,4) if a is not None and b is not None else None
            result.append({"strike":row["strike"],"side":side.upper(),**values})
    return result
