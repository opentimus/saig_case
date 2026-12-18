import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent / 'skills/ai-diagnosis-report'
sys.path.insert(0, str(ROOT / 'scripts'))
from generate_report import render


class Diagnosis(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((HERE / 'diagnosis-example.json').read_text())
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / 'assets').symlink_to(ROOT / 'assets')
        self.book = self.root / 'knowledge-base.md'
        self.book.write_text(''.join(f'|{code}|单项|测试|2|3|100|500|\n'
                                    for code in ['SEARCH', 'QUOTE', 'FOLLOW'])
                             + '|BASE|共享|测试|1|2|300|600|\n')

    def test_shared_once(self):
        self.data['shared'] = ['BASE']
        page = render(self.data, self.root)
        self.assertIn('7–11 工作日', page)
        self.assertIn('¥600 – ¥2,100', page)
        self.data['shared'].append('BASE')
        with self.assertRaises(ValueError):
            render(self.data, self.root)

    def test_missing_price(self):
        self.book.write_text(self.book.read_text().replace('100|500', '-|-', 1))
        page = render(self.data, self.root)
        self.assertIn('6–9 工作日</td><td>待评估', page)
        self.assertNotIn('¥200 – ¥1,000', page)

    def test_unmatched(self):
        self.data['agents'][0]['code'] = None
        self.assertIn('整体估算</td><td>待评估</td><td>待评估', render(self.data, self.root))

    def test_escaping(self):
        self.data['company'] = '<script>alert(1)</script>'
        self.assertNotIn('<script>', render(self.data, self.root))

    def test_counts(self):
        self.data['rounds'] = 9
        with self.assertRaises(ValueError):
            render(self.data, self.root)
        self.data['rounds'] = 10
        self.data['agents'].pop()
        with self.assertRaises(ValueError):
            render(self.data, self.root)

    def test_invalid_range(self):
        self.book.write_text(self.book.read_text().replace('100|500', '500|100'))
        with self.assertRaises(ValueError):
            render(self.data, self.root)

    def test_zones(self):
        from quadrant import quadrant
        for x, y, zone in [(2,2,'探索起步'),(3.5,2,'基础待转化'),(2,4,'局部突破'),(4,4,'规模推广')]:
            entries = {k:dict(scores=[x if k in 'SDT' else y]*4, note='测试') for k in 'SDTOPV'}
            self.assertIn(f'企业初评：{zone}', quadrant(entries))

    def test_evidence(self):
        from quadrant import quadrant
        entries = self.data['capabilities']
        entries['D']['scores'] = [4,3.5,2.5,3]
        self.assertIn('3.35 / 5', quadrant(entries))
        entries['D']['scores'][0] = None
        self.assertNotIn('<circle', quadrant(entries))
        entries['D']['scores'][0] = 6
        with self.assertRaises(ValueError):
            quadrant(entries)

    def test_business(self):
        data = json.loads((HERE/'auto.json').read_text())
        page = render(data)
        self.assertEqual(page.count('<section>'), 8)
        self.assertEqual(page.count('<circle'), 5)
        for part in ['三项首年预计 45 万元','还差 5 万元','后续每年 6 万元','首年 29 万元']:
            self.assertIn(part,page)
        data['agents'][0]['tasks']['CRM 对接'] = 30
        with self.assertRaises(ValueError):
            render(data)

    def test_service_switch(self):
        import shutil
        shutil.copytree(ROOT/'data', self.root/'data')
        path = self.root/'data/pricing.json'
        path.write_text(json.dumps(dict(json.loads(path.read_text()),chargeFirstYear=False)))
        page = render(json.loads((HERE/'auto.json').read_text()), self.root)
        self.assertIn('三项首年预计 39 万元',page)
        self.assertIn('后续每年 6 万元',page)
