"""Local structural checks and fixed-layout rendering. No network or AI calls."""
import assurance
import argparse, json, re, sys, shutil
from pathlib import Path
from datetime import date
from html import escape

BASE = Path(__file__).resolve().parents[1]
TEMPLATE = BASE / "assets/template.brand.md"

def require(ok, message):
    if not ok:
        raise ValueError(message)

def unique(pairs):
    require(len(pairs) == len(dict(pairs)), "کلید تکراری")
    return dict(pairs)

def load(path):
    raw = Path(path).read_text(encoding="utf-8-sig")
    parts = re.split(r"^## (.+)$", raw, flags=re.M)
    require(parts[0].strip() == "# پروندهٔ داخلی تِزا", "عنوان پرونده نامعتبر است")
    records = {}
    for key, block in zip(parts[1::2], parts[2::2]):
        match = re.fullmatch(r"```json\n(.*?)\n```", block.strip(), re.S)
        require(key not in records and match, "بخش تکراری یا قالب نادرست " + key)
        records[key] = json.loads(match[1], object_pairs_hook=unique)
    return records

def shape(value, prototype, name="پرونده"):
    require(type(value) is type(prototype), "نوع نادرست " + name)
    if isinstance(value, dict):
        require(value.keys() == prototype.keys(), "کلید نادرست یا مفقود در " + name)
        for k in prototype:
            shape(value[k], prototype[k], name + "/" + k)
    elif isinstance(value, list):
        for v in value:
            shape(v, prototype[0] if prototype else "", name)

def norm(text):
    import unicodedata as ud
    text = ud.normalize("NFKC", text).casefold().translate(str.maketrans("يك","یک"))
    return " ".join("".join(c if c.isalnum() else " " for c in text).split())

def clean(s):
    val = norm(s)
    return (val not in {"", "نامعلوم", "پیدا نشد", "باز", "ندارد", "todo", "null",
                        "نامشخص", "مفقود", "رد شد", "تأیید نشد", "در انتظار", "تکمیل نشده"}
            and not re.search(r"\[[^\]\n]+\]|\{\{.+?\}\}", s))

def approved(text, version):
    prefix = "تأیید|" + version + "|"
    ref = text[len(prefix):]
    return (clean(version) and text.startswith(prefix) and clean(ref)
            and not re.search(r"ت[اأ]یید نشد|رد شد|مخالف|عدم رضایت|لغو شد|مجاز نیست", norm(ref)))

def restricted(d):
    # Literal overlap check only. Human review remains mandatory.
    visible = [norm(v) for k,v in d["نمایش"].items() if k != "مجوز"]
    for row in d["شواهد"]:
        if row["اجازه"] == "عمومی":
            continue
        claim = norm(row["گزاره"])
        if claim and any(" "+claim+" " in " "+s+" " for s in visible):
            return True
    return False

def filled(row):
    return all(clean(s) for s in row.values() if isinstance(s, str))

def iso(s):
    val = date.fromisoformat(s)
    require(val.isoformat() == s, "تاریخ باید میلادی و به شکل YYYY-MM-DD باشد")
    return val

def audit(d, today=None):
    today = today or date.today()
    template = load(TEMPLATE)
    # Legacy evidence lacking scope remains unscored.
    if isinstance(d.get("شواهد"), list):
        for row in d["شواهد"]:
            if isinstance(row, dict):
                for field in ("آزمون","نسخه","طرح"):
                    row.setdefault(field, "")
    if "طراحی" in d:
        template["طراحی"]=dict.fromkeys(("مرکب","تأکید","زمینه","طرح","نشان"),"")
    shape(d, template)
    check_private = restricted(d)
    meta, gates = d["پرونده"], d["مصوبات"]
    version = meta["نسخه"]
    pending = []
    def check(ok, label):
        if not ok:
            pending.append(label)
    route = meta["مسیر"]
    require(route in ("", "شخصی", "کسب‌وکار"), "مسیر نامعتبر")
    check(filled(meta) and meta["گام"] == "10", "مشخصات پرونده یا گام پایانی")
    check(meta["بازبینی"] and iso(meta["بازبینی"]) > today, "تاریخ بازبینی آینده")
    for key, val in gates.items():
        if key == "انتشار" or (key == "عملیات" and route == "شخصی"):
            continue
        check(approved(val, version), "مرجع تأیید " + key)
    for k in ("ژن", "جایگاه", "کیت", "بازنگری", "نمایش"):
        check(filled(d[k]), k)
    check(approved(d["نمایش"]["مجوز"],version), "اجازهٔ نمایش")
    check(not check_private, "کپی شاهد غیرعمومی در نمایش")
    conflict = bool(d["تعارضات_باز"])
    check(not conflict, "تعارض حل‌نشده")
    evidence, decisions = {}, set()
    for e in d["شواهد"]:
        if not any(e.values()):
            continue
        key = e["شناسه"]
        require(clean(key) and key not in evidence, "شناسهٔ شاهد مفقود یا تکراری")
        valid = (e["نوع"] == "تأییدشده" and filled(e)
                 and e["اجازه"] in ("داخلی", "عمومی")
                 and iso(e["تاریخ"]) <= today <= iso(e["اعتبار"]))
        evidence[key] = (e["آزمون"], e["طرح"], e["نسخه"]) if valid else None
    for x in d["تصمیم‌ها"]:
        if not any(x.values()):
            continue
        key = x["شناسه"]
        require(clean(key) and key not in decisions, "شناسهٔ تصمیم مفقود یا تکراری")
        decisions.add(key)
        check(filled(x) and approved(x["تأیید"], version) and x["نسخه"] == version
              and iso(x["تاریخ"]) <= today < iso(x["بازبینی"])
              and x["مالک"] == meta["مالک"], "قفل " + key)
    check(bool(decisions), "صفحهٔ تصمیم‌ها")
    rules = d["قوانین"]
    require([r["شماره"] for r in rules] == list(range(1,21)), "۲۰ جایگاه قانون به ترتیب لازم است")
    complete = set()
    for r in rules:
        text = " ".join(r["قاعده"].split())
        if (filled(r) and r["تصمیم"] in decisions
                and re.fullmatch("هرگز .+ حتی اگر .+", text)):
            complete.add(norm(text))
    check(len(complete) == 20, "قوانین کامل و متمایز " + str(len(complete)) + "/20")
    tests = d["آزمون‌ها"]
    require([t["نام"] for t in tests] == [t["نام"] for t in template["آزمون‌ها"]], "نام یا ترتیب آزمون‌ها تغییر کرده")
    passed, covered = 0, 0
    details = {}
    for t in tests:
        result = t["نتیجه"]
        require(result in ("قبول","رد","نامعلوم"), "نتیجهٔ نامعتبر")
        ids = t["شاهد"].split()
        if (not filled(t) or conflict or not ids or t["نسخه"] != version
                or re.search(r"شبیه سازی|داده ساختگی|پاسخ فرضی|داده مصنوعی",norm(t["مشاهده"]))
                or not all(evidence.get(k) == (t["نام"], t["طرح"], version) for k in ids)):
            result = "نامعلوم"
        passed += int(result == "قبول")
        covered += int(result != "نامعلوم")
        details[t["نام"]] = result
        check(result == "قبول", t["نام"] + " • " + result)
    return {"هشدارها":assurance.screen(d),"امتیاز":passed,"پوشش":covered,"از":6,"نتایج":details,"موارد باز":pending}

def render(d, final):
    import base64
    public,meta = d["نمایش"],d["پرونده"]
    title = escape(public["نام"] or "نام برند")
    state = "برای بازبینی • انتشار مستقل ممنوع" if final else "پیش‌نویس داخلی • مجوز انتشار ندارد"
    config=d.get("طراحی",{})
    personal=meta["مسیر"]=="شخصی"
    default=("#21284B","#AE3B27","#FAF5EE") if personal else ("#173F35","#933918","#F6F1DF")
    colors=[config.get(k) or c for k,c in zip(("مرکب","تأکید","زمینه"),default)]
    require(all(re.fullmatch("#[0-9A-Fa-f]{6}",v) for v in colors),"کد رنگ نامعتبر")
    def lum(h):
        rgb=[int(h[i:i+2],16)/255 for i in [1,3,5]]
        return sum(w*(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4)
                   for w,x in zip([.2126,.7152,.0722],rgb))
    ink,accent,paper=colors
    require(all((lum(paper)+.05)/(lum(c)+.05)>=4.5 for c in colors[:2]),"تضاد رنگ ناکافی")
    logo=""
    if config.get("نشان"):
        raw=base64.b64decode(config["نشان"],validate=True)
        require(raw.startswith(b"\x89PNG\r\n\x1a\n") and len(raw)<800000 and
                0<int.from_bytes(raw[16:20],"big")<=3000 and 0<int.from_bytes(raw[20:24],"big")<=3000,
                "نشان PNG نامعتبر")
        logo='<img class="logo" alt="نشان" src="data:image/png;base64,'+config["نشان"]+'">'
    art=config.get("طرح") or ("سطر" if personal else "حلقه")
    require(art in ("سطر","حلقه","ساده"),"طرح ناشناخته")
    if art=="سطر":
        drawing=''.join(f'<path d="M {x} {y} H 760" stroke="currentColor" stroke-width="5"/>' for x,y in [(60,46),(210,92),(120,138),(270,184),(90,230)])
        drawing+='<path d="M160 75L320 207M340 72L185 204" stroke="#E99171" stroke-width="8" />'
    elif art=="حلقه":
        drawing=''.join(f'<circle cx="{x}" cy="145" r="{r}" fill="none" stroke="currentColor" stroke-width="3"/>' for x in (185,395,605) for r in (90,112,134))
        drawing+='<circle cx="395" cy="145" r="44" fill="#E99171"/>'
    else:
        drawing='<path d="M0 150H800" stroke="currentColor" stroke-width="2"/>'
    mark=f'<svg viewBox="0 0 800 285" aria-hidden="true">{drawing}</svg>'
    version=escape(meta["نسخه"])
    review=escape(meta["بازبینی"] or "تعیین نشده")
    def heading(n):
        return f'<header><b>{n:02d} / 04</b>{state}　·　{version}</header>'
    def field(key):
        return escape(public[key] or "تکمیل نشده")
    cover=f'<section class="cover">{heading(1)}{logo}<h1>{title}</h1>{mark}<p>{field("معرفی")}</p><footer>راهنمای هویت　 /　 تِزا</footer></section>'
    palette='<div class="swatches">'+''.join(f'<div><i style="background:{c}"></i>{c}</div>' for c in colors)+'</div>'
    sections=[("هویت",["معرفی","وعده"]),("زبان و نشانه‌ها",["لحن","نشانه‌ها"]),("اجرای برند",["تجربه","نمونه"])]
    pages=[cover]
    for i,(label,keys) in enumerate(sections,2):
        content="".join(f'<article><h3>{k}</h3><p>{field(k)}</p></article>' for k in keys)
        extra='<h3>رنگ‌های این نسخهٔ راهنما</h3>'+palette if i==3 else ''
        pages.append(f'<section>{heading(i)}<h2>{label}</h2>{content}{extra}<footer>{title}　 /　 بازبینی　{review}</footer></section>')
    style=f'<style>:root{{--ink:{ink};--accent:{accent};--paper:{paper}}}</style>'
    return (BASE/"assets/book.html").read_text(encoding="utf-8").replace("<!--pages-->",style+"".join(pages))

def pdf(content):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page(java_script_enabled=False)
        page.route("**/*", lambda route: route.abort())
        page.set_content(content)
        page.emulate_media(media="print")
        sizes=page.locator("section").evaluate_all("els=>els.map(e=>e.offsetHeight)")
        require(len(sizes)==4 and max(sizes)<=1122,"متن از صفحه بلندتر است؛ متن نمایش را کوتاه کن")
        data = page.pdf(format="A4", print_background=True, prefer_css_page_size=True)
        browser.close()
        return data

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("file",type=Path)
    parser.add_argument("--final",action="store_true")
    parser.add_argument("--book",type=Path)
    parser.add_argument("--evidence",type=Path)
    parser.add_argument("--prepare",type=Path)
    parser.add_argument("--reviews",type=Path)
    parser.add_argument("--keys",nargs=2,type=Path,metavar=("OWNER","REVIEWER"))
    args = parser.parse_args()
    require(args.file.name.endswith(".brand.md"), "پسوند .brand.md لازم است")
    d = load(args.file)
    report = audit(d)
    require(not (args.prepare and (args.final or args.reviews or args.book)), "آماده‌سازی را جدا اجرا کن")
    signed = False
    if args.prepare or args.reviews:
        require(args.evidence, "پوشهٔ اسناد را مشخص کن")
        if args.final and report["موارد باز"]:
            print(json.dumps(report["موارد باز"],ensure_ascii=False))
            return 2
        data = assurance.manifest(d, report, render(d, True), args.evidence)
        if args.prepare:
            args.prepare.mkdir(parents=True,exist_ok=False)
            blind = [{"آزمون": t["نام"], "طرح": t["طرح"], "معیار": t["معیار"],
                      "شناسه شواهد": t["شاهد"]} for t in d["آزمون‌ها"]]
            (args.prepare/"blind.json").write_text(json.dumps(blind,ensure_ascii=False,indent=2),encoding="utf-8")
            for role in ("owner","reviewer"):
                (args.prepare/(role+".json")).write_text(json.dumps(
                    assurance.ballot(data, role),ensure_ascii=False,indent=2),encoding="utf-8")
            (args.prepare/"review.html").write_text(render(d,True),encoding="utf-8")
        else:
            require(args.keys,"دو کلید عمومی مورد اعتماد لازم است")
            assurance.verify(data,args.reviews,args.keys,report["نتایج"])
            signed=True
    report["گواهی"] = "دو امضای معتبر" if signed else "بدون احراز مستقل"
    if not signed:
        report["ثبت داخلی بدون امتیاز"] = report["نتایج"]
        report["نتایج"] = {k:"نامعلوم" for k in report["نتایج"]}
        report["امتیاز"] = report["پوشش"] = 0
        report["موارد باز"].append("گواهی مستقل")
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if args.final and report["موارد باز"]:
        return 2
    if args.book:
        ext = args.book.suffix.lower()
        require(ext in (".pdf",".html"), "پسوند خروجی نامعتبر")
        require(not restricted(d), "ابتدا کپی شاهد غیرعمومی را از نمایش بردارید")
        require(not d["تعارضات_باز"], "پروندهٔ متناقض فقط گزارش داخلی دارد")
        content = render(d,args.final)
        data = pdf(content) if ext == ".pdf" else content.encode()
        with args.book.open("xb") as f:
            f.write(data)
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError,OSError,ImportError) as err:
        sys.exit("خطا • " + str(err))
