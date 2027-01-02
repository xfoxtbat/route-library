import copy, unittest
from types import SimpleNamespace
from gate import check, items
from guard import digest

class Decisions(unittest.TestCase):
    def setUp(self):
        previous=SimpleNamespace(mode={'A':'Proxy','B':'DIRECT'},order=['A','B'])
        actual=items(previous,previous,{'B':{'added':['DOMAIN-SUFFIX,example.com'],'removed':['DOMAIN,example.com']}},
                     {'changes':{},'derived':{}})
        self.assertEqual(len(actual),2)  # no first match difference, table still changed
        self.req={'request':digest(actual),'items':actual}
        self.good={'request':digest(actual),'decisions':[{'items':list(actual), 'result':'accept',
                   'evidence':'example.org L1-L2','tests':'domain replay ok','negative':'sibling unaffected',
                   'impact':'synthetic names only'}]}
    def test_complete(self): self.assertTrue(check(self.req,self.good))
    def test_absent(self):
        with self.assertRaises(ValueError):check(self.req,{})
    def test_unchanged(self):self.assertTrue(check({'items':{}},{}))
    def test_conflicts(self):
        ids=list(self.req['items'])
        for bad in [ids[1:],ids+ids,ids+['x'],['x',ids[1]]]:
            review=copy.deepcopy(self.good); review['decisions'][0]['items']=bad
            with self.assertRaises(ValueError):check(self.req,review)
    def test_negative(self):
        for k in ['evidence','negative','impact','tests','result']:
            review=copy.deepcopy(self.good); review['decisions'][0][k]='hold'
            with self.assertRaises(ValueError):check(self.req,review)
    def test_stale(self):
        with self.assertRaises(ValueError):check(dict(self.req,request='new'),self.good)

class RegexInventory(unittest.TestCase):
    def test_netflix_comparison_only(self):
        # SynlenceLab/SynlenceRule 6ac6750 and 2e93449, Netflix.list L56-L59.
        # Each version is a complete inventory. Mixed revisions remain untrusted.
        from guard import load
        from build import comparison
        names = [r'apiproxy-device-prod-nlb-', r'apiproxy-website-nlb-prod-',
                 r'dualstack\.apiproxy-', r'dualstack\.ichnaea-web-']
        def rows(pattern):
            return sorted(r'URL-REGEX,^https?://[^/:]*(^|\.)' + name + pattern +
                          r'\.amazonaws\.com(?::\d+)?(?:/|$)' for name in names)
        old, new = rows('.+'), rows('[^/:]+')
        approved = load('anchors.json')['otherRegex']
        self.assertEqual(approved[0]['Netflix'], digest(old))
        self.assertIn(dict(approved[0], Netflix=digest(new)), approved)
        for sample in (new[:2]+old[2:], new[:-1], new+new[:1], rows('.*')):
            self.assertNotIn(dict(approved[0], Netflix=digest(sorted(sample))), approved)
        for sample in (old, new):
            self.assertEqual(comparison('\n'.join(sample + ['DOMAIN,test.example'])), {'test.example'})

if __name__=='__main__': unittest.main()
