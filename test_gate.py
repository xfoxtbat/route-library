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

if __name__=='__main__': unittest.main()
