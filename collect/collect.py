"""매일 공고를 모아 site/data.json을 새로 만든다.
- scraper.py: K-Startup, NTIS, 기관 게시판
- 기업마당: 새 글만 이어서 받음
- 오늘 못 받은 기관은 지난번 공고 중 아직 마감 전인 것을 그대로 둔다.
사용: python3 collect/collect.py site/data.json
"""
import datetime, html, json, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
KST = datetime.timezone(datetime.timedelta(hours=9))
now = datetime.datetime.now(KST); today = now.date().isoformat()
old45 = (now.date() - datetime.timedelta(days=45)).isoformat()
path = sys.argv[1]
prev = json.load(open(path, encoding="utf-8"))
last = dict(prev.get("last", {}))
SKIP = re.compile(r"결과|수상작|당선작|입찰|채용|합격|면접|임대료|낙찰|개찰|인사발령|휴무|퇴직연금|입주기업|입주작가|입주 |보육센터|교육생|교육 프로그램|교육 모집|교육과정|과정 모집|활용 교육|멘토링|이벤트|네트워킹|밋업|행사|박람회|컨퍼런스|공연|캠프|직원|계약직|특강|강사|마감 안내|선정 안내")
norm = lambda t: re.sub(r"[^가-힣A-Za-z0-9]", "", re.sub(r"^\[[^\]]*\]", "", t)).lower()
label = lambda n: re.sub(r"\(공지\)$", "", n)
alive = lambda i: i["end"] >= today if i.get("end") else (i.get("reg") or "") >= old45 or i["src"] == "기업마당"

def region(title):
    m = re.match(r"\s*\[([^\]]+)\]", title); r = m.group(1) if m else ""
    if not r: return "전국"
    if "전북" in r: return "전북"
    if "충남" in r: return "충남"
    return "수도권" if any(x in r for x in ("서울", "경기", "인천")) else "다른 시·도"

def bizinfo(maxid):
    """기업마당 새 공고. 접속이 안 되면 None."""
    out, ok = [], False
    for p in range(1, 90):
        r = subprocess.run(["curl", "-sL", "-m", "30", "--retry", "2", "-A", "Mozilla/5.0",
            f"https://www.bizinfo.go.kr/sii/siia/selectSIIA200View.do?rows=15&cpage={p}&schEndAt=N"], capture_output=True)
        h = r.stdout.decode("utf-8", "replace"); ids = []
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
            td = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", x))).strip() for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
            m = re.search(r"pblancId=PBLN_0000000(\d+)", tr)
            if not m or len(td) < 7: continue
            ok = True; ids.append(int(m.group(1)))
            ds = re.findall(r"20\d\d-\d\d-\d\d", td[3]); start, end = (ds[0], ds[-1]) if len(ds) > 1 else ("", "")
            if SKIP.search(td[2]): continue
            out.append({"id": "bz-" + m.group(1), "src": "기업마당", "region": region(td[2]), "title": td[2], "kind": "", "field": td[1], "program": "",
                "agency": td[5] if td[5] and td[5] != "기초자치단체" else td[4], "reg": td[6], "start": start or td[6], "end": end,
                "url": "https://www.bizinfo.go.kr/sii/siia/selectSIIA200Detail.do?pblancId=PBLN_0000000" + m.group(1)})
        if not ids or max(ids) <= maxid: break
    return out if ok else None

new = {"items": [], "counts": {}}
tmp = os.path.join(tempfile.mkdtemp(), "new.json")
r = subprocess.run([sys.executable, os.path.join(HERE, "scraper.py"), tmp], capture_output=True, text=True)
print(r.stdout[-1500:], r.stderr[-800:])
if os.path.exists(tmp): new = json.load(open(tmp, encoding="utf-8"))
for i in new["items"]: i["src"] = label(i["src"])
got = {i["src"] for i in new["items"]}
biz = bizinfo(max([int(i["id"][3:]) for i in prev["items"] if i["id"].startswith("bz-")] or [0]))
print("기업마당:", "접속 안 됨" if biz is None else f"{len(biz)}건 받음")
if biz is not None: last["기업마당"] = today
if not got and biz is None: sys.exit("모은 공고가 없어서 파일을 바꾸지 않았어요.")
for s in got: last[s] = today

items, seen = {}, set()
def add(i):
    n = norm(i["title"])
    if not n or n in seen or not alive(i): return
    seen.add(n); i.pop("via", None); items[i["id"]] = i
for i in new["items"]: add(i)
for i in biz or []: add(i)
for i in prev["items"]:            # 오늘 못 받은 기관과 기업마당 기존 글
    if i["src"] not in got: add(i)
counts = {}
for i in items.values(): counts[i["src"]] = counts.get(i["src"], 0) + 1
out = {"updated": now.strftime("%Y-%m-%d %H:%M"), "counts": counts, "last": last,
       "items": sorted(items.values(), key=lambda x: (x["reg"], x["id"]), reverse=True)}
json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(out["updated"], len(items), "건", counts); print("오늘 받은 곳:", sorted(k for k, v in last.items() if v == today))
