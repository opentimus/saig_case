"""Project-specific projection of the six enterprise dimensions."""
from html import escape
from decimal import Decimal

NAMES = dict(zip('SDTOPV', '战略力 数据力 技术力 组织力 产品力 价值力'.split()))
ZONES = {
    (False, False): ('探索起步', '先选一个可控流程，确认资料权限和负责人，记录现有耗时。'),
    (True, False): ('基础待转化', '优先验证一线采用率和实际节省工时，再决定是否扩大投入。'),
    (False, True): ('局部突破', '梳理已有成果依赖的数据和接口，补齐基础后再跨部门复制。'),
    (True, True): ('规模推广', '复核收益与风险，在第二个团队验证可复制性。')
}


def quadrant(entries):
    if not isinstance(entries, dict) or entries.keys() - NAMES.keys():
        raise ValueError('六维编号错误')
    scores, rows = {}, []
    for key, name in NAMES.items():
        entry = entries.get(key, {})
        values = entry.get('scores', [None] * 4)
        note = entry.get('note', '')
        if (not isinstance(values, list) or len(values) != 4 or
                any(v is not None and (type(v) not in (int, float) or not 1 <= v <= 5)
                    for v in values) or not isinstance(note, str) or
                (any(v is not None for v in values) and not note.strip())):
            raise ValueError(f'{name}需要四项 1–5 分或 null，以及访谈依据')
        weights = (30, 30, 20, 20) if key == 'D' else (30, 25, 25, 20)
        missing = [key + str(i) for i, v in enumerate(values, 1) if v is None]
        score = '待补证'
        if not missing:
            scores[key] = sum(Decimal(str(v)) * w for v, w in zip(values, weights)) / 100
            score = f'{scores[key]:.2f} / 5'
        detail = escape(note) or '暂无访谈依据'
        if missing:
            detail += ' · 缺 ' + '、'.join(missing)
        rows.append(f'<p><b>{key}　{name}</b><strong>{score}</strong><small>{detail}</small></p>')

    dot = ''
    title, action = '定位待补证', '缺项保留为空，补齐后再确定企业位置。'
    if len(scores) == 6:
        x, y = [sum(scores[k] for k in group) / 3 for group in ('SDT', 'OPV')]
        title, action = ZONES[x >= 3.5, y >= 3.5]
        title += f'　({x:.2f}, {y:.2f})'
        dot = f'<circle cx="{60+100*(x-1)}" cy="{436-100*(y-1)}" r="10" fill="#db5218" stroke="white" stroke-width="3"/>'
    ticks = ''.join(f'<text x="{60+100*i}" y="459">{i+1}</text><text x="40" y="{442-100*i}">{i+1}</text>' for i in range(5))
    return f"""
    <section class="six"><h2>02　企业 AI 能力魔力象限</h2>
    <div class="matrix"><aside>
    <svg viewBox="0 0 490 500" role="img" aria-label="企业初评：{title}" fill="#234560" text-anchor="middle" font-size="17">
    <text x="60" y="21" text-anchor="start">落地成效 ↑</text>
    <path fill="#d9ecfa" d="M60 36h250v150H60z"/><path fill="#bfece1" d="M310 36h150v150H310z"/>
    <path fill="#eef2f6" d="M60 186h250v250H60z"/><path fill="#ffedcf" d="M310 186h150v250H310z"/>
    <path d="M310 36V436M60 186H460" stroke="#47637a" stroke-dasharray="5 4"/>
    <text x="310" y="459">3.5</text><text x="36" y="192">3.5</text>{ticks}
    <g font-weight="600"><text x="185" y="114">局部突破</text><text x="385" y="114">规模推广</text>
    <text x="185" y="315">探索起步</text><text x="385" y="315">基础待转化</text></g>
    <text x="260" y="491">转型基础 →</text>{dot}</svg>
    <strong>{title}</strong><p>{action}</p></aside>
    <aside>{''.join(rows)}</aside></div>
    <small>访谈初评 · 横轴为战略、数据、技术的均值，纵轴为组织、产品、价值的均值。两轴均为 1–5 分，按未舍入值 ≥ 3.5 划入较高区。橙点代表本企业，缺项时不绘点。</small>
    <small>六维子项采用《企业度量体系》各分册权重。双轴与象限为本报告的分析方法。数据力需抽检真实数据，组织力需听取一线反馈。结果仅供讨论，不作成熟度认证。</small></section>"""
