import csv, json, unittest
from pathlib import Path
from unittest.mock import patch
from collections import Counter
import collect

class Tests(unittest.TestCase):
 def test_roster_integrity(self):
    a=collect.load_companies()
    self.assertEqual(len({x['name'] for x in a}),len(a), 'Duplicate company names')
    self.assertEqual(set(x['market'] for x in a),{'CN','US','HK'})
    self.assertEqual({x['name']:x['code'] for x in a if x['name'] in ('迅策','五一视界')},{'迅策':'03317','五一视界':'06651'})
    self.assertTrue(all(x['org_id'] for x in a if x['market']=='CN'))
    self.assertTrue(all(x['cik'].isdigit() and len(x['cik'])==10 for x in a if x['market']=='US'))
 def test_classification(self):
    for title,form,tier in [
      ('2026年中期業績','', '重要'),('签署重大订单','', '重要'),
      ('季度报告','10-Q','重要'),('翌日披露報表','', '例行'),
      ('持股变动申报','4','例行'),('任命董事','', '一般'),
      ('特殊提示','', '一般')]:
      with self.subTest(title=title):
        self.assertEqual(collect.record(dict(market='CN',code='000001',name='测试',sector=''),'2026-12-15',title,
          'https://static.cninfo.com.cn/example.pdf','mock',form)['priority'],tier)
 def test_unsafe_link_rejected(self):
    with self.assertRaises(ValueError):
      collect.record(dict(market='CN',code='000001',name='测试',sector=''),'2026-12-15','公告','javascript:alert(1)','mock')
 def test_runtime_does_not_read_preview_archive(self):
    self.assertEqual(collect.SITE.name,'production')
    self.assertNotEqual(collect.SITE,collect.ROOT/'site')

if __name__=='__main__': unittest.main()
