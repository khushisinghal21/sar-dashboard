"""Second round: numbers against a separate calculation, accessibility, screen sizes, odd tracker input.

Needs: pip install playwright openpyxl && playwright install chromium && npm install --no-save axe-core
Run:   npm run build && npm run preview, then python tests/numbers_and_access.py from the repo root
"""
import json,re,itertools,openpyxl
from datetime import datetime
from playwright.sync_api import sync_playwright
U='http://localhost:4173/'; res=[]
def t(n,ok,i=''): res.append(bool(ok)); print('PASS' if ok else 'FAIL',n,'|',str(i)[:300])
# independent dataset straight from the workbook, no project code
Z={'Delhi':'North','Mumbai':'West','Gandhidham':'West','Bangalore':'South','Chennai':'South'}
seen={}; 
for r in openpyxl.load_workbook('data/raw_dataset.xlsx')['Raw Data'].iter_rows(min_row=2,values_only=True):
    if r[0] in seen: continue
    d=r[1]
    if isinstance(d,str): d=datetime.strptime(d,'%d-%m-%Y' if '-' in d else '%m/%d/%Y')
    c,city=[x.strip() for x in r[2].split(' - ')]; city=city.title(); rev=float(str(r[8]).replace('INR','').replace(',',''))
    seen[r[0]]=dict(month=d.strftime('%Y-%m'),zone=Z[city],branch=f'{c} {city}',rep=r[4] or 'Unassigned',type=r[6],rev=rev,gp=rev-r[9])
J=list(seen.values())
def inr(v): return f'₹{v/1e7:.2f} Cr' if v>=99.95e5 else f'₹{v/1e5:.1f} L' if v>=1e5 else f'₹{v:,.0f}'
with sync_playwright() as p:
    b=p.chromium.launch(); er=[]
    def page(**k):
        g=b.new_context(viewport=dict(width=1280,height=900),**k).new_page(); g.on('pageerror',lambda e:er.append(str(e))); return g
    g=page(); g.goto(U); g.wait_for_selector('.kpi')
    opts={k:g.eval_on_selector_all(f'#f-{k} option','o=>o.map(x=>x.value)') for k in ('month','zone','rep','type')}
    bad=[];n=0
    def check(sel):
        global n
        S=[j for j in J if all(not v or j[k]==v for k,v in sel.items())]
        k=g.locator('.kpi b').all_inner_texts(); R=sum(j['rev'] for j in S);G=sum(j['gp'] for j in S)
        want=[inr(R) if S else '₹0',inr(G) if S else '₹0',f'{G/R*100:.1f}%' if S else '–',str(len(S))]
        if k[:4]!=want: bad.append((sel,k[:4],want))
    for m in opts['month']:
        g.select_option('#f-month',m)
        for z in opts['zone']:
            g.select_option('#f-zone',z)
            for ty in opts['type']:
                g.select_option('#f-type',ty)
                for br in g.eval_on_selector_all('#f-branch option','o=>o.map(x=>x.value)'):
                    g.select_option('#f-branch',br); check(dict(month=m,zone=z,type=ty,branch=br)); n+=1
                g.select_option('#f-branch','')
    g.click('text=Clear')
    for r in opts['rep']:
        g.select_option('#f-rep',r)
        for m in opts['month']: g.select_option('#f-month',m); check(dict(rep=r,month=m)); n+=1
    t(f'KPIs match a separate calculation in {n} filter combinations',not bad,bad[:2])
    g.click('text=Clear')
    # rows sum, and ranking sorted by the exact value
    ok=True
    for lab in ('By revenue','By GP'):
        g.click(f'text={lab}'); names=[x for x in g.locator('.two table .link').all_inner_texts()]
        key='rev' if 'rev' in lab else 'gp'; want=sorted({j['rep'] for j in J}-{'Unassigned'},key=lambda r:-sum(j[key] for j in J if j['rep']==r)); ok&=names==want
    t('salesperson ranking order, both ways',ok)
    g.select_option('#f-zone','West'); g.select_option('#f-branch','INZ04 Mumbai'); g.locator('.compare').first.get_by_text('South').click()
    t('changing zone clears a branch from another zone',g.input_value('#f-branch')=='' and g.input_value('#f-zone')=='South' and 'INZ04' not in g.inner_text('#f-branch'))
    g.goto(U+'#nonsense'); g.wait_for_timeout(150); t('unknown page address shows the dashboard',g.locator('.kpi').count()==5)
    g.goto(U+'#data-quality'); g.goto(U+'#enquiries'); g.go_back(); g.wait_for_timeout(150); t('back button',g.locator('nav a[aria-current]').inner_text()=='Data quality')
    g.goto(U); g.click('text=need attention >> nth=0'); g.wait_for_timeout(300); t('attention link jumps to the list',g.evaluate("document.querySelector('#exceptions').getBoundingClientRect().top<300"))
    # accessibility
    axe=open('node_modules/axe-core/axe.min.js').read()
    for h in ('dashboard','data-quality','enquiries'):
        q=page(); q.goto(U+'#'+h); q.wait_for_timeout(200)
        if h=='enquiries': q.click('text=Load 3 sample'); q.click('form .primary')
        q.evaluate(axe); v=q.evaluate("axe.run().then(r=>r.violations.map(v=>v.id+' x'+v.nodes.length+': '+v.nodes[0].html.slice(0,90)))"); t(f'accessibility scan, {h}',not v,v)
    for w in (320,768,1024):
        q=page(); q.set_viewport_size(dict(width=w,height=700)); o=[]
        for h in ('dashboard','data-quality','enquiries'):
            q.goto(U+'#'+h); q.wait_for_timeout(150)
            if h=='enquiries' : q.click('text=Load 3 sample') if q.locator('text=Load 3 sample').count() else None
            o.append(q.evaluate('document.documentElement.scrollWidth'))
        t(f'no sideways scroll at {w}px',max(o)<=w,o)
    # tracker
    K='sar-enquiries-v1'
    def form(q,**o):
        v=dict(customer='A',contact='B',origin='INNSA',destination='SGSIN'); v.update(o)
        for i,x in v.items():
            if i not in('volume',): q.fill('#d-'+i,''); q.locator('#d-'+i).press_sequentially(x)
        q.fill('#d-volume',o.get('volume','2')); q.select_option('#d-owner','Amit Verma'); q.fill('#d-follow',q.evaluate("new Date().toLocaleDateString('en-CA')"))
    S=lambda q:json.loads(q.evaluate('k=>localStorage.getItem(k)',K) or '[]')
    def new(): q=page(); q.goto(U+'#enquiries'); q.wait_for_timeout(150); return q
    q=new(); form(q); q.locator('form .primary').dblclick(); t('double click adds one enquiry',len(S(q))==1,len(S(q)))
    q=new(); form(q); q.select_option('#d-mode','Air'); q.click('form .primary'); t('switching to Air uses kg',S(q)[0]['unit']=='kg',S(q)[0]['unit'])
    for lab,o in dict(spaces=dict(customer='   '),digits=dict(origin='IN123'),four=dict(origin='INNS'),negative=dict(volume='-5')).items():
        q=new(); form(q,**o); q.click('form .primary'); t(f'form refuses {lab}',not S(q))
    q=new(); form(q); q.fill('#d-origin',''); q.evaluate("()=>{}"); q.locator('#d-origin').evaluate("(e)=>{const s=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;s.call(e,' inmaa ');e.dispatchEvent(new Event('input',{bubbles:true}))}"); q.click('form .primary'); t('pasted code with spaces is cleaned',S(q) and S(q)[0]['origin']=='INMAA',S(q)[:1])
    q=new(); form(q); q.keyboard.press('Enter') ; q.locator('#d-customer').press('Enter'); t('Enter key submits once',len(S(q))==1,len(S(q)))
    q=new(); form(q); q.click('form .primary'); c=lambda:q.locator('.board .card').first
    c().get_by_text('Mark lost').click(); a=S(q)[0]['stage']; c().get_by_text('Reopen').click(); d=S(q)[0]; t('lost then reopened keeps history',a=='Lost' and d['stage']=='Quoted' and len(d['history'])==3,d['history'])
    base=S(q)[0]
    for lab,x in dict(volume_text=dict(volume={'a':1}),bad_date=dict(followUp='soon'),bad_history=dict(history=[None]),odd_mode=dict(mode=None)).items():
        er.clear(); q=page(); q.goto(U); q.evaluate('([k,v])=>localStorage.setItem(k,v)',[K,json.dumps([{**base,**x,'stage':'Won' if 'hist' in lab else 'New'}])]); q.goto(U+'#enquiries'); q.reload(); q.wait_for_timeout(200)
        t(f'saved enquiry with {lab} does not crash the page',q.locator('h1').count()==1 and not er,er[:1])
    er.clear(); q=page(); q.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw new Error('blocked')}})"); q.goto(U+'#enquiries'); q.wait_for_timeout(200); t('storage blocked completely',q.locator('h1').count()==1 and not er,er[:1])
    q=page(); q.goto(U); many=[{**base,'id':str(i),'stage':'New','customer':f'C{i}'} for i in range(500)]; q.evaluate('([k,v])=>localStorage.setItem(k,v)',[K,json.dumps(many)]); q.goto(U+'#enquiries'); q.reload(); q.wait_for_timeout(400)
    ms=q.evaluate("async()=>{const e=document.querySelector('#d-customer');const s=performance.now();const f=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;f.call(e,'x');e.dispatchEvent(new Event('input',{bubbles:true}));await new Promise(r=>requestAnimationFrame(()=>setTimeout(r)));return performance.now()-s}"); t('typing with 500 enquiries stays quick',ms<150,f'{ms:.0f} ms')
print(sum(res),'/',len(res))
