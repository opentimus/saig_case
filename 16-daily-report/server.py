import json,sqlite3,threading,datetime,uuid,subprocess
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
keys=Path('.keys').read_text().splitlines()
db=sqlite3.connect('journal.db',check_same_thread=False,isolation_level=None)
db.execute('create table if not exists entries(id integer primary key, data text)')
lock=threading.RLock()
def save(d):
 with lock: db.execute('update entries set data=? where id=?',(json.dumps(d,ensure_ascii=False),d['id']))
def read(i):
 return json.loads(db.execute('select data from entries where id=?',(i,)).fetchone()[0])
def run(d):
 try:
  while len(d['lines'])<6:
   n=len(d['lines']); role=n%2
   goal=['以学生身份从生活中的困惑提出一个具体问题','回应学生，举一个贴切的例子并引导思考','紧接老师的回答，提出更深入的疑问或反例','回答追问，给出一个具体可尝试的方法','用第一人称说出自己现在的理解和想尝试的事，作为今日收获','回应学生的感悟，给一个行动建议，最后另起一行写一句简短金句'][n]
   prompt=f'模拟真实师生对话。话题《{d["topic"]}》。你是{["学生","老师"][role]}。{goal}。只输出你这次的发言，口语化，不要角色前缀、格式、问候和旁白，限{[65,110][role]}个汉字内。'
   if n: prompt+='\n对方刚才说：'+d['lines'][-1]
   payload=dict(inputs={},user=d['uid'],query=prompt,response_mode='blocking',conversation_id=d['ids'][role])
   result=subprocess.run(
    ['curl','-fsS','--max-time','240','-H','@-','-H','Content-Type: application/json',
     '--data-binary',json.dumps(payload),'https://dify.timus.chat/v1/chat-messages'],
    input=('Authorization: Bearer '+keys[role]+'\n').encode(),stdout=subprocess.PIPE,check=True)
   reply=json.loads(result.stdout)
   answer=reply['answer'].strip()
   cid=reply['conversation_id']
   if not answer or not cid:raise ValueError()
   d['ids'][role]=cid
   d['lines'].append(answer)
   if n==5:d['state']='done'
   save(d)
 except Exception as ex:
  print(type(ex).__name__,flush=True);d['state']='error';save(d)
def start(topic='',i=0):
 with lock:
  if i:
   d=read(i)
   if d['state']!='error':return i
  else:
   for j,s in db.execute('select id,data from entries'):
    x=json.loads(s)
    if x['state']=='running' and x['topic']==topic:return j
   i=db.execute("insert into entries(data) values('{}')").lastrowid
   d=dict(id=i,topic=topic,date=datetime.date.today().isoformat(),lines=[],ids=['',''],uid=uuid.uuid4().hex)
  d.pop('partial',None);d.update(state='running');save(d)
  threading.Thread(target=run,args=(d,),daemon=True).start()
  return i
class Handler(BaseHTTPRequestHandler):
 def reply(self,o):
  html=isinstance(o,bytes)
  data=o if html else json.dumps(o,ensure_ascii=False).encode()
  self.send_response(200);self.send_header('Content-Type',('text/html' if html else 'application/json')+'; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
 def do_GET(self):
  if self.path=='/':return self.reply(Path('index.html').read_bytes())
  if self.path!='/entries':return self.send_error(404)
  with lock:rows=[json.loads(s) for s, in db.execute('select data from entries order by id desc')]
  self.reply([{k:v for k,v in d.items() if k not in ('uid','ids','partial')} for d in rows])
 def do_POST(self):
  if self.path!='/entries' or self.headers.get('Content-Type')!='application/json' or self.headers.get('Host') not in ['127.0.0.1:8765','localhost:8765']:return self.send_error(403)
  try:
   body=json.loads(self.rfile.read(min(4096,int(self.headers['Content-Length']))))
   topic=body.get('topic','').strip();i=int(body.get('id',0))
   if not i and not 0<len(topic)<=120:raise ValueError()
   self.reply(start(topic,i))
  except Exception:self.send_error(400)
if __name__=='__main__':
 for j, in db.execute('select id from entries').fetchall():
  d=read(j)
  if d['state']=='running':d['state']='error';save(d)
 ThreadingHTTPServer(('127.0.0.1',8765),Handler).serve_forever()
