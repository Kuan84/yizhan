"""抓漏：從文化部「展覽資訊」開放資料（data.gov.tw/dataset/6012，政府資料開放授權條款第1版）
找出主要場館有、藝棧還沒收的展覽，輸出精簡名單。只用標準函式庫。
已看過但決定不收的展覽記在 tools/scout_skip.txt（一行一個名稱），不會再出現。
用法：python tools/scout.py events.json 輸出.json"""
import json, os, re, sys, time, unicodedata, urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone

URL = 'https://cloud.culture.tw/frontsite/trans/SearchShowAction.do?method=doFindTypeJ&category=6'
MAX = 60
VENUES = ('故宮博物院|臺北市立美術館|北美館|台北當代藝術館|臺北當代藝術館|國立歷史博物館|國立臺灣博物館|北師美術館|'
 '富邦美術館|忠泰美術館|關渡美術館|鳳甲美術館|國家攝影文化中心|臺灣當代文化實驗場|C-LAB|台北當代工藝|臺灣科學教育館|'
 '松山文創|華山1914|中正紀念堂|國父紀念館|新北市美術館|鶯歌陶瓷|朱銘美術館|十三行博物館|淡水古蹟|有章藝術博物館|'
 '桃園市立美術館|兒童美術館|橫山書法|新竹市美術館|玻璃工藝博物館|三義木雕|苗栗陶瓷|國立臺灣美術館|臺中市立美術館|'
 '纖維工藝|國家漫畫博物館|亞洲大學附屬現代美術館|勤美術館|自然科學博物館|臺中國家歌劇院|臺灣工藝研究|工藝文化|毓繡美術館|'
 '嘉義市立美術館|故宮南院|南部院區|臺南市美術館|奇美博物館|臺灣文學館|臺灣歷史博物館|史前文化博物館|'
 '高雄市立美術館|內惟藝術中心|駁二|科學工藝博物館|衛武營|屏東美術館|宜蘭美術館|蘭陽博物館|傳統藝術中心|'
 '花蓮縣石雕|臺東美術館|台東美術館|郵政博物館')
SKIP = ('常設|典藏常態|研習|工作坊|講座|徵件|徵選|報名|課程|導覽|競賽|比賽|美展得獎|學生|畢業|師生|成果展|社團|校友|'
 '兒童畫|樂齡|志工|書展|圖書|市集|招生|說故事|親子體驗|DIY')

def norm(s):
    s = unicodedata.normalize('NFKC', s or '').lower().replace('台', '臺')
    return re.sub(r'[^0-9a-z\u4e00-\u9fff]', '', s)
def grams(s): return {s[i:i+2] for i in range(len(s)-1)}
STOP = grams('特展個展聯展巡迴展創作展展覽藝術展') | {'20', '02', '26', '25', '27'}
def same(a, b):
    a, b = norm(a), norm(b)
    if not a or not b: return False
    if len(min(a, b, key=len)) >= 4 and (a in b or b in a): return True
    x, y = grams(a) - STOP, grams(b) - STOP
    return bool(x and y) and len(x & y) / min(len(x), len(y)) >= .5
def day(s):
    m = re.match(r'(\d{4})\D(\d{1,2})\D(\d{1,2})', s or '')
    return '%s-%02d-%02d' % (m[1], int(m[2]), int(m[3])) if m else ''
def fetch():
    for i in range(6):
        try:
            q = urllib.request.Request(URL, headers={'User-Agent': 'yizhan-scout (+https://kuan84.github.io/yizhan/)'})
            with urllib.request.urlopen(q, timeout=60) as r: return json.loads(r.read().decode('utf-8-sig'), strict=False)
        except Exception as e:
            err = e; time.sleep(45)
    raise err

def main(src, out):
    now = datetime.now(timezone(timedelta(hours=8)))
    lo, hi, t = [(now + timedelta(days=n)).strftime('%Y-%m-%d') for n in (7, 60, 0)]
    res = {'madeAt': now.isoformat(timespec='minutes')}
    try: data = fetch()
    except Exception as e:
        res['error'] = f'{type(e).__name__}: {e}'[:300]; json.dump(res, open(out, 'w'), ensure_ascii=False); print(res); return
    have = [e for e in json.load(open(src, encoding='utf-8')) if e.get('title')]
    skip = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scout_skip.txt')
    seen = {norm(x) for x in open(skip, encoding='utf-8')} if os.path.exists(skip) else set()
    V, K = re.compile(VENUES.replace('台', '臺')), re.compile(SKIP)
    n, L = Counter(total=len(data)), []
    for d in data:
        s, e = day(d.get('startDate')), day(d.get('endDate'))
        if not e or e < lo or not s or s > hi: continue
        n['inDate'] += 1
        info = d.get('showInfo') or []
        place = ' '.join(dict.fromkeys(str(x.get('locationName') or '') for x in info[:5])).strip()
        main = bool(V.search((place + ' ' + str(d.get('masterUnit') or '')).replace('台', '臺')))
        n['mainVenue'] += main
        title = re.sub(r'\s+', ' ', str(d.get('title') or '')).strip()
        if K.search(title): n['skipped'] += 1; continue
        if any(same(title, x['title']) for x in have): n['have'] += 1; continue
        if norm(title[:60]) in seen: n['seen'] += 1; continue
        if (int(e[:4]) - int(s[:4])) >= 3: n['permanent'] += 1; continue
        if any(same(title, x['title']) and x['end'] == e for x in L): continue
        L.append({'main': main, 'title': title[:60], 'venue': place[:40], 'start': s, 'end': e,
                  'price': str((info[0].get('price') if info else '') or '')[:40],
                  'url': str(d.get('sourceWebPromote') or '')[:200], 'from': str(d.get('sourceWebName') or '')[:20]})
    L.sort(key=lambda x: (not x['main'], x['venue'], x['end']))
    n['found'] = len(L)
    res.update(stats=dict(n), list=L[:MAX])
    with open(out, 'w', encoding='utf-8') as f:
        f.write('{"madeAt":%s,"stats":%s,"list":[\n' % (json.dumps(res['madeAt']), json.dumps(res['stats'])))
        f.write(',\n'.join(json.dumps(x, ensure_ascii=False) for x in res['list']) + '\n]}\n')
    print(res['stats'])

main(*sys.argv[1:3])
