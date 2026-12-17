"""Offline screening. Review and signing are deliberately external."""
import hashlib, json, re, unicodedata
from pathlib import Path
from itertools import combinations

def check(ok, text):
    if not ok:
        raise ValueError(text)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def tokens(text):
    text = unicodedata.normalize("NFKC", text).translate(str.maketrans("يك","یک"))
    text = re.sub(r"[ً-ْـ]", "", text).replace("\u200c"," ")
    text = text.split("حتی اگر")[0]
    for pattern,repl in [
        ("اطلاعات شخصی|داده های خصوصی|اطلاعات خصوصی|داده شخصی","حریم"),
        ("منتشر نکن|انتشار نده|فاش نکن|افشا نکن|بازگو نکن","افشا"),
        ("بدون رضایت|بی اجازه|بدون اجازه|بدون مجوز","بی مجوز"),
        ("قول نده|وعده نده|تضمین نکن","تعهد"),
        ("نتایج|نتیجه ای","نتیجه"),("خریدار|مشتریان","مشتری"),
        ("صد درصد|۱۰۰ درصد|قطعی|حتمی","قطعی")]:
        text = re.sub(pattern,repl,text)
    return set(re.findall(r"[^\W_]+",text)) - set("هرگز از به برای در با را و یک های هیچ هم نکن نده".split())

def screen(d):
    flags=[]
    rules=[(r["شماره"],tokens(r["قاعده"])) for r in d["قوانین"]]
    for (i,a),(j,b) in combinations(rules,2):
        if a and b and (a==b or (len(a&b)>=3 and len(a&b)/len(a|b)>=0.72)):
            flags.append(f"همپوشانی احتمالی قواعد {i} و {j}")
    for k in ("معرفی","وعده","لحن","نمونه"):
        if re.search("کیفیت بی.?نظیر|بهترین انتخاب|تجربه.?ای متفاوت|بهترین در|تضمین صد|در کنار شما",d["نمایش"][k]):
            flags.append("عبارت کلی یا مطلق در "+k)
    return flags

def manifest(d, report, html, folder):
    records={}
    used=set(i for t in d["آزمون‌ها"] for i in t["شاهد"].split())
    for key in sorted(used):
        check(re.fullmatch(r"[a-zA-Z0-9_-]{1,64}",key),"شناسهٔ سند باید لاتین و بدون فاصله باشد")
        f=Path(folder)/(key+".bin")
        check(f.is_file() and not f.is_symlink(),"سند محلی پیدا نشد • "+key)
        h=hashlib.sha256()
        with f.open('rb') as handle:
            for chunk in iter(lambda:handle.read(65536),b''):
                h.update(chunk)
        check(f.stat().st_size>0,"سند خالی • "+key)
        records[key]=h.hexdigest()
    warnings=list(report["هشدارها"])
    for a,b in combinations(records,2):
        if records[a]==records[b]:
            warnings.append(f"محتوای سندهای {a} و {b} یکسان است")
    data={"schema":"teza-0.3","owner":d["پرونده"]["مالک"],"version":d["پرونده"]["نسخه"],
          "record_sha256":digest(json.dumps(d,ensure_ascii=False,sort_keys=True).encode()),
          "book_html_sha256":digest(html.encode()),"evidence_sha256":records,
          "tests":list(report["نتایج"]),"review_flags":warnings}
    return data

def ballot(data,role):
    return dict(manifest=data,role=role,signer="",ratings={k:"" for k in data["tests"]},
                decisions={k:"" for k in data["review_flags"]},source_check="",privacy_check="",verdict="")

def verify(data, signatures, keys, outcomes):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    from cryptography.exceptions import InvalidSignature
    seen=set()
    people=set()
    for role,public in zip(("owner","reviewer"),keys,strict=True):
        key=serialization.load_pem_public_key(Path(public).read_bytes())
        check(isinstance(key,Ed25519PublicKey),"فقط کلید عمومی Ed25519")
        raw=key.public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)
        check(raw not in seen,"کلید بازبین باید مستقل باشد")
        seen.add(raw)
        path=Path(signatures)/(role+".json")
        payload=path.read_bytes()
        try:
            key.verify(path.with_suffix(".sig").read_bytes(),payload)
        except InvalidSignature:
            raise ValueError("امضای نامعتبر • "+role)
        doc=json.loads(payload)
        check(isinstance(doc,dict) and set(doc)==set(ballot(data,role)) and
              doc["manifest"]==data and doc["role"]==role,"محتوا یا نقش تغییر کرده است")
        who=doc["signer"]
        check(isinstance(who,str) and who.strip() and who.strip() not in people,"بازبین مستقل لازم است")
        people.add(who.strip())
        if role=="owner":
            check(who==data["owner"],"مالک با پرونده متفاوت است")
        check(doc["ratings"]==outcomes,"اختلاف در داوری آزمون‌ها")
        decisions=doc["decisions"]
        check(isinstance(decisions,dict) and set(decisions)==set(data["review_flags"]) and
              all(isinstance(v,str) and v.startswith("متمایز|") and len(v.split("|",1)[1].strip())>=12
                  for v in decisions.values()),"هشدار بررسی‌نشده یا تمایز بدون دلیل")
        check(all(doc[k]=="تأیید" for k in ("source_check","privacy_check","verdict")),
              "بازبینی کامل نشده است")
