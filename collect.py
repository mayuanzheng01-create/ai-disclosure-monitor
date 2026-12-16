"""Daily official disclosure collector. No LLM. Network adapters are provisional."""
import argparse, csv, datetime as dt, html, json, os, re, time
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from zoneinfo import ZoneInfo
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from bs4 import BeautifulSoup
from classify import classify
ROOT=Path(__file__).resolve().parent
SITE=ROOT/'production'
SITE.mkdir(exist_ok=True)
TZ=ZoneInfo('Asia/Shanghai')
MARKETS={'CN':'A股','HK':'港股','US':'美股'}
FORMS={'8-K':'重大事项报告','6-K':'境外发行人报告','10-K':'年度报告','10-Q':'季度报告','20-F':'年度报告','40-F':'年度报告','S-1':'注册声明','F-1':'注册声明','S-4':'并购注册声明','F-4':'并购注册声明','424B5':'证券发行补充说明','DEF 14A':'股东大会委托书'}

def clean(x): return ' '.join(BeautifulSoup(html.unescape(str(x or '')), 'html.parser').get_text(' ',strip=True).split())
def load_companies():
    with (ROOT/'companies.csv').open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
    keys=set()
    for r in rows:
        m,c=r['market'],r['code']
        if m not in MARKETS or not c or (m,c) in keys: raise ValueError(f'名单错误或重复: {r}')
        if m=='CN' and not re.fullmatch(r'\d{6}',c) or m=='HK' and not re.fullmatch(r'\d{5}',c): raise ValueError(f'代码格式错误: {r}')
        keys.add((m,c))
    return rows

def session(ua):
    s=requests.Session(); s.headers.update({'User-Agent':ua,'Accept':'application/json, text/html, */*'})
    retry=Retry(total=2,backoff_factor=1,status_forcelist=[429,500,502,503,504],allowed_methods={'GET','POST'},respect_retry_after_header=False)
    s.mount('https://',HTTPAdapter(max_retries=retry)); return s

def get(s,url,**kw):
    r=s.get(url,timeout=(8,20),**kw);r.raise_for_status();return r

def record(c,d,title,url,key,kind='',summary=''):
    hosts={'CN':{'static.cninfo.com.cn','www.cninfo.com.cn'},'HK':{'www1.hkexnews.hk','www.hkexnews.hk','www3.hkexnews.hk','hkexnews.hk'},'US':{'www.sec.gov'}}
    parsed=urlsplit(url)
    if not title or not key or parsed.scheme!='https' or parsed.netloc not in hosts[c['market']]: raise ValueError('公告字段不完整或原文链接不在官方域名')
    category, priority = classify(title,kind)
    review=priority=='待核查'
    if review: priority='一般'
    return dict(id=f"{c['market']}:{c['code']}:{key}",market=c['market'],code=c['code'],name=c['name'],sector=c['sector'],date=d,title=title,url=url,kind=kind,summary=summary,category=category,priority=priority,review=review,routine=priority=='例行')

def is_routine(title,kind):
    return bool(re.search(r'月報表|月报表|翌日披露報表|翌日披露报表|回购股份进展|回購股份進展|股东大会通知|股東大會通告|董事名单与其角色|董事名單與其角色|独立董事.*述职报告',title)) or kind in {'3','4','5','144','SC 13G','SC 13G/A'}

def cn_range(s,companies,start,end):
    s.headers.update({'Referer':'https://www.cninfo.com.cn/new/commonUrl?url=disclosure/list/notice','X-Requested-With':'XMLHttpRequest','Origin':'https://www.cninfo.com.cn'})
    out=[]; errors=[]
    for c in companies:
        code=c['code']; oid=c['org_id']; seen=set()
        try:
            # The stock + orgId query avoids the bulk endpoint repeatedly returning page 1.
            for page in range(1,21):
                payload=dict(pageNum=page,pageSize=30,column='sse' if code.startswith(('60','68')) else 'szse',tabName='fulltext',plate='',stock=f'{code},{oid}',searchkey='',secid='',category='',trade='',seDate=f'{start}~{end}',sortName='',sortType='',isHLtitle='false')
                r=s.post('https://www.cninfo.com.cn/new/hisAnnouncement/query',data=payload,timeout=(8,20)); r.raise_for_status(); j=r.json()
                if 'announcements' not in j or not isinstance(j.get('hasMore'),bool): raise ValueError('CNInfo 返回结构异常')
                batch=j['announcements'] or []
                if not isinstance(batch,list) or (not batch and j['hasMore']): raise ValueError('CNInfo 分页返回异常')
                ids={str(x['announcementId']) for x in batch}
                if ids and ids<=seen: raise ValueError('CNInfo 重复返回同一页，结果不完整')
                seen.update(ids)
                for x in batch:
                    if str(x['secCode'])!=code or x.get('orgId')!=oid: raise ValueError('公告发行人标识不符')
                    released=dt.datetime.fromtimestamp(int(x['announcementTime'])/1000,TZ)
                    d=released.date().isoformat()
                    if not start<=d<=end: continue
                    row=record(c,d,clean(x['announcementTitle']),urljoin('https://static.cninfo.com.cn/',x['adjunctUrl']),str(x['announcementId']))
                    row['published']=released.isoformat(timespec='seconds') if released.time()!=dt.time() else d
                    out.append(row)
                if not j['hasMore']:
                    if j.get('totalAnnouncement',0)>len(seen): raise ValueError('返回条数少于接口总数')
                    break
                time.sleep(.25)
            else: raise ValueError('超过分页上限')
        except Exception as e: errors.append(f"{code} {c['name']}: {e}")
        time.sleep(.25)
    return list({r['id']:r for r in out}.values()),errors

def cn(s,companies,day):
    return cn_range(s,companies,day,day)

def hk(s,companies,day):
    codes={c['code']:c for c in companies}; out=[];errors=[]
    p=dict(sortDir='0',sortByOptions='DateTime',category='0',market='SEHK',stockId='-1',documentType='-1',fromDate=day.replace('-',''),toDate=day.replace('-',''),title='',searchType='0',t1code='-2',t2Gcode='-2',t2code='-2',rowRange='2000',lang='ZH')
    try:
        j=get(s,'https://www1.hkexnews.hk/search/titleSearchServlet.do',params=p,headers={'Referer':'https://www1.hkexnews.hk/search/titlesearch.xhtml'}).json()
        rows=j['result'];rows=json.loads(rows) if isinstance(rows,str) else rows
        if not isinstance(rows,list): raise ValueError('返回结构异常')
        if len(rows)>=2000 or j.get('hasNextRow') is not False or j.get('recordCnt')!=len(rows): errors.append('HKEX 返回可能截断，需核查分页')
        for x in rows:
            match=set(re.findall(r'(?<!\d)\d{1,5}(?!\d)',str(x.get('STOCK_CODE',''))))
            for code in {v.zfill(5) for v in match}&codes.keys():
                try:
                    raw=str(x['DATE_TIME']); m=re.search(r'(\d{4})[/-](\d{1,2})[/-](\d{1,2})',raw)
                    if m: d=dt.date(*map(int,m.groups())).isoformat()
                    else:
                        m=re.search(r'(\d{1,2})[/-](\d{1,2})[/-](\d{4})',raw)
                        if not m: raise ValueError('日期格式未知')
                        a,b,y=map(int,m.groups()); d=dt.date(y,b,a).isoformat()
                    if d!=day: continue
                    link=x['FILE_LINK']; title=clean(x['TITLE'])
                    row=record(codes[code],d,title,urljoin('https://www1.hkexnews.hk/',link),str(x.get('NEWS_ID') or link),clean(x.get('LONG_TEXT'))); row['published']=raw; out.append(row)
                except Exception as e: errors.append(f'{code}: {e}')
    except Exception as e: errors.append(f'HKEX: {e}')
    return out,errors

def sec_exhibit_title(s,index):
    """Best effort: use official exhibit description, never invent a headline."""
    soup=BeautifulSoup(get(s,index).text,'html.parser')
    for row in soup.select('table.tableFile tr'):
        cells=row.find_all('td')
        if len(cells)>=4 and cells[3].get_text(strip=True).startswith('EX-99'):
            desc=clean(cells[1].get_text(' ',strip=True))
            if desc and not re.fullmatch(r'(?i)(exhibit[\s\d.\-]*|press release|news release|earnings release|ex-99[.\d]*|press release dated.*)',desc): return desc
    return ''

def us(s,companies,day):
    out=[];errors=[]
    for c in companies:
        try:
            cik=int(c['cik']); cache=getattr(s,'filings_cache',{}); s.filings_cache=cache
            if cik not in cache: cache[cik]=get(s,f'https://data.sec.gov/submissions/CIK{cik:010d}.json').json()
            j=cache[cik]
            if c['code'].upper() not in {x.upper() for x in j.get('tickers',[])}: raise ValueError('证券代码不在 SEC 当前发行人记录中')
            a=j['filings']['recent']
            for i,d in enumerate(a['filingDate']):
                if d!=day: continue
                form=a['form'][i]; base=form.removesuffix('/A'); acc=a['accessionNumber'][i]; desc=clean(a.get('primaryDocDescription',['']*len(a['form']))[i]); url=f'https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace("-", "")}/{acc}-index.htm'
                label=FORMS.get(base,form); title=f'{label}（{form}）' if label!=form else form
                if base in {'8-K','6-K'}:
                    try:
                        exhibit=sec_exhibit_title(s,url)
                        if exhibit: title=exhibit+f'（{form}）'
                        time.sleep(.2)
                    except Exception: pass # index link remains valid; generic title is explicit
                if desc and desc.upper()!=form.upper() and desc.lower() not in title.lower(): title+=' · '+desc
                row=record(c,d,title,url,acc,form); row['published']=a.get('acceptanceDateTime',['']*len(a['form']))[i]; out.append(row)
        except Exception as e: errors.append(f"{c['code']} {c['name']}: {e}")
        if c.get('cik') and day==getattr(s,'first_day',day): time.sleep(.2)
    return out,errors

def save(data):
    for r in data['records']:
        r['category'],r['priority']=classify(r['title'],r.get('kind',''))
        r['review']=r['priority']=='待核查'
        if r['review']: r['priority']='一般'
        r['routine']=r['priority']=='例行'
    p=SITE/'data.js'; tmp=p.with_suffix('.tmp'); tmp.write_text('window.RADAR_DATA = '+json.dumps(data,ensure_ascii=False).replace('\u2028','\\u2028').replace('\u2029','\\u2029')+';\n',encoding='utf-8');tmp.replace(p)
    p=SITE/'archive.json';tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(p)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--date',help='YYYY-MM-DD，按各市场当地公告日期');ap.add_argument('--days',type=int,default=3);ap.add_argument('--market',choices=MARKETS);args=ap.parse_args()
    if not 1<=args.days<=7: ap.error('--days 1–7')
    yesterday=dt.datetime.now(TZ).date()-dt.timedelta(days=1)
    days=[dt.date.fromisoformat(args.date)] if args.date else [yesterday-dt.timedelta(days=i) for i in range(args.days)]
    companies=load_companies(); p=SITE/'archive.json';data=json.loads(p.read_text(encoding='utf-8')) if p.exists() else {'records':[],'status':{},'updated':None}
    data['companies']=companies; records={r['id']:r for r in data['records']}; now=dt.datetime.now(TZ).isoformat(timespec='seconds')
    for m,fn in [('CN',cn),('HK',hk),('US',us)]:
        if args.market and m!=args.market: continue
        cs=[c for c in companies if c['market']==m]
        if not cs: continue
        us_now=dt.datetime.now(ZoneInfo('America/New_York'))
        us_day=us_now.date()-dt.timedelta(days=us_now.hour<16)
        market_days=[us_day-dt.timedelta(days=i) for i in range(args.days)] if m=='US' and not args.date else days
        ua=os.getenv('SEC_USER_AGENT','').strip() if m=='US' else 'Mozilla/5.0 (compatible; AI Disclosure Radar/0.1)'
        with session(ua or 'AI Disclosure Radar') as s:
            s.first_day=market_days[0].isoformat()
            if m=='CN':
                cn_rows,cn_errors=cn_range(s,cs,min(market_days).isoformat(),max(market_days).isoformat())
            for day in market_days:
                d=day.isoformat(); print(m,d,flush=True)
                if m=='US' and '@' not in ua: rows,errors=[],['未配置 SEC_USER_AGENT 联系邮箱']
                elif m=='CN': rows,errors=[r for r in cn_rows if r['date']==d],cn_errors
                else:
                    try: rows,errors=fn(s,cs,d)
                    except Exception as e: rows,errors=[],[str(e)]
                for r in rows: records[r['id']]=r
                market_status=data['status'].setdefault(d,{})
                previous=market_status.get(m,{})
                market_status[m]={'state':('partial' if rows else 'failed_or_incomplete') if errors else 'ok','count':sum(r['date']==d and r['market']==m for r in records.values()),'errors':errors,'checked':now,'last_success':previous.get('last_success') if errors else now,'companies':len(cs)}
                print(f'  {len(rows)} records; {len(errors)} warnings',flush=True)
                for e in errors: print('  WARN',e,flush=True)
                data['records']=sorted(records.values(),key=lambda x:(x['date'],x['market'],x['code'],x['id']),reverse=True);data['checked']=now
                if not errors: data['updated']=now
                save(data)
    save(data)
    (SITE/'index.html').write_bytes((ROOT/'site'/'index.html').read_bytes())
if __name__=='__main__': main()
