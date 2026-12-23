"""v1.1.0 新增功能测试：版本历史/模板/静态HTML/链接健康/搜索操作符/标签重命名。"""
import json, tempfile, unittest, zipfile
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from wikicore.core import WikiStore, markdown_to_html, render_template_text, HISTORY_LIMIT

class V11Test(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = WikiStore(self.tmp.name)
    def tearDown(self):
        self.tmp.cleanup()

    # 版本历史
    def test_history_snapshot_and_restore(self):
        d = self.store.add_doc("甲", "第一版")
        self.store.update_doc(d["id"], content="第二版")
        hist = self.store.history(d["id"])
        self.assertEqual(len(hist), 1)
        self.assertEqual(hist[0]["content"], "第一版")
        restored = self.store.restore(d["id"], hist[0]["rev"])
        self.assertEqual(restored["content"], "第一版")
        # 恢复本身留快照，可再恢复回第二版
        contents = [h["content"] for h in self.store.history(d["id"])]
        self.assertIn("第二版", contents)

    def test_no_change_no_snapshot(self):
        d = self.store.add_doc("甲", "正文")
        self.store.update_doc(d["id"], content="正文")
        self.assertEqual(self.store.history(d["id"]), [])

    def test_history_cap_and_bad_rev(self):
        d = self.store.add_doc("甲", "v0")
        for i in range(1, HISTORY_LIMIT + 6):
            self.store.update_doc(d["id"], content=f"v{i}")
        self.assertEqual(len(self.store.history(d["id"])), HISTORY_LIMIT)
        with self.assertRaises(KeyError):
            self.store.restore(d["id"], 9999)

    def test_diff(self):
        d = self.store.add_doc("甲", "旧行\n共同行")
        self.store.update_doc(d["id"], content="新行\n共同行")
        diff = self.store.diff(d["id"], 1)
        self.assertIn("-旧行", diff); self.assertIn("+新行", diff)

    def test_old_data_compat(self):
        # v1.0 旧数据：无 templates 键、文档无 rev/history
        Path(self.tmp.name, "wiki.json").write_text(json.dumps(
            {"docs": {"doc_x": {"id": "doc_x", "title": "旧文档", "content": "旧正文",
                                "folder": "", "tags": [], "created": "2026-01-01 00:00:00",
                                "updated": "2026-01-01 00:00:00"}},
             "boards": {}, "tables": {}}, ensure_ascii=False), encoding="utf-8")
        store = WikiStore(self.tmp.name)
        store.update_doc("doc_x", content="新正文")
        self.assertEqual(store.history("doc_x")[0]["content"], "旧正文")
        self.assertTrue(store.list_templates())

    # 模板
    def test_builtin_template_vars(self):
        d = self.store.create_from_template("会议纪要", "周会")
        self.assertIn("# 周会", d["content"])
        self.assertNotIn("{{", d["content"])
        self.assertEqual(d["folder"], "工作"); self.assertEqual(d["tags"], ["会议"])
        daily = self.store.create_from_template("每日笔记")
        self.assertIn("日记", daily["title"])

    def test_user_template_and_unknown_var_kept(self):
        self.store.add_template("我的模板", "# {{title}} {{unknown}} {{date}}", tags=["x"])
        d = self.store.create_from_template("我的模板", "标题A")
        self.assertIn("{{unknown}}", d["content"])  # 未知变量原样保留，不求值
        self.assertIn("标题A", d["content"])
        self.store.delete_template("我的模板")
        with self.assertRaises(KeyError):
            self.store.create_from_template("我的模板", "x")
        with self.assertRaises(ValueError):
            self.store.add_template("每日笔记", "冒充内置")
        with self.assertRaises(ValueError):
            self.store.delete_template("每日笔记")

    def test_render_template_no_eval(self):
        out = render_template_text("{{title}} {{__import__('os')}}", "T")
        self.assertTrue(out.startswith("T ")); self.assertIn("__import__", out)

    # 静态 HTML
    def test_export_html_links_and_backlinks(self):
        self.store.add_doc("甲", "# 甲\n去 [[乙]] 和 [[不存在]]")
        self.store.add_doc("乙", "乙的正文，**加粗**")
        r = self.store.export_html(Path(self.tmp.name) / "site")
        self.assertEqual(r["pages"], 2)
        site = Path(r["dir"])
        self.assertTrue((site / "index.html").exists())
        a = (site / "甲.html").read_text(encoding="utf-8")
        self.assertIn('href="乙.html"', a)
        self.assertIn('class="broken"', a)
        b = (site / "乙.html").read_text(encoding="utf-8")
        self.assertIn("<strong>加粗</strong>", b)
        self.assertIn("反向链接", b); self.assertIn('href="甲.html"', b)

    def test_export_html_xss_and_traversal(self):
        self.store.add_doc("../../evil", "<script>alert(1)</script> [点我](javascript:alert(1))")
        self.store.add_doc("同名", "一"); self.store.add_doc("同名", "二")
        r = self.store.export_html(Path(self.tmp.name) / "site")
        site = Path(r["dir"])
        files = sorted(p.name for p in site.iterdir())
        self.assertEqual(len(files), 4)  # index + 3 页，重名去重
        for p in site.iterdir():
            self.assertEqual(p.resolve().parent, site.resolve())
            text = p.read_text(encoding="utf-8")
            self.assertNotIn("<script>alert", text)
            self.assertNotIn("javascript:", text)
        evil = [p for p in site.iterdir() if "evil" in p.name][0]
        self.assertIn("&lt;script&gt;", evil.read_text(encoding="utf-8"))

    def test_markdown_subset(self):
        html = markdown_to_html("# 题\n- 一\n- 二\n> 引用\n```\n<x>\n```\n`code` *斜*")
        for frag in ("<h1>题</h1>", "<li>一</li>", "<blockquote>引用</blockquote>",
                     "&lt;x&gt;", "<code>code</code>", "<em>斜</em>"):
            self.assertIn(frag, html)

    # 搜索操作符
    def test_search_operators(self):
        self.store.add_doc("Python 教程", "python 入门教程", folder="学习", tags=["编程"])
        self.store.add_doc("Python 新闻", "python 发布新闻", folder="资讯", tags=["新闻"])
        self.store.add_doc("做饭", "python 蛇肉？不，是做饭", folder="生活", tags=["美食"])
        hits = self.store.search("tag:编程 python")
        self.assertEqual([h["doc"]["title"] for h in hits], ["Python 教程"])
        hits = self.store.search("folder:资讯 python")
        self.assertEqual([h["doc"]["title"] for h in hits], ["Python 新闻"])
        hits = self.store.search("title:教程 python")
        self.assertEqual([h["doc"]["title"] for h in hits], ["Python 教程"])
        hits = self.store.search("python -新闻")
        self.assertNotIn("Python 新闻", [h["doc"]["title"] for h in hits])
        hits = self.store.search("tag:编程")  # 纯筛选
        self.assertEqual([h["doc"]["title"] for h in hits], ["Python 教程"])

    def test_search_phrase_and_snippet(self):
        self.store.add_doc("甲", "第一行\n这里有数据分析的结论\n第三行")
        self.store.add_doc("乙", "数据和 分析 分开写")
        hits = self.store.search('"数据分析"')
        self.assertEqual([h["doc"]["title"] for h in hits], ["甲"])
        self.assertIn("数据分析的结论", hits[0]["snippet"])

    # 反链上下文 / 健康 / 统计 / 标签重命名
    def test_backlinks_detailed_context(self):
        self.store.add_doc("目标", "正文")
        self.store.add_doc("来源", "无关行\n参考 [[目标]] 这一行\n另一行")
        detailed = self.store.backlinks_detailed("目标")
        self.assertEqual(detailed[0]["doc"]["title"], "来源")
        self.assertEqual(detailed[0]["contexts"], ["参考 [[目标]] 这一行"])

    def test_link_health_and_stats(self):
        self.store.add_doc("甲", "链 [[乙]] [[缺页]]", tags=["t"])
        self.store.add_doc("乙", "链 [[甲]]")
        self.store.add_doc("孤儿", "没人链我")
        hl = self.store.link_health()
        self.assertEqual(hl["broken"], [{"target": "缺页", "from": ["甲"]}])
        self.assertIn("孤儿", hl["orphans"])
        self.assertEqual(hl["hubs"][0]["incoming"] + hl["hubs"][0]["outgoing"], 3)
        st = self.store.stats()
        self.assertEqual(st["docs"], 3); self.assertEqual(st["broken_links"], 1)
        self.assertIn(("t", 1), st["tags"])

    def test_rename_tag_merge(self):
        self.store.add_doc("甲", tags=["旧", "新"])
        self.store.add_doc("乙", tags=["旧"])
        self.assertEqual(self.store.rename_tag("旧", "新"), 2)
        self.assertEqual(self.store.get_doc("甲")["tags"], ["新"])  # 合并去重
        self.assertEqual(self.store.rename_tag("不存在", "x"), 0)
        with self.assertRaises(ValueError):
            self.store.rename_tag("", "x")

    # zip 修复：文件夹层级 + 重名不覆盖
    def test_export_zip_folder_and_dedup(self):
        self.store.add_doc("同名", "一", folder="学习/子目录")
        self.store.add_doc("同名", "二", folder="学习/子目录")
        self.store.add_doc("../穿越", "三")
        zpath = Path(self.tmp.name) / "b.zip"
        self.store.export_zip(zpath)
        with zipfile.ZipFile(zpath) as z:
            names = z.namelist()
            manifest = json.loads(z.read("manifest.json"))
        md = [n for n in names if n.endswith(".md")]
        self.assertEqual(len(md), 3)
        self.assertTrue(any(n.startswith("docs/学习/子目录/同名") for n in md))
        self.assertFalse(any(".." in n.split("/") for n in names))
        self.assertEqual(manifest["version"], "1.2.0")
        self.assertIn("templates.json", names)

if __name__ == "__main__":
    unittest.main()
