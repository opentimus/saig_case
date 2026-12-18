import base64, datetime, json, sqlite3, sys
from pathlib import Path

root = Path(__file__).resolve().parent
date = datetime.date.fromisoformat(sys.argv[1])
out = root / str(date) / 'web'
out.mkdir(parents=True, exist_ok=True)
agents = []
for name in ['elis','frand']:
    db = Path.home()/'.timus'/f'{name}-timus-expert/tasks.db'
    with sqlite3.connect(db.as_uri()+'?mode=ro', uri=True) as con:
        con.row_factory = sqlite3.Row
        rows = con.execute("""SELECT id,kind,time(recorded_utc,'+8 hours') AS time,summary,status
          FROM tasks WHERE date(recorded_utc,'+8 hours')=? ORDER BY recorded_utc,id""",(str(date),))
        avatar = next(root.parent.glob(name+'-*/avatars/expert.png'))
        agents.append(dict(name=name.title(),image=base64.b64encode(avatar.read_bytes()).decode(),
                           rows=[dict(r) for r in rows]))
html = (root/'template.html').read_text().replace('DATE_VALUE',str(date))
(out/'index.html').write_text(html.replace('DATA_VALUE',json.dumps(agents).replace('<',r'\u003c')))
