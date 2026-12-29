# 지원사업 공고 수집기: K-Startup, NTIS, 기관 게시판 -> new.json (collect.py가 실행함)
import re, json, sys, html, subprocess, datetime
from urllib.parse import urljoin
import hashlib
KST=datetime.timezone(datetime.timedelta(hours=9))
def get(url,data=None):
    cmd=["curl","-sL","-m","30","-A","Mozilla/5.0",url]+(["-X","POST","-d",data] if data else [])
    return subprocess.run(cmd,capture_output=True).stdout.decode("utf-8","replace")
def clean(s): return re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>","",s))).strip()
items={}
# 제외 분야: 시설·공간·보육, 멘토링·컨설팅·교육, 행사·네트워크, 창업교육
SKIP={"시설ㆍ공간ㆍ보육","멘토링ㆍ컨설팅ㆍ교육","행사ㆍ네트워크","창업교육"}
seen=set()
# K-Startup
KS="https://www.k-startup.go.kr/web/contents/bizpbanc-ongoing.do"
for p in range(1,80):
    h=get(f"{KS}?page={p}&pbancClssCd=PBC010&ordFld=regist")
    lis=re.findall(r'<li class="notice">(.*?)</li>',h,re.S)
    new=0
    for li in lis:
        m=re.search(r'go_view\((\d+)\)',li)
        if not m or m.group(1) in seen: continue
        sn=m.group(1); seen.add(sn); new+=1
        flags=[clean(x) for x in re.findall(r'<span class="flag[^"]*">(.*?)</span>',li,re.S)]
        flags=[f for f in flags if not f.startswith("D-") and f!="마감임박"]
        if len(flags)>1 and flags[1] in SKIP: continue
        t=re.search(r'<p class="tit">(.*?)</p>',li,re.S)
        d={};rest=[]
        for b in [clean(x) for x in re.findall(r'<span class="list">(.*?)</span>',li,re.S)]:
            for k,key in (("등록일자","reg"),("시작일자","start"),("마감일자","end"),("조회","views")):
                if b.startswith(k): d[key]=b[len(k):].strip(); break
            else: rest.append(b)
        items["ks-"+sn]={"id":"ks-"+sn,"src":"K-Startup","region":"전국","title":clean(t.group(1)) if t else "",
          "kind":flags[0] if flags else "","field":flags[1] if len(flags)>1 else "",
          "program":rest[0] if rest else "","agency":rest[1] if len(rest)>1 else "",
          "reg":d.get("reg",""),"start":d.get("start",""),"end":d.get("end",""),
          "url":f"{KS}?schM=view&pbancSn={sn}"}
    if new==0: break
ks=len(items)
# NTIS
NT="https://www.ntis.go.kr/rndgate/eg/un/ra/"
h=get(NT+"mng.do","pageIndex=1&pageUnit=100&searchStatusList=P,B")
tb=h[h.find('<table class="basic_list"'):]
tb=tb[:tb.find('</table>')]
for tr in re.findall(r'<tr[^>]*>(.*?)</tr>',tb,re.S):
    m=re.search(r"fn_view\('(\d+)'\)",tr)
    if not m: continue
    cell=lambda n:(lambda x:clean(x.group(1)) if x else "")(re.search(r'data-title="'+n+r'"[^>]*>(.*?)</td>',tr,re.S))
    a=re.search(r'title="([^"]*)"',tr[tr.find("fn_view"):])
    dt=lambda s:s.replace(".","-")
    uid=m.group(1)
    items["nt-"+uid]={"id":"nt-"+uid,"src":"NTIS","region":"전국","title":(html.unescape(a.group(1)) if a else "") or clean(cell("공고명")),
      "kind":cell("현황"),"field":"기술개발(R&D)","program":"","agency":cell("부처명"),
      "reg":dt(cell("접수일")),"start":dt(cell("접수일")),"end":dt(cell("마감일")),
      "url":f"{NT}view.do?roRndUid={uid}&flag=rndList"}

nt=len(items)-ks
# ---- 기관 게시판 (일반 파서) ----
G_SKIP=re.compile(r"결과|수상작|당선작|입찰|채용|합격|면접|임대료|낙찰|개찰|인사발령|휴무|퇴직연금|입주기업|입주작가|입주 |보육센터|교육생|교육 프로그램|교육 모집|교육과정|과정 모집|활용 교육|멘토링|이벤트|네트워킹|밋업|행사|박람회|컨퍼런스|공연|캠프")
D=r"(?<!\d)(20\d\d)[.\-/년]\s?(\d{1,2})[.\-/월]\s?(\d{1,2})|(?<![\d.])(\d\d)\.(\d\d)\.(\d\d)(?![\d.])"
def dates(s):
    o=[]
    for a,b,c,x,y,z in re.findall(D,s):
        try:
            v=datetime.date(int(a),int(b),int(c)) if a else datetime.date(2000+int(x),int(y),int(z))
            if 2020<=v.year<=2030: o.append(v.isoformat())
        except ValueError: pass
    return o
def rows(h,base):
    out=[];seen=set()
    h=h.replace('<div class="divTableRow">','</tr><tr>')
    blocks=re.findall(r"<tr[^>]*>(.*?)</tr>",h,re.S)+re.findall(r"<li[^>]*>((?:(?!<li[ >]).)*?)</li>",h,re.S)
    for b in blocks:
        best=None
        for m in re.finditer(r"<a([^>]*)>(.*?)</a>",b,re.S):
            if re.search(r'href="mailto:',m.group(1)):continue
            t=clean(m.group(2))
            w=re.match(r"^(자세히보기|자세히 보기|바로가기|상세보기)\s*\((.*)\)\s*$",t)
            if w:t=w.group(2).strip()
            if len(t)>=8 and (not best or len(t)>len(best[1])): best=(m.group(1),t)
        if not best: continue
        ds=dates(clean(b))
        if not ds: continue
        attrs,t=best
        cat=re.search(r'<span class="step_color_\d+">([^<]*)</span>',b)
        cat=clean(cat.group(1)) if cat else ""
        if cat and t.startswith(cat): t=t[len(cat):].strip()
        if cat in ("입주&보육","교육/멘토링"): continue
        t=re.sub(r"\s*(새글|NEW|new)$","",t)
        if t in seen: continue
        seen.add(t)
        hm=re.search(r'href="([^"]*)"',attrs); href=html.unescape(hm.group(1)) if hm else ""
        url=urljoin(base,href) if href and not href.startswith(("javascript","#")) else ""
        url=re.sub(r";jsessionid=[^?#]*","",url)
        oc=re.search(r"""(?:onclick="|href="javascript:)([^"]*)""",attrs)
        dd=re.search(r"D-(\d+)",clean(b))
        out.append({"title":t,"url":url,"js":oc.group(1) if oc else "","dates":ds,"dday":int(dd.group(1)) if dd else None,"cat":cat})
    return out
SITES=[ # (이름, 지역, 게시판 URL, POST 데이터, 상세링크 만드는 함수)
("전북창업정보(JBCI)","전북","https://www.jbci.or.kr/sub/business_1.html?offset={o}",None,None),
("전북대 창업지원단","전북","https://top.jbnu.ac.kr/changup/26561/subview.do",None,None),
("전북 성장사다리","전북","https://www.jblc.or.kr/bbs/board.php?bo_id=notice",None,None),
("전북콘텐츠융합진흥원","전북","https://www.jcon.or.kr/board/list.php?bbsId=BBSMSTR_000000000001&pageId=C000000016",None,None),
("전북지역산업진흥원","전북","https://jb.riia.or.kr/",None,None),
("전주관광재단","전북","https://www.jjto.or.kr/main/?menu=121",None,None),
("전북문화관광재단","전북","https://www.jbct.or.kr/organ/site/menu/MENU_000000000000238",None,None),
("충남콘텐츠진흥원","충남","https://ccon.kr/bbs/board.php?bo_table=bsnt",None,None),
("충남콘텐츠진흥원(유관기관)","충남","https://ccon.kr/bbs/board.php?bo_table=ont",None,None),
("충남청년포털","충남","https://youth.chungnam.go.kr/web/main/bbs/cnyouth_notice/list",None,None),
("IRIS","전국","https://www.iris.go.kr/contents/retrieveBsnsAncmBtinSituListView.do",None,None),
("SMTECH","전국","https://www.smtech.go.kr/front/ifg/no/notice02_list.do",None,None),
("NIPA","전국","https://www.nipa.kr/home/2-2",None,None),
("KIAT","전국","https://www.kiat.or.kr/front/board/boardContentsListAjax.do","board_id=90&miv_pageNo=1&miv_pageSize=30",
   lambda js:(lambda m:"https://www.kiat.or.kr/front/board/boardContentsView.do?board_id=90&contents_id="+m.group(1) if m else "")(re.search(r"contentsView\('(\w+)'",js))),
("한국콘텐츠진흥원","콘텐츠·관광","https://www.kocca.kr/kocca/pims/list.do?menuNo=204104",None,None),
("투어라즈","콘텐츠·관광","https://touraz.kr/announcementList",None,None),
("경기테크노파크","수도권","https://www.gtp.or.kr/web/bbs/noticeList.jsp?gubun=anno",None,None),
("경기테크노파크 사업","수도권","https://pms.gtp.or.kr/web/business/webBusinessList.do",None,None),
("전북테크노파크","전북","https://www.jbtp.or.kr/board/list.jbtp?boardId=BBS_0000006&menuCd=DOM_000000102001000000",None,None),
("충남테크노파크","충남","https://www.ctp.or.kr/business/data.do",None,None),
("충남콘텐츠코리아랩","충남","https://www.cckl.kr/community/board.do",None,None),
("호서대 창업지원단","충남","https://startup.hoseo.ac.kr/main/menu?gc=627EWGV",None,None),
("호서대 창업지원단(공지)","충남","https://startup.hoseo.ac.kr/main/menu?gc=605XOAS",None,None),
("호서대 산학협력단","충남","https://iacf.hoseo.ac.kr/bbs/board.php?bo_id=notice",None,None),
("익산청년시청","전북","https://youthforest.iksan.go.kr/index.iksan?menuCd=DOM_000000105002001000",None,None),
("충남창조경제혁신센터","충남","https://ccei.creativekorea.or.kr/chungnam/custom/notice_list.do",None,None),
("충남 RISE 센터","충남","https://www.cnrise.or.kr/pbanc/pbancList?mid=602002000000",None,None),
("전주정보문화산업진흥원","전북","https://www.jica.or.kr/2025/inner.php?sMenu=A1000",None,None),
("홀로그램 포털","전북","https://holoportal.kr/planweb/board/list.9is?contentUid=816acb6d997fe63c0199837489d6004a&boardUid=ff8080816f847981016fad62f7380901&contentUid=816acb6d997fe63c0199837489d6004a&subPath=",None,None),
]
today=datetime.datetime.now(KST).date()
site_counts={}
for name,region,url,post,mk in SITES:
    pages=[url.format(o=o) for o in (0,10,20,30)] if "{o}" in url else [url]
    n=0
    for pu in pages:
        rs=[]
        for attempt in range(3):
            try: rs=rows(get(pu,post),pu)
            except Exception: rs=[]
            if rs: break
        for r in rs:
            if G_SKIP.search(r["title"]): continue
            ds=sorted(set(r["dates"])); reg=ds[0]; end=ds[-1] if len(ds)>1 else ""
            if r["dday"] is not None: end=(today+datetime.timedelta(days=r["dday"])).isoformat()
            if end and end<today.isoformat(): continue
            if not end and reg<(today-datetime.timedelta(days=45)).isoformat(): continue
            link=r["url"] or (mk(r["js"]) if mk else "") or url.format(o=0)
            key="g-"+hashlib.md5((name+r["title"]).encode()).hexdigest()[:12]
            items[key]={"id":key,"src":name,"region":region,"title":r["title"],"kind":"","field":r.get("cat",""),"program":"","agency":name,
              "reg":reg,"start":reg,"end":end,"url":link}
            n+=1
    site_counts[name]=n

norm=lambda t:re.sub(r"[^가-힣A-Za-z0-9]","",re.sub(r"^\[[^\]]*\]","",t)).lower()
seen={};
for k in [k for k in items if not k.startswith("g-")]+[k for k in items if k.startswith("g-")]:
    n=norm(items[k]["title"])
    if n in seen: del items[k]; continue
    seen[n]=k
for name in site_counts: site_counts[name]=sum(1 for x in items.values() if x["src"]==name)
out={"updated":datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
     "counts":dict({"K-Startup":ks,"NTIS":nt},**site_counts),
     "items":sorted(items.values(),key=lambda x:(x["reg"],x["id"]),reverse=True)}
if len(items)<30: sys.exit("too few items, not writing: %d"%len(items))
json.dump(out,open(sys.argv[1],"w",encoding="utf-8"),ensure_ascii=False,separators=(",",":"))
print(out["updated"],out["counts"])
