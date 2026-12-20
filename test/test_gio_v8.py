import unittest
import json
from pathlib import Path
from services.chucnang import plan
from services.nhu_cau import KINDS

class BasketTests(unittest.TestCase):
    def setUp(self):
        rows=json.loads((Path(__file__).resolve().parents[1]/'database/catalog_bundle.json').read_text(encoding='utf-8'))['products']
        self.items=[dict(p,ma_sp=i,so_luong_ton=50) for i,p in enumerate(rows,1)]

    def test_catalog(self):
        data=plan(self.items,200000,1,'tat-ca')
        self.assertEqual({o['pool'] for o in data['offers']},set(KINDS)-{'tat-ca'})
        for offer in data['offers']:
            self.assertLessEqual(offer['total'],200000)
            self.assertEqual(len(offer['lines']),len({x['id'] for x in offer['lines']}))

    def test_che(self):
        data=plan(self.items,200000,1,'che')
        self.assertFalse(data['fallback'])
        self.assertEqual([o['total'] for o in data['offers']],[54000,85500,105000])

    def test_limited(self):
        data=plan(self.items,20000,1,'che')
        self.assertEqual(data['low'],54000)
        self.assertTrue(data['fallback'])
        self.assertTrue(all(o['pool']!='che' and o['total']<=20000 for o in data['offers']))

    def test_small(self):
        data=plan(self.items[:3],200000,1,'che')
        self.assertTrue(data['fallback'])
        self.assertNotIn('che',data['prices'])
        self.assertEqual(data['missing'][1],['đậu khô','đường'])
        self.assertFalse(plan([],200000,1,'che')['offers'])
