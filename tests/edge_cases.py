"""Edge cases in a real browser, using made-up enquiries only.

Needs: pip install playwright && playwright install chromium
Run:   npm run build && npm run preview, then python tests/edge_cases.py
"""
import json,sys
from playwright.sync_api import sync_playwright
U=sys.argv[1] if len(sys.argv)>1 else 'http://localhost:4173/'
res=[]
def t(name,fn):
    try: r=fn(); ok,info=r if isinstance(r,tuple) else (r,'')
    except Exception as e: ok,info=False,str(e).split('\n')[0][:110]
    res.append(ok); print('PASS' if ok else 'FAIL',name,'|',info)
K='sar-enquiries-v1'
good=dict(id='a',owner='Amit Verma',customer='Good Co',contact='x',mode='Sea',origin='INNSA',destination='AEJEA',volume=2,unit='TEU',followUp='2026-01-01',stage='New',history=[dict(stage='New',at='2026-01-01')])
with sync_playwright() as p:
    b=p.chromium.launch()
    def page(store=None,init=None,hash='enquiries',**kw):
        c=b.new_context(viewport={'width':1280,'height':900},**kw); pg=c.new_page(); pg.errs=[]
        pg.on('pageerror',lambda e:pg.errs.append(str(e)))
        if init: pg.add_init_script(init)
        if store is not None:
            pg.goto(U); pg.evaluate('([k,v])=>localStorage.setItem(k,v)',[K,store])
        pg.goto(U+'#'+hash); pg.reload(); pg.wait_for_timeout(250); return pg
    def fill(pg,vol='3',**o):
        v=dict(customer='Test Co',contact='Asha',origin='innsa',destination='sgsin'); v.update(o)
        for i,x in v.items(): pg.fill('#d-'+i,x)
        pg.locator('#d-volume').press_sequentially(vol); pg.select_option('#d-owner','Amit Verma'); pg.fill('#d-follow',pg.evaluate("new Date().toLocaleDateString('en-CA')"))
    def h1(pg): return pg.locator('h1').inner_text(timeout=1500)
    def stored(pg): return json.loads(pg.evaluate('k=>localStorage.getItem(k)',K) or '[]')
    t('storage holds broken JSON',lambda:(lambda g:(not g.errs and 'No follow' in h1(g),''))(page('{oops')))
    t('storage holds a list with bad entries, good one survives',lambda:(lambda g:('1 overdue' in h1(g),str(g.errs)[:80]))(page(json.dumps([None,{'id':'x'},good]))))
    def vol():
        g=page(); fill(g,vol='0.5'); g.click('form .primary'); s=stored(g); return s and s[0]['volume']==0.5, str(s and s[0]['volume'])
    t('volume 0.5 typed key by key',vol)
    def inf():
        g=page(); fill(g,vol='1e999'); g.click('form .primary'); return not stored(g), str([x['volume'] for x in stored(g)])
    t('absurd volume 1e999 refused',inf)
    def far():
        g=page(); fill(g); g.fill('#d-follow','2062-01-01'); g.click('form .primary'); return not stored(g),''
    t('follow-up year typo 2062 refused',far)
    def yr():
        g=page(json.dumps([good])); i=g.locator('.due .card input[type=date]').first; i.focus(); g.keyboard.type('01',delay=20); g.keyboard.type('15',delay=20); g.keyboard.type('2027',delay=20); g.get_by_text('Save date').first.click(); g.wait_for_timeout(150)
        return stored(g)[0]['followUp']=='2027-01-15', stored(g)[0]['followUp']
    t('new follow-up date typed on a card',yr)
    def hid():
        g=page(); g.select_option('#e-show','Priya Nair'); fill(g); g.click('form .primary'); return g.locator('.board .card',has_text='Test Co').count()==1,''
    t('added enquiry is visible when another salesperson is selected',hid)
    def blocked():
        g=page(init="Storage.prototype.setItem=()=>{throw new Error('full')}"); fill(g); g.click('form .primary'); return g.locator('.warn').count()==1 and not g.errs,''
    t('browser refuses to save, user is told',blocked)
    def nouuid():
        g=page(init="Object.defineProperty(crypto,'randomUUID',{value:undefined})"); fill(g); g.click('form .primary'); return len(stored(g))==1,str(g.errs)[:80]
    t('works without crypto.randomUUID (plain http)',nouuid)
    def xss():
        g=page(); fill(g,customer='<img src=x onerror=window.X=1>'+'W'*150); g.click('form .primary'); g.wait_for_timeout(200)
        g.set_viewport_size({'width':375,'height':800}); w=g.evaluate('document.documentElement.scrollWidth'); return not g.evaluate('window.X') and w<=375 and g.evaluate("[...document.querySelectorAll('.card')].every(c=>c.scrollWidth<=c.clientWidth+1)"),f'width {w}'
    t('HTML and very long name stay harmless and inside the card',xss)
    def tabs():
        g=page('[]'); h=g.context.new_page(); h.goto(U+'#enquiries'); h.wait_for_timeout(200); fill(g); g.click('form .primary'); h.wait_for_timeout(200); fill(h,customer='Second'); h.click('form .primary'); return len(stored(h))==2,str(len(stored(h)))
    t('two open tabs do not overwrite each other',tabs)
    def night():
        c=b.new_context(timezone_id='Asia/Kolkata'); g=c.new_page(); g.clock.install(time='2026-12-28T18:29:00Z'); g.goto(U); e=dict(good,followUp='2026-12-28'); g.evaluate('([k,v])=>localStorage.setItem(k,v)',[K,json.dumps([e])]); g.goto(U+'#enquiries'); g.reload(); a=h1(g); g.clock.run_for(180000); return '1 due today' in a and '1 overdue' in h1(g), a+' -> '+h1(g)
    t('today becomes overdue at midnight with the page left open',night)
    # dashboard
    def empty():
        g=page(hash='dashboard'); g.select_option('#f-month','2025-07'); g.select_option('#f-rep','Karan Malhotra'); g.select_option('#f-zone','South'); x=g.locator('main').inner_text(); return not g.errs and 'NaN' not in x and 'Infinity' not in x, h1(g)
    t('filters that match nothing',empty)
    def combos():
        g=page(hash='dashboard'); bad=[]
        opts=lambda s:g.eval_on_selector_all(s+' option','o=>o.map(x=>x.value)')
        for m in opts('#f-month'):
            g.select_option('#f-month',m)
            for r in opts('#f-rep'):
                g.select_option('#f-rep',r); x=g.locator('main').inner_text()
                for w in ('NaN','Infinity','undefined','-0.0','−0.0','+0.0%'):
                    if w in x: bad.append((m,r,w))
        return not bad and not g.errs, f'{len(bad)} bad {bad[:4]}'
    t('all 156 month and salesperson pairs print clean numbers',combos)
    def md():
        g=page(hash='dashboard'); return g.locator('#f-mode').count()==1 and g.locator('#f-direction').count()==1,''
    t('mode and direction filters exist, as the brief asks',md)
print(f'{sum(map(bool,res))}/{len(res)} passed')
