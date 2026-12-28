import json,sys,pathlib,asyncio
from playwright.async_api import async_playwright
PAGES=sys.argv[1:] or []
BASE="http://127.0.0.1:8790"
JS="""()=>{
 const q=(s)=>document.querySelectorAll(s);
 const main=document.querySelector('#app,main,.shell-main')||document.body;
 const cls={};main.querySelectorAll('*').forEach(e=>{if(e.className&&typeof e.className==='string')e.className.split(/\\s+/).forEach(c=>{if(c)cls[c]=(cls[c]||0)+1})});
 const small=[...main.querySelectorAll('p,span,div,small,td')].filter(e=>{const t=e.textContent.trim();const fs=parseFloat(getComputedStyle(e).fontSize);return t&&fs<11&&e.children.length===0}).map(e=>e.textContent.trim().slice(0,40));
 const txt=[...main.querySelectorAll('h1,h2,h3,.card-title,.desc,.muted,.hint')].slice(0,14).map(e=>e.tagName+'.'+(e.className||'')+': '+e.textContent.trim().slice(0,44));
 return {h1:q('main h1,#app h1').length,h1text:[...q('h1')].map(e=>e.textContent.trim()),
  tables:q('main table').length,forms:q('main form').length,inputs:q('main input,main select,main textarea').length,
  buttons:q('main button').length,btns:[...q('main button')].slice(0,10).map(e=>e.textContent.trim().slice(0,16)),
  cards:q('main .card').length,cls:Object.entries(cls).sort((a,b)=>b[1]-a[1]).slice(0,26),
  small:small.slice(0,10),smallN:small.length,heads:txt,docW:document.documentElement.scrollWidth,vw:innerWidth}}"""
async def main():
 async with async_playwright() as pw:
  b=await pw.chromium.launch()
  out={}
  for p in PAGES:
   r={}
   for mode,(w,h) in {"desk":(1440,900),"mob":(390,844)}.items():
    c=await b.new_context(viewport={"width":w,"height":h})
    pg=await c.new_page()
    errs=[];pg.on("pageerror",lambda e:errs.append(str(e)))
    await pg.goto(f"{BASE}/admin/{p}",wait_until="networkidle")
    await pg.wait_for_timeout(1200)
    d=await pg.evaluate(JS);d["errs"]=errs
    r[mode]=d;await c.close()
   out[p]=r
  css=pathlib.Path("src/adapters/admin_web/static/workspace/pages")
  for p in PAGES:
   f=css/f"{p}.css"
   txt=f.read_text(encoding="utf-8") if f.exists() else ""
   import re
   body=re.sub(r"/\\*.*?\\*/","",txt,flags=re.S)
   out[p]["css"]={"file":f.name,"lines":txt.count("\\n"),"imp":body.count("!important"),"vars":("--bg:" in body or "--bg :" in body),"bytes":len(txt)}
  print(json.dumps(out,ensure_ascii=False,indent=1))
  json.dump(out,open("/home/user/phase45-dump.json","w"),ensure_ascii=False,indent=1)
asyncio.run(main())
