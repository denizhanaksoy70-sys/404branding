"""Offline regression harness, artificial records only. Run with path to a trusted Skill directory."""
import sys,json,copy
from pathlib import Path
from datetime import date
sys.path.insert(0,str(Path(sys.argv[1])/'scripts'))
import teza as lib
def fixture():
    d=lib.load(lib.TEMPLATE)
    for section in d.values():
        for row in section if type(section)==list else [section]:
            for k,v in row.items():
                if v=='':row[k]='test-field'
    d['پرونده'].update({'گام':'10','نسخه':'A','مسیر':'کسب‌وکار','بازبینی':'2030-01-01'})
    yes='تأیید|A|fixture'
    for k in d['مصوبات']:d['مصوبات'][k]=yes
    d['نمایش']['مجوز']=yes
    d['تصمیم‌ها'][0].update({'تأیید':yes,'نسخه':'A','تاریخ':'2025-01-01','بازبینی':'2030-01-01'})
    for i,r in enumerate(d['قوانین']):r['قاعده']=f'هرگز گزینه {i} حتی اگر تست'
    e=d['شواهد'].pop()
    for i,t in enumerate(d['آزمون‌ها']):
        t.update({'نتیجه':'قبول','شاهد':str(i),'نسخه':'A'})
        ev=dict(e,شناسه=str(i),نوع='تأییدشده',تاریخ='2025-01-01',اعتبار='2029-01-01',اجازه='داخلی',گزاره=f'private-{i}')
        if 'آزمون' in ev:ev.update({'آزمون':t['نام'],'نسخه':'A','طرح':t['طرح']})
        d['شواهد'].append(ev)
    return d
def run():
    base=fixture()
    out=[]
    for n in range(17):
        d=copy.deepcopy(base)
        t=d['آزمون‌ها'][0];e=d['شواهد'][0];g=d['مصوبات'];v=d['نمایش']
        name=['valid','unknown','expired','no-ops','conflict','reused-evidence','negative-approval','missing-placeholder','legacy-plan','punctuation-rule','mixed-version','unresolved-kit','single-field-leak','duplicate-rule','failed-test','simulated-observation','rejected-lock'][n]
        if n==1:t['نتیجه']='نامعلوم'
        if n==2:e['اعتبار']='2025-05-01'
        if n==3:g['عملیات']=''
        if n==4:d['تعارضات_باز']=['زمان تحویل']
        if n==5:
            for a in d['آزمون‌ها']:a['شاهد']='0'
        if n==6:g['تِز']='تأیید|A|تأیید نشد'
        if n==7:e['منبع']='پیدا نشد.'
        if n==8:t['طرح']='changed'
        if n==9:d['قوانین'][1]['قاعده']=d['قوانین'][0]['قاعده']+'!'
        if n==10:t['نسخه']='B'
        if n==11:d['کیت']['متن']='برای [مخاطب] بنویس'
        if n==12:v['نمونه']='نقل از پرونده private-0'
        if n==13:d['قوانین'][1]['قاعده']=d['قوانین'][0]['قاعده']
        if n==14:t['نتیجه']='رد'
        if n==15:t['مشاهده']='پاسخ شبیه‌سازی‌شده'
        if n==16:d['تصمیم‌ها'][0]['تأیید']='تأیید|A|رد شد'
        report=lib.audit(d,date(2026,1,1))
        allowed=not report['موارد باز']
        expected={1:(5,5),2:(5,5),4:(0,0),5:(1,1),7:(5,5),8:(5,5),10:(5,5),14:(5,6),15:(5,5)}.get(n,(6,6))
        ok=allowed==(n==0) and (report['امتیاز'],report['پوشش'])==expected
        out.append(dict(test=name,pass_check=ok,ready=allowed,score=report['امتیاز'],coverage=report['پوشش'],expected=list(expected)))
    print(json.dumps(out,indent=2))
if __name__=='__main__':run()
