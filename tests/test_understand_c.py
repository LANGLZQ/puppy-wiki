import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from wikicore.understand import scan, outline, concepts, ask, dependencies, reading_route, summarize

class T(unittest.TestCase):
    def setUp(self):
        self.d=tempfile.TemporaryDirectory(); r=Path(self.d.name)
        (r/"README.md").write_text("# 项目\n这是压缩工具项目说明。\n## 功能\n压缩与解压。",encoding="utf-8")
        (r/"main.py").write_text('"""入口"""\nimport helper\nclass App:\n    def run(self):\n        return helper.compress()\n',encoding="utf-8")
        (r/"helper.py").write_text("def compress():\n    return True\n",encoding="utf-8")
        (r/"app.js").write_text("function start(){}\nclass Widget{}\n",encoding="utf-8")
        (r/"bin.dat").write_bytes(b"\x00\x01")
        (r/"__pycache__").mkdir(); (r/"__pycache__"/"x.py").write_text("def hidden(): pass")
        self.s=scan(r)
    def tearDown(self): self.d.cleanup()
    def test_scan_ignores(self):
        paths=[f["path"] for f in self.s["files"]]
        self.assertIn("main.py",paths); self.assertNotIn("bin.dat",paths)
        self.assertFalse(any("__pycache__" in p for p in paths))
    def test_outline_python(self):
        o={x["path"]:x for x in outline(self.s)}
        names=[i["name"] for i in o["main.py"]["items"]]
        self.assertIn("App",names); self.assertIn("run",names); self.assertIn("helper",o["main.py"]["imports"])
    def test_outline_md_js(self):
        o={x["path"]:x for x in outline(self.s)}
        self.assertEqual(o["README.md"]["items"][0]["name"],"项目")
        self.assertIn("start",[i["name"] for i in o["app.js"]["items"]])
    def test_concepts(self):
        cs=concepts(self.s,10); self.assertTrue(cs); self.assertTrue(all("files" in c for c in cs))
    def test_ask_locates(self):
        r=ask(self.s,"compress 在哪定义")
        self.assertTrue(r["hits"]); self.assertTrue(any(h["path"]=="helper.py" for h in r["hits"]))
        self.assertIn(":",f"{r['hits'][0]['path']}:{r['hits'][0]['line']}")
    def test_ask_no_hit_honest(self):
        r=ask(self.s,"火星殖民"); self.assertEqual(r["hits"],[]); self.assertIn("不编造",r["note"])
    def test_deps(self):
        d=dependencies(self.s)
        self.assertTrue(any(e["from"]=="main.py" and e["to"]=="helper.py" for e in d["edges"]))
    def test_route_readme_first(self):
        route=reading_route(self.s); self.assertEqual(route[0]["path"],"README.md")
    def test_summarize(self):
        s=summarize(self.d.name); self.assertGreaterEqual(s["files"],4); self.assertIn("concepts",s)
    def test_missing_path(self):
        with self.assertRaises(ValueError): scan("/nonexistent-xyz")
    def test_syntax_error_outline(self):
        Path(self.d.name,"bad.py").write_text("def broken(:",encoding="utf-8")
        o={x["path"]:x for x in outline(scan(self.d.name))}
        self.assertEqual(o["bad.py"]["items"][0]["kind"],"error")
    def test_ask_context(self):
        r=ask(self.s,"压缩工具")
        self.assertTrue(r["hits"]); self.assertIn("压缩",r["hits"][0]["snippet"])
if __name__=="__main__": unittest.main()
