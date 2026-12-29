import unittest
import xml.etree.ElementTree as ET
from highlights import select, render, block, OWNER

class HighlightsTests(unittest.TestCase):
    def item(self, num, title, date, owner='other', author=OWNER):
        return dict(html_url=f'https://github.com/{owner}/project/pull/{num}', title=title, closed_at=date, pull_request={'merged_at':date}, user={'login':author})
    def test_order_and_backport(self):
        rows=[self.item(99,'[2.x] Fix bug','2026-12-29T15:00:00Z'),self.item(98,'Fix bug','2026-12-29T14:00:00Z'),self.item(97,'Latest fix','2026-12-29T16:00:00Z'),self.item(1,'Own project','2026-12-30T00:00:00Z',OWNER),self.item(2,'Other author','2026-12-30T00:00:00Z',author='else')]
        self.assertEqual([r[1][2] for r in select(rows)],['97','98'])
    def test_escape(self):
        r=dict(repo='r',number='1',title='<script> & "hi"',url='https://github.com/other/r/pull/1',merged_at='2026-12-29T00:00:00Z')
        svg=render(r)
        ET.fromstring(svg)
        self.assertNotIn('<script>',svg)
        self.assertNotIn('<script>',block([r])[0])
if __name__=='__main__':unittest.main()
