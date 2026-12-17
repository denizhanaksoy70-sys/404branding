"""Only synthetic local test keys and documents. Do not use for client approval."""
import sys, tempfile, subprocess, json,copy,os
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from replay import fixture,lib
import pilot
skill=Path(sys.argv[1]).resolve()
d=fixture()
def test(label,value):
    assert value,label
    print("PASS",label)
def record(d):
    return '# پروندهٔ داخلی تِزا\n\n'+'\n\n'.join('## '+k+'\n\n```json\n'+json.dumps(v,ensure_ascii=False)+'\n```' for k,v in d.items())+'\n'
with tempfile.TemporaryDirectory() as td:
    os.chdir(td)
    def cli(*args):
        p=subprocess.run([sys.executable,'-B',str(skill/'scripts/teza.py'),'a.brand.md',*args],capture_output=True,text=True)
        if p.returncode and 'Traceback' in p.stderr:raise RuntimeError(p.stderr)
        return p
    file=Path('a.brand.md')
    file.write_text(record(d))
    for n in range(6):Path(str(n)+'.bin').write_text('demo-'+str(n))
    test('unsigned zero',json.loads(cli().stdout)['امتیاز']==0)
    test('unsigned blocked',cli('--final').returncode==2)
    test('prepare',cli('--prepare','test','--evidence','.').returncode==0)
    test('blind form', 'قبول' not in Path('test/reviewer.json').read_text() and 'نتیجه' not in Path('test/blind.json').read_text())
    def sign(role):
        path=Path('test/'+role+'.json')
        path.with_suffix('.sig').write_bytes(keys[role].sign(path.read_bytes()))
    keys={}
    for role in ['owner','reviewer']:
        key=keys[role]=Ed25519PrivateKey.generate()
        Path(role+'.pem').write_bytes(key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
        path=Path('test/'+role+'.json')
        j=json.loads(path.read_text())
        j.update(signer='test-field' if role=='owner' else 'second',source_check='تأیید',privacy_check='تأیید',verdict='تأیید')
        j['ratings']=dict.fromkeys(j['ratings'],'قبول')
        path.write_text(json.dumps(j))
        sign(role)
    def final(reviewer='reviewer.pem'):
        return cli('--final','--evidence','.','--reviews','test','--keys','owner.pem',reviewer)
    result=final()
    test('two signatures',result.returncode==0 and json.loads(result.stdout)['پوشش']==6)
    test('same key refused',final('owner.pem').returncode==1)
    Path('0.bin').write_text('other')
    test('evidence tamper',final().returncode==1)
    Path('0.bin').write_text('demo-0')
    file.write_text(record(d).replace('test-field','changed',1))
    test('record tamper',final().returncode!=0)
    file.write_text(record(d))
    path.write_text(path.read_text()+' ')
    test('signature tamper',final().returncode==1)
    j['ratings']['صدق']='رد'
    path.write_text(json.dumps(j));sign('reviewer')
    test('different votes',final().returncode==1)
    for k,s in enumerate(['هرگز اطلاعات شخصی مشتری را بدون اجازه منتشر نکن حتی اگر نیاز است','هرگز داده‌های خصوصی خریدار را بدون رضایت فاش نکن حتی اگر لازم است']):
        d['قوانین'][k]['قاعده']=s
    test('paraphrase',any('1 و 2' in v for v in lib.audit(d)['هشدارها']))
    d['نمایش']['وعده']='بهترین انتخاب'
    test('generic promise',any('مطلق' in v for v in lib.audit(d)['هشدارها']))
    d['طراحی']={'مرکب':'#ffffff','تأکید':'','زمینه':'#ffffff','طرح':'','نشان':''}
    try:lib.render(d,False)
    except ValueError: test('contrast',True)
    else: raise AssertionError('contrast')
    csv=Path('data.csv')
    csv.write_text((skill/'assets/pilot.csv').read_text()+'1,واقعی,مستقل,ارزیابی,p,شخصی,t,r,1,1,1,1,1,1,1\n2,واقعی,مستقل,ارزیابی,p,شخصی,t,r,0,1,1,1,1,1,0\n3,شبیه,مستقل,ارزیابی,p,شخصی,t,r,0,1,1,1,1,1,0\n')
    a=pilot.evaluate(csv)
    delta=[list(i.values())[-1] for i in list(a.values())[0][0]['جزئیات']]
    test('comparison and absent control',delta==[1,None,None,None,None,None])
    test('simulation ignored',a['کنارگذاشته']==1)
