"""Render one interview from stdin. Commercial figures come only from the local catalog."""
import json
import re
import sys
from datetime import date
from html import escape
from pathlib import Path
from string import Template
from uuid import uuid4
from quadrant import quadrant

ROOT = Path(__file__).resolve().parents[1]


def check(ok, message):
    if not ok:
        raise ValueError(message)


def label(value):
    check(isinstance(value, str) and value.strip(), '缺少有效文本')
    return escape(value.strip())


def interval(a, b):
    if '-' in (a, b):
        return None
    check(a.isdecimal() and b.isdecimal() and 0 < int(a) <= int(b), '知识库区间无效')
    return int(a), int(b)


def catalog(markdown):
    result = {}
    for line in markdown.splitlines():
        if not line.strip().startswith('|'):
            continue
        fields = [v.strip() for v in line.strip().strip('|').split('|')]
        code = fields[0]
        if code == '编号' or code == '---':
            continue
        check(len(fields) == 7 and re.fullmatch('[A-Z0-9][A-Z0-9_-]*', code)
              and code not in result, '知识库编号重复或格式错误')
        _, kind, scope, *numbers = fields
        check(kind in ('单项', '共享'), '知识库类别错误')
        result[code] = kind, label(scope), interval(*numbers[:2]), interval(*numbers[2:])
    return result


def display(pair, money):
    if not pair:
        return '待评估'
    a, b = pair
    return f'¥{a:,} – ¥{b:,}' if money else f'{a}–{b} 工作日'


def render(data, root=ROOT):
    plans = data['agents']
    stages = data['roadmap']
    shared, gaps = data['shared'], data['gaps']
    check(data['rounds'] == 10 and isinstance(plans, list) and len(plans) == 3
          and len({label(p['name']) for p in plans}) == 3, '需要十轮访谈和三个不同建议')
    check(isinstance(stages, list) and len(stages) == 4 and isinstance(gaps, list)
          and isinstance(shared, list) and len(set(shared)) == len(shared), '路线或共享项无效')
    if (root / "data/pricing.json").exists() and "assessment" in data:
        from consulting import render_business
        return render_business(data, root)
    book = catalog((root / 'knowledge-base.md').read_text(encoding='utf8'))
    rows, cards, costs = [], [], []
    seen = set()

    def add(name, code, kind):
        item = book.get(code)
        if item:
            check(item[0] == kind and code not in seen, '重复计费或类别错误')
            seen.add(code)
        scope, days, price = item[1:] if item else ('范围待确认', None, None)
        costs.append((days, price))
        ref = label(code) + ' · ' if item else ''
        rows.append(f'<tr><td>{name}<small>{ref}{scope}</small></td>'
                    f'<td>{display(days, False)}</td><td>{display(price, True)}</td></tr>')

    for index, plan in enumerate(plans, 1):
        name = label(plan['name'])
        add(name, plan['code'], '单项')
        details = ''.join(f'<dt>{title}</dt><dd>{label(plan[key])}</dd>'
                          for key, title in [('flow','工作流程'), ('needs','前提与边界'), ('pilot','试点与验收')])
        cards.append(f'<article><b>优先级 0{index}</b><h3>{name}</h3>'
                     f'<p>{label(plan["reason"])}</p><dl>{details}</dl></article>')
    for code in shared:
        add('共享工作', code, '共享')

    def total(i):
        values = [row[i] for row in costs]
        if gaps or not all(values):
            return '待评估'
        return display(tuple(map(sum, zip(*values))), i)

    route = ''.join(f'<li><b>{title}</b><p>{label(body)}</p></li>'
                    for title, body in zip(['准备','开发','试点','上线'], stages))
    template = Template((root / 'assets/report-template.html').read_text(encoding='utf8'))
    return template.substitute(quadrant=quadrant(data.get('capabilities', {})),
                               company=label(data['company']), today=date.today().isoformat(),
                               summary=label(data['summary']), current=label(data['current']),
                               cards=''.join(cards), rows=''.join(rows), days=total(0),
                               price=total(1), route=route, gaps='；'.join(map(label, gaps)))


if __name__ == '__main__':
    try:
        report = render(json.load(sys.stdin))
        folder = ROOT.parents[1] / 'outputs'
        folder.mkdir(exist_ok=True, mode=0o700)
        path = folder / f'AI转型诊断报告-{date.today()}-{uuid4().hex[:8]}.html'
        with path.open('x', encoding='utf8') as out:
            out.write(report)
        print(path)
    except (ValueError, KeyError, TypeError, OSError) as err:
        sys.exit(f'生成失败，请检查输入和本地知识库：{err}')
