import tempfile, unittest, zipfile
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from wikicore.core import WikiStore, parse_links, tokenize

class WikiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = WikiStore(self.tmp.name)
    def tearDown(self):
        self.tmp.cleanup()

    def test_doc_crud(self):
        d = self.store.add_doc("标题", "内容", folder="学习", tags=["编程"])
        self.assertEqual(self.store.get_doc(d["id"])["title"], "标题")
        self.store.update_doc(d["id"], content="新内容")
        self.assertEqual(self.store.get_doc("标题")["content"], "新内容")
        self.store.delete_doc(d["id"])
        self.assertEqual(self.store.list_docs(), [])

    def test_empty_title_rejected(self):
        with self.assertRaises(ValueError):
            self.store.add_doc("  ")

    def test_persistence_reload(self):
        self.store.add_doc("持久化", "abc")
        again = WikiStore(self.tmp.name)
        self.assertEqual([d["title"] for d in again.list_docs()], ["持久化"])

    def test_folders_and_tags(self):
        self.store.add_doc("A", folder="学习", tags=["编程", "笔记"])
        self.store.add_doc("B", folder="生活", tags=["编程"])
        self.assertEqual(self.store.folders(), ["学习", "生活"])
        self.assertIn(("编程", 2), self.store.tags())
        self.assertEqual(len(self.store.list_docs(tag="编程")), 2)
        self.assertEqual(len(self.store.list_docs(folder="生活")), 1)

    def test_tokenize_chinese_bigram_and_english(self):
        toks = tokenize("Python 数据分析")
        self.assertIn("python", toks); self.assertIn("数据", toks); self.assertIn("分析", toks)

    def test_search_ranking_title_boost(self):
        self.store.add_doc("数据分析入门", "介绍工具")
        self.store.add_doc("随笔", "今天聊聊数据分析数据分析")
        self.store.add_doc("无关", "完全不相关的内容")
        hits = self.store.search("数据分析")
        self.assertEqual(hits[0]["doc"]["title"], "数据分析入门")
        self.assertNotIn("无关", [h["doc"]["title"] for h in hits])

    def test_search_no_result(self):
        self.store.add_doc("A", "hello")
        self.assertEqual(self.store.search("不存在的词组xyz"), [])

    def test_parse_links_and_backlinks(self):
        self.assertEqual(parse_links("见 [[甲]] 和 [[乙]] 再 [[甲]]"), ["甲", "乙"])
        a = self.store.add_doc("甲", "链到 [[乙]]")
        self.store.add_doc("乙", "正文")
        self.assertEqual(self.store.outgoing_links(a["id"]), ["乙"])
        self.assertEqual([d["title"] for d in self.store.backlinks("乙")], ["甲"])

    def test_board_notes_and_links(self):
        b = self.store.add_board("白板")
        n1 = self.store.add_note(b["id"], "想法1", 10, 20)
        n2 = self.store.add_note(b["id"], "想法2", 100, 20, "#b8e6c9")
        self.store.link_notes(b["id"], n1["id"], n2["id"])
        board = self.store.get_board("白板")
        self.assertEqual(len(board["notes"]), 2)
        self.assertEqual(board["links"], [{"from": n1["id"], "to": n2["id"]}])
        self.store.update_note(b["id"], n1["id"], text="改过的想法", x=30)
        self.assertEqual(board["notes"][0]["text"], "改过的想法")
        self.store.delete_note(b["id"], n1["id"])
        self.assertEqual(board["links"], [])  # 连线随便签一起清掉

    def test_link_missing_note_rejected(self):
        b = self.store.add_board("白板")
        n1 = self.store.add_note(b["id"], "x")
        with self.assertRaises(KeyError):
            self.store.link_notes(b["id"], n1["id"], "note_不存在")

    def test_table_filter_and_sort(self):
        t = self.store.add_table("书单", ["书名", "评分"])
        self.store.add_row(t["id"], {"书名": "小王子", "评分": "9"})
        self.store.add_row(t["id"], {"书名": "三体", "评分": "9.5"})
        self.store.add_row(t["id"], {"书名": "闲书", "评分": "5"})
        rows = self.store.query_rows(t["id"], [("评分", ">=", "9")], sort_by="评分", reverse=True)
        self.assertEqual([r["values"]["书名"] for r in rows], ["三体", "小王子"])
        rows = self.store.query_rows(t["id"], [("书名", "contains", "王")])
        self.assertEqual(len(rows), 1)

    def test_table_bad_field_rejected(self):
        t = self.store.add_table("表", ["a"])
        with self.assertRaises(ValueError):
            self.store.query_rows(t["id"], [("不存在", "=", "1")])

    def test_import_export_md_and_zip(self):
        src = Path(self.tmp.name) / "笔记.md"
        src.write_text("# 我的笔记\n正文 [[别处]]", encoding="utf-8")
        d = self.store.import_md(src)
        self.assertEqual(d["title"], "我的笔记")
        out = Path(self.tmp.name) / "out.md"
        self.store.export_md(d["id"], out)
        self.assertIn("正文", out.read_text(encoding="utf-8"))
        board = self.store.add_board("板"); self.store.add_note(board["id"], "便签")
        self.store.add_table("表", ["a"])
        zpath = Path(self.tmp.name) / "backup.zip"
        self.store.export_zip(zpath)
        with zipfile.ZipFile(zpath) as z:
            names = z.namelist()
        self.assertTrue(any(n.endswith(".md") for n in names))
        self.assertIn("boards.json", names); self.assertIn("tables.json", names)
        self.assertIn("manifest.json", names)

if __name__ == "__main__":
    unittest.main()
