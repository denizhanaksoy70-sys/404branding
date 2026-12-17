"""Descriptive holdout check, one prespecified outcome per run. Never fits weights."""
import csv,json,sys
from pathlib import Path
from statistics import mean

def evaluate(path):
    with Path(path).open(encoding="utf-8-sig",newline="") as src:
        rows=list(csv.DictReader(src))
    tests=['صدق','فهم','انتخاب','تشخیص','تحقق','انسجام']
    seen=set()
    groups={}
    excluded=0
    for r in rows:
        k=r['شناسه'].strip()
        if not k or k in seen:
            raise ValueError("شناسهٔ پروژه خالی یا تکراری")
        seen.add(k)
        if r['نوع']!='واقعی' or r['تأیید']!='مستقل' or r['بخش']!='ارزیابی':
            excluded+=1
            continue
        if not all(r[x].strip() for x in ['طرح','پیامد','مسیر','مرجع']) or any(
            r[x] not in ('0','1') for x in tests+['نتیجه']):
            excluded+=1
            continue
        groups.setdefault((r['طرح'],r['مسیر'],r['پیامد']),[]).append(r)
    results=[]
    for group,records in groups.items():
        stats=[]
        for t in tests:
            positive=[int(r['نتیجه']) for r in records if r[t]=='1']
            negative=[int(r['نتیجه']) for r in records if r[t]=='0']
            delta=mean(positive)-mean(negative) if positive and negative else None
            stats.append({'آزمون':t,'تعداد قبول':len(positive),'تعداد رد':len(negative),
                          'تفاوت توصیفی نرخ پیامد':delta})
        results.append({'طرح، مسیر و پیامد':group,'تعداد':len(records),'جزئیات':stats})
    return {'صرفاً توصیفی، فاقد وزن تجویزی':results,'کنارگذاشته':excluded}
if __name__=="__main__":
    print(json.dumps(evaluate(sys.argv[1]),ensure_ascii=False,indent=2))
