from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import base64, math,sqlite3,sys
folder=Path(__file__).resolve().parent/sys.argv[1]
out=folder/'web'
out.mkdir(exist_ok=True)
ink='#103f40'; muted='#547373'; teal='#007c70'
im=Image.new('RGB',(1680,1656),'#fafbf7')
d=ImageDraw.Draw(im)
def box(x,y,w,h,c,r=0):
    d.rounded_rectangle((2*x,2*y,2*(x+w),2*(y+h)),2*r,c)
def txt(x,y,s,size,c=ink,b=False):
    f=ImageFont.truetype('Avenir Next.ttc' if s.isascii() else ('STHeiti Medium.ttc' if b else 'STHeiti Light.ttc'),size*2,index=(0 if b else 5) if s.isascii() else 0)
    d.text((x*2,y*2),s,font=f,fill=c,anchor='lm',stroke_width=int(b and not s.isascii()),stroke_fill=c)
agents=[]
for a in ['elis','frand']:
    with sqlite3.connect((folder/(a+'-tasks.db')).as_uri()+'?mode=ro',uri=True) as db:
        rows=db.execute("select kind,time(recorded_utc,'+8 hours'),summary,status from tasks where date(recorded_utc,'+8 hours')=? order by recorded_utc",(folder.name,)).fetchall()
    agents.append((a,[r for r in rows if r[0]=='task'],[r for r in rows if r[0]=='step']))
tasks=sum([a[1] for a in agents],[])
steps=sum([a[2] for a in agents],[])
box(0,0,840,208,'#def2eb')
d.ellipse((1190,74,1390,274),'#ffbf68')
for i,col in enumerate(['#afdcd1','#74bcb1','#339487','#13635f']):
    pts=[(x*2,2*(183+max(0,455-x)*.5+19*i-.12*(x-380)+24*math.sin(x/63+i*2)+8*math.cos(x/32+i))) for x in range(340,841)]
    d.polygon(pts+[(1680,540),(680,540)],col)
for x,y in [(544,57),(574,43),(594,66)]:
    d.line([(2*x,2*y),(2*x+13,2*y+7),(2*x+26,2*y-3)],ink,3)
box(0,208,840,620,'#fafbf7')
txt(44,39,'EAS    /    DAILY JOURNAL',14,teal,True)
txt(42,97,'智能体工作日记',43,ink,True)
txt(45,157,folder.name.replace('-','  /  '),21,ink,True)
txt(226,157,'星期'+'一二三四五六日'[__import__('datetime').date.fromisoformat(folder.name).weekday()],17)
box(36,228,768,108,'#ffffff',18)
for i,(label,n) in enumerate(zip(['参与智能体','完成任务','执行步骤','任务成功率'],[len(agents),sum(t[3]=='success' for t in tasks),len(steps),f"{sum(t[3]=='success' for t in tasks)/len(tasks):.0%}"])):
    x=67+i*189
    if i:box(x-31,252,1,60,'#dfebe7')
    txt(x,261,label,16,muted)
    txt(x,301,str(n),34,teal if i==3 else ink,True)
for i,(a,ts,ss) in enumerate(agents):
    y=358+i*207
    box(36,y,768,190,['#e8f4ef','#edf0fb'][i],20)
    pic=Image.open(next(folder.parents[1].glob(a+'-*/avatars/expert.png'))).resize((144,144))
    mask=Image.new('L',pic.size); ImageDraw.Draw(mask).ellipse((0,0,143,143),255)
    im.paste(pic,(120,2*y+44),mask)
    txt(151,y+41,['Elis','Frand'][i],26,ink,True)
    txt(151,y+73,['爱丽丝  ·  教务管理专家','弗兰德  ·  学生学习助理'][i],16,muted)
    txt(592,y+42,ts[0][1],16,muted)
    box(684,y+24,95,35,'#ffffff',18)
    txt(701,y+42,'已完成' if ts[0][3]=='success' else ts[0][3],17,teal,True)
    txt(62,y+121,ts[0][2].replace('4门',' 4 门'),23,ink,True)
    txt(62,y+161,f'{len(ss)} 个步骤   ·   '+'   /   '.join(dict.fromkeys(r[2].replace('启动教务页面 course','启动课程管理页').replace('本地数据 list','查看本地数据列表').replace('本地数据 resolve','解析字段名称') for r in ss)),16,muted)
txt(40,791,'EAS   /   AGENT LOG',14,teal,True)
txt(539,791,'北京时间  ·  最后记录  '+max(r[1] for r in tasks+steps),15,muted)
im.save(out/'journal.png')
