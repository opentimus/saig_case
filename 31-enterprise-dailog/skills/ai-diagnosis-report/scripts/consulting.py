import json
import math
from datetime import date
from html import escape
from uuid import uuid4


def money(n):
    return f'{n / 10000:g} 万'


def radar(names, levels):
    def point(i, r):
        angle = math.pi*i/3
        return f'{225+r*math.sin(angle):.2f},{151-r*math.cos(angle):.2f}'

    def polygon(radii, style):
        points = ' '.join(point(i, r) for i, r in enumerate(radii))
        return f'<polygon points="{points}" {style}/>'

    svg = '<svg viewBox="0 0 450 302" role="img" aria-label="六维能力雷达图">'
    for r in range(22,111,22):
        svg += polygon([r]*6, 'fill="none" stroke="#cbd8e8"')
    for i, name in enumerate(names):
        x,y = point(i,135).split(',')
        svg += f'<path d="M225 151 L{point(i,110)}" stroke="#cbd8e8"/><text x="{x}" y="{float(y)+5}" text-anchor="middle" font-size="13" fill="#193257">{name}</text>'
    svg += polygon([88]*6, 'fill="none" stroke="#bc893a" stroke-width="2" stroke-dasharray="5 4"')
    if all(levels):
        svg += polygon([22*v for v in levels], 'fill="#2563eb" fill-opacity=".15"')
    for i,v in enumerate(levels):
        if v is None:
            continue
        p = point(i,v*22)
        if levels[i-1]:
            svg += f'<path d="M{point(i-1,levels[i-1]*22)} L{p}" stroke="#2463df" stroke-width="3"/>'
        x,y = p.split(',')
        svg += f'<circle cx="{x}" cy="{y}" r="4" fill="#2463df"/>'
    return svg+'</svg>'


def render_business(d, root):
    def load(key):
        return json.loads((root/'data'/f'{key}.json').read_text(encoding='utf8'))

    rates, tasks, products, axes = map(load,['pricing','customization','products','capabilities'])
    base, day = rates['product'], rates['day']
    annual = base*rates['annualPercent']//100
    first = annual if rates['chargeFirstYear'] else 0
    agents = d['agents']
    if len({a['code'] for a in agents}) != 3 or d['shared']:
        raise ValueError('需要三个不同产品，共用定制请只列在首个使用它的产品下')
    company = escape(d['company'])
    today = date.today().isoformat()
    ref = today.replace('-','')+'-'+uuid4().hex[:6].upper()
    pages = []

    def page(tag,title,body):
        n = len(pages)+1
        pages.append(f'<section><header>弗兰德　 /　 AI 转型咨询 <span>{ref}</span></header><main><b>{tag}</b><h1>{title}</h1>{body}</main><footer>{company}　 ·　 内部参考<span>{n:02}　/　08</span></footer></section>')

    page('BUSINESS REVIEW　 /　 '+today,company+'<br>AI 转型诊断报告',
         '<p>'+escape(d['summary'])+'</p><aside>01　经营摘要　　 02　六维能力<br>03　智能体方案　 04　初步报价</aside>')
    facts = ''.join(f'<div><strong>{escape(v)}</strong>{escape(k)}</div>' for v,k in d.get('facts',[]))
    page('01　 /　经营摘要',escape(d['summary']), f'<div class="stats">{facts}</div><h3>经营现状</h3><p>{escape(d["current"])}</p><p>{escape(d.get("context",""))}</p><aside>{escape(d.get("decision",agents[0]["reason"]))}</aside>')
    levels, rows = [], ''
    for name in axes:
        level, note = d.get('assessment',{}).get(name,[None,'缺少访谈依据'])
        if level is not None and (type(level)!=int or not 1<=level<=5 or not note.strip()):
            raise ValueError('评分需有依据且为 1 至 5 级')
        levels.append(level)
        score = f'{level*20} 分' if level else '待评估'
        rows += f'<tr><td>{name}</td><td>{score}</td><td>{escape(note)}</td></tr>'
    page('02　 /　六维能力','哪些能力需要优先补强？',radar(axes,levels)+
         '<center>●　访谈初评　　 <em>┄　建议目标 80 分</em></center><table>'+rows+'</table><small>每圈 20 分，依次代表起步、基础、发展、成熟、领先。评分为顾问基于访谈的判断，待评估项留空。目标仅作规划参考。</small>')
    lines, bundles, total_days = '', '', 0
    for i,a in enumerate(agents,1):
        if a['code'] not in products or 'tasks' not in a:
            raise ValueError('请核对产品编号及定制任务')
        days, detail = 0, []
        for key,n in a['tasks'].items():
            low,high = tasks[key]
            if type(n)!=int or not low<=n<=high:
                raise ValueError('定制人天超出参考范围 '+key)
            days += n
            detail.append(f'{escape(key)} {n} 人天')
        total_days += days
        price = base+days*day+first
        name = escape(a['name'])
        body = ''.join(f'<h3>{title}</h3><p>{escape(a[key])}</p>' for title,key in [('工作方式','flow'),('上线前要确认','needs'),('怎样判断有效','pilot')])
        page(f'03　 /　智能体方案　　 {i} OF 3',name,f'<h2>{escape(a["reason"])}</h2>'+body+
             f'<aside>拟定范围　{" ＋ ".join(detail) or "标准功能"}<br>基础 {money(base)}　定制 {money(days*day)}　首年维护 {money(first)}<br><b>首年合计　{money(price)}元</b></aside>')
        lines += f'<tr><td>{name}</td><td>{days}</td><td>{money(base)}</td><td>{money(day*days)}</td><td>{money(first)}</td><td>{money(price)}</td></tr>'
        total = (base+first)*i+total_days*day
        bundles += f'<p>采购前 {i} 项　　 首年 {money(total)}元　　 后续每年 {money(i*annual)}元</p>'
    lines += f'<tr><th>合计</th><th>{total_days}</th><th>{money(3*base)}</th><th>{money(total_days*day)}</th><th>{money(3*first)}</th><th>{money(total)}</th></tr>'
    page('04　 /　初步报价清单','三项首年预计 '+money(total)+'元',
         f'<small>人民币元　 /　每项基础产品 {money(base)}元，定制 {day:,} 元一人天</small><table><tr><th>产品</th><th>人天</th><th>基础</th><th>定制</th><th>首年服务</th><th>首年合计</th></tr>{lines}</table><h3>分阶段采购</h3>'+bundles+
         f'<aside>年度服务含{rates["annualScope"]}，每年按基础产品金额的 {rates["annualPercent"]}% 计费。定制开发不计入年费基数。</aside><small>人天为工作量，不等于交付天数。按拟定范围估算，接口、授权和共享开发需复核。模型调用、云资源、第三方许可及税费口径另确认。{"、".join(map(escape,d["gaps"]))}</small>')
    route = ''.join(f'<h3>0{i}　{step}</h3><p>{escape(text)}</p>' for i,(step,text) in enumerate(zip(['建立基线','验证样本','小范围试用','复盘决策'],d['roadmap']),1))
    budget = d.get('budget')
    if budget is not None:
        minimum = base+first
        one = minimum+sum(agents[0]['tasks'].values())*day
        route += f'<aside>按预算上限 {money(budget)}元计算，单项标准版含首年服务 {money(minimum)}元。首选方案含定制 {money(one)}元，'+(f'还差 {money(one-budget)}元。建议先用现有工具验证，再审批增量预算。' if one>budget else '在预算范围内。')+'</aside>'
    page('04　 /　采购与实施建议','下一步如何验证',route)
    css = (root/'assets/business.css').read_text()
    return f'<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{company} · AI 转型诊断报告</title><style>{css}</style><body><button onclick="window.print()">打印 / 保存 PDF</button>'+''.join(pages)+'</body></html>'
