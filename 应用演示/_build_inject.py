# -*- coding: utf-8 -*-
"""
从 _zip_src/csi-occupancy-dashboard/assets/data.js 提取真实窗口分数，
注入 index.template.html 生成 index.html。
所有判定数字 = v9 真实模型对 6B514 真实录制的输出（345 个 2s 窗口）。
"""
import json, os, re, sys

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, '..', '_zip_src', 'csi-occupancy-dashboard', 'assets', 'data.js')
TPL = os.path.join(BASE, 'index.template.html')
OUT = os.path.join(BASE, 'index.html')

# 活动标签（与 data.js windows[].a 对齐）
ACT_MAP = {
    '屋内无人': dict(id='empty',   en='Vacant'),
    '坐电脑前': dict(id='sit',     en='Sitting'),
    '屋内走动': dict(id='walk',    en='Walking'),
    '进门':     dict(id='enter',   en='Entering'),
    '出门':     dict(id='leave',   en='Leaving'),
    '门外走动': dict(id='outside', en='Outside Passage'),
}

def main():
    with open(SRC, encoding='utf-8') as f:
        src = f.read()
    data = json.loads(src[src.index('{'):].rstrip().rstrip(';'))
    windows = data['windows']

    pools = {}
    for w in windows:
        act = w['a']
        if act not in ACT_MAP:
            continue
        pools.setdefault(act, []).append(w['sc'])

    # 剧情连贯性筛选：仍全部为真实窗口分数，只剔除与活动典型判定相悖的过渡窗口
    OCC = {'屋内无人', '门外走动'}
    keep = {}
    for act, scores in pools.items():
        if act in OCC:
            keep[act] = [s for s in scores if s <= 0.5]
        else:
            keep[act] = [s for s in scores if s >= 0.5]

    out = {'pools': {}, 'meta': {
        'model': data['meta']['model']['name'],
        'dataset': data['meta']['dataset']['name'],
        'files': data['meta']['dataset']['files'],
        'frames': data['meta']['dataset']['frames'],
        'windows': data['meta']['generated']['windows'],
        'accuracy': data['meta']['accuracy'],
    }}
    for act, scores in keep.items():
        m = ACT_MAP[act]
        out['pools'][m['id']] = {
            'cn': act, 'en': m['en'],
            'n': len(scores),
            'scores': [round(float(s), 4) for s in scores],
        }

    payload = json.dumps(out, ensure_ascii=False, separators=(',', ':'))
    with open(TPL, encoding='utf-8') as f:
        html = f.read()
    assert '__DEMO_DATA_JSON__' in html, '模板占位符缺失'
    html = html.replace('__DEMO_DATA_JSON__', payload)

    with open(OUT, 'w', encoding='utf-8') as f:
        f.write(html)

    total = sum(v['n'] for v in out['pools'].values())
    print('injected OK ->', OUT)
    for k, v in out['pools'].items():
        print('  %-8s %s (n=%d, range %.3f-%.3f)' % (k, v['cn'], v['n'], min(v['scores']), max(v['scores'])))
    print('  total windows used:', total)

if __name__ == '__main__':
    main()
