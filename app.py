import concurrent.futures, re
from datetime import datetime
from urllib.request import Request,urlopen
from zoneinfo import ZoneInfo
from flask import Flask,render_template_string
from bs4 import BeautifulSoup
app=Flask(__name__)
SOURCES=[('IPO GMP Status', 'https://ipogmpstatus.com/'), ('Alphave', 'https://www.alphave.in/ipo'), ('IPOGyani', 'https://ipogyani.com/ipo-gmp-today'), ('IPOwiz', 'https://www.ipowiz.in/ipo/gmp/transline-technologies-ipo'), ('GMP Today', 'https://gmptoday.in/ipo/transline-technologies/'), ('IPO360', 'https://www.ipo360.in/gmp'), ('IPOgmps', 'https://ipogmps.in/ipo-gmp'), ('IPO GMP Radar', 'https://ipogmpradar.com/')]
NUM=r'[+−-]?[0-9][0-9,]*(?:\.[0-9]+)?'
def parse(s):
 return float(s.replace(',', '').replace('−','-'))
def collect(source):
 name,url=source
 try:
  with urlopen(Request(url,headers={'User-Agent':'IPO-GMP-Dashboard/1.0','Cache-Control':'no-cache'}),timeout=7) as r:
   soup=BeautifulSoup(r.read(3000000),'html.parser')
  quotes=[]
  for table in soup.find_all('table'):
   idx=None
   for row in table.find_all('tr'):
    cells=[c.get_text(' ',strip=True) for c in row.find_all(['td','th'],recursive=False)]
    if not cells: continue
    if idx is None:
     ix=lambda pat:next((i for i,c in enumerate(cells) if re.search(pat,c,re.I)),None)
     a,b=ix(r'^(?:ipo(?: name)?|company(?: name)?|issue|name)$'),ix(r'\bGMP\b|grey market premium')
     if a is not None and b is not None and a!=b: idx=(a,b,ix(r'^price band$|^ipo price$|^issue price$'),ix(r'^(?:last )?updated|^date$|^time$'))
     continue
    a,b,p,d=idx
    if len(cells)<=max(a,b): continue
    val=cells[b]; pct=re.search('('+NUM+r')\s*%',val); rupee=re.search(r'₹\s*('+NUM+')',val)
    if pct: out=parse(pct[1])
    elif p is not None and p<len(cells) and (rupee or re.fullmatch(NUM,val.strip())):
     prices=re.findall(r'[0-9][0-9,]*(?:\.[0-9]+)?',cells[p]); cap=parse(prices[-1]) if prices else 0
     if not cap: continue
     out=100*parse(rupee[1] if rupee else val)/cap
    else: continue
    quotes.append((cells[a],f'{out:.1f}%',cells[d] if d is not None and d<len(cells) else 'Not shown'))
  return name,url,list(dict.fromkeys(quotes)),('' if quotes else 'No matching public GMP table found. Open the source to check manually.')
 except Exception as e: return name,url,[],f'Fetch failed: {type(e).__name__}'
@app.get('/')
def dashboard():
 with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool: results=list(pool.map(collect,SOURCES))
 matrix={}
 for name,url,quotes,error in results:
  for ipo,pct,stamp in quotes:
   matrix.setdefault(ipo,{})[name]=(pct,stamp)
 return render_template_string(TEMPLATE,results=results,matrix=matrix,checked=datetime.now(ZoneInfo('Asia/Kolkata')).strftime('%d %b %Y, %H:%M:%S IST')),200,{'Cache-Control':'no-store'}
TEMPLATE="""<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width, initial-scale=1'><title>IPO GMP Dashboard</title><style>body{font:16px system-ui;max-width:950px;margin:2rem auto;padding:0 1rem}table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:.6rem;border-bottom:1px solid #ccc}</style><h1>IPO GMP Dashboard</h1><p>Checked: {{checked}}. Quotes are unofficial and may be stale.</p><form method=get><button>Refresh all sources</button></form><label>Search IPO <input id="q" type="search"></label><div style="overflow:auto"><table><thead><tr><th>IPO</th>{% for name,url,quotes,error in results %}<th><a href="{{url}}">{{name}}</a></th>{% endfor %}<th>Observed range</th></tr></thead><tbody id="ipos">{% for ipo, data in matrix|dictsort %}<tr><th>{{ipo}}</th>{% for name,url,quotes,error in results %}<td>{% if name in data %}{{data[name][0]}}<br><small>{{data[name][1]}}</small>{% else %}—{% endif %}</td>{% endfor %}{% set values=data.values()|map('first')|map('replace','%','')|map('float')|list %}<td>{{values|min}}%–{{values|max}}%</td></tr>{% else %}<tr><td colspan="10">No readable quotes returned.</td></tr>{% endfor %}</tbody></table></div><script>document.getElementById('q').oninput=e=>{for(const r of document.querySelectorAll('#ipos tr'))r.hidden=!r.cells[0].textContent.toLowerCase().includes(e.target.value.trim().toLowerCase())};</script><details><summary>Source status and raw rows</summary>{% for name,url,quotes,error in results %}<h2><a href='{{url}}'>{{name}}</a></h2>{% if error %}<p>{{error}}</p>{% else %}<table><tr><th>IPO</th><th>GMP</th><th>Source quote time</th></tr>{% for ipo,pct,stamp in quotes %}<tr><td>{{ipo}}</td><td>{{pct}}</td><td>{{stamp}}</td></tr>{% endfor %}</table>{% endif %}{% endfor %}</details>"""
if __name__=='__main__': app.run(host='127.0.0.1',port=8000)
