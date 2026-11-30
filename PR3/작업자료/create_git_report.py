"""Generate a transparent, local Git-log summary (not the course audit.py report)."""
from collections import Counter
from datetime import date, timedelta
from html import escape
from pathlib import Path
import json
import subprocess

root = Path(__file__).resolve().parents[2]
dates = subprocess.check_output(
    ['git', 'log', '--date=short', '--format=%ad'], cwd=root, text=True,
    encoding='utf-8').splitlines()
counts = Counter(d for d in dates if d)
first, last = date.fromisoformat(min(counts)), date.fromisoformat(max(counts))
daily = [{'date': str(first + timedelta(days=i)),
          'count': counts[str(first + timedelta(days=i))]}
         for i in range((last - first).days + 1)]
stats = {'first': str(first), 'last': str(last), 'days': len(daily),
         'total': sum(counts.values()), 'active_days': len(counts), 'daily': daily}
(Path(__file__).resolve().parent / 'git_stats_data.json').write_text(
    json.dumps(stats, ensure_ascii=False, indent=2), encoding='utf-8')
bars = ''.join(f'<div class="column" title="{d["date"]}: {d["count"]}회">'
               f'<span class="num">{d["count"] if d["count"] else ""}</span>'
               f'<div class="bar" style="height:{max(2, d["count"] * 24)}px"></div>'
               f'<small>{d["date"][5:]}</small></div>' for d in daily)
html = f'''<!doctype html><html lang="ko"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RE:PLAY Git 기록 통계</title><style>
body{{margin:0;font-family:Malgun Gothic,sans-serif;background:#101e38;color:#f3f7fc}}
main{{max-width:1120px;margin:45px auto;padding:0 28px}}h1{{margin-bottom:10px}}
.note{{color:#c4d7e6;line-height:1.6}}.cards{{display:flex;gap:16px;margin:35px 0}}
.card{{background:#1a2d4c;border-radius:14px;padding:20px;flex:1}}
.card small{{color:#b8c9d9}}.value{{font-size:30px;font-weight:bold;margin-top:10px}}
.chart{{background:#1a2d4c;border-radius:14px;padding:22px;overflow-x:auto}}
.bars{{display:flex;align-items:flex-end;gap:6px;height:245px;min-width:900px;border-bottom:1px solid #698298}}
.column{{width:27px;text-align:center;display:flex;flex-direction:column;align-items:center;justify-content:end}}
.bar{{width:19px;background:#77dde6;border-radius:3px 3px 0 0}}.num{{font-size:11px;color:#c4d7e6}}
.column small{{font-size:9px;writing-mode:vertical-rl;color:#bdcddd;margin:7px 0}}
.foot{{color:#b8c9d9;font-size:13px;line-height:1.7}}</style><main>
<h1>RE:PLAY · Git 기록 통계</h1><p class="note">현재 체크아웃된 브랜치의 Git 로그를 직접 집계한 참고용 보고서입니다.<br>
수업에서 지정한 audit.py로 생성한 보고서는 아닙니다.</p>
<section class="cards"><div class="card"><small>첫 커밋일</small><div class="value">{escape(str(first))}</div></div>
<div class="card"><small>기간 · 첫날과 마지막 날 포함</small><div class="value">{len(daily)}일</div></div>
<div class="card"><small>총 커밋</small><div class="value">{sum(counts.values())}회</div></div>
<div class="card"><small>커밋이 있는 날</small><div class="value">{len(counts)}일</div></div></section>
<section class="chart"><h2>일별 커밋 수</h2><div class="bars">{bars}</div></section>
<p class="foot">집계 범위: 현재 HEAD에서 접근 가능한 커밋 · 날짜: 각 커밋의 기록된 현지 날짜 · 마지막 커밋: {last}<br>
생성 명령: git log --date=short --format=%ad · 미커밋 변경사항은 커밋 수에 포함되지 않습니다.</p></main></html>'''
(Path(__file__).resolve().parent / 'git-log-report.html').write_text(html, encoding='utf-8')
print(f'{sum(counts.values())} commits / {len(daily)} inclusive days')
