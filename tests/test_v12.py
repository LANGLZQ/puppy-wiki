import tempfile, unittest
from wikicore.core import WikiStore
class V12(unittest.TestCase):
    def setUp(self): self.tmp=tempfile.TemporaryDirectory(); self.s=WikiStore(self.tmp.name)
    def tearDown(self): self.tmp.cleanup()
    def test_trash_restore_purge(self):
        d=self.s.add_doc("甲","正文"); self.s.delete_doc(d["id"])
        self.assertEqual([x["title"] for x in self.s.list_trash()],["甲"])
        self.assertEqual(self.s.list_docs(),[])
        self.s.restore_trash("甲"); self.assertEqual(len(self.s.list_docs()),1)
        self.s.delete_doc(d["id"]); self.s.purge_trash(d["id"]); self.assertEqual(self.s.list_trash(),[])
    def test_empty_trash(self):
        for t in "ab": self.s.delete_doc(self.s.add_doc(t)["id"])
        self.assertEqual(self.s.empty_trash(),2)
    def test_pin_first_and_duplicate(self):
        a=self.s.add_doc("旧"); b=self.s.add_doc("新"); self.s.set_pinned(a["id"])
        self.assertEqual(self.s.list_docs()[0]["title"],"旧")
        c=self.s.duplicate_doc(b["id"]); self.assertEqual(c["title"],"新（副本）"); self.assertNotEqual(c["id"],b["id"])
    def test_graph_local(self):
        self.s.add_doc("A","[[B]]"); self.s.add_doc("B","[[C]]"); self.s.add_doc("C"); self.s.add_doc("孤")
        g=self.s.graph("A",1); self.assertEqual({n["title"] for n in g["nodes"]},{"A","B"})
        g2=self.s.graph(); self.assertEqual(len(g2["nodes"]),4); self.assertEqual(len(g2["edges"]),2)
    def test_old_data_compat(self):
        import json,pathlib
        p=pathlib.Path(self.tmp.name)/"wiki.json"
        p.write_text(json.dumps({"docs":{},"boards":{},"tables":{},"templates":{}}))
        s=WikiStore(self.tmp.name); d=s.add_doc("x"); s.delete_doc(d["id"]); self.assertEqual(len(s.list_trash()),1)
if __name__=="__main__": unittest.main()
