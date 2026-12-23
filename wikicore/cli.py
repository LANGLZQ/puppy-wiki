"""小狗知识库命令行。无参数开 GUI；--cli 或子命令走 CLI。"""
import argparse, json, sys, tempfile
from pathlib import Path
from .core import WikiStore, VERSION

def _tags(s):
    return [t for t in (s or "").split(",") if t.strip()]

def build_parser():
    p = argparse.ArgumentParser(prog="puppy-wiki", description=f"小狗知识库 v{VERSION}（本地优先，无广告）")
    p.add_argument("--data-dir", help="数据目录（默认 ~/.puppy-wiki）")
    p.add_argument("--cli", action="store_true", help="强制命令行模式")
    sub = p.add_subparsers(dest="cmd")
    a = sub.add_parser("add", help="新建文档"); a.add_argument("title"); a.add_argument("--content", default="")
    a.add_argument("--folder", default=""); a.add_argument("--tags", default="")
    sub.add_parser("list", help="列出文档")
    s = sub.add_parser("show", help="查看文档"); s.add_argument("doc")
    u = sub.add_parser("update", help="修改文档"); u.add_argument("doc")
    u.add_argument("--title"); u.add_argument("--content"); u.add_argument("--folder"); u.add_argument("--tags")
    d = sub.add_parser("delete", help="删除文档"); d.add_argument("doc")
    q = sub.add_parser("search", help="全文搜索"); q.add_argument("query")
    b = sub.add_parser("backlinks", help="查反链"); b.add_argument("doc")
    sub.add_parser("folders", help="列文件夹"); sub.add_parser("tags", help="列标签")
    ba = sub.add_parser("board-add", help="新建白板"); ba.add_argument("name")
    sub.add_parser("board-list", help="列白板")
    bn = sub.add_parser("note-add", help="加便签"); bn.add_argument("board"); bn.add_argument("text")
    bn.add_argument("--x", type=int, default=0); bn.add_argument("--y", type=int, default=0)
    bn.add_argument("--color", default="#ffe9a8")
    bl = sub.add_parser("note-link", help="便签连线"); bl.add_argument("board")
    bl.add_argument("from_id"); bl.add_argument("to_id")
    ta = sub.add_parser("table-add", help="建表"); ta.add_argument("name")
    ta.add_argument("--fields", required=True, help="逗号分隔字段")
    tr = sub.add_parser("row-add", help="加行"); tr.add_argument("table")
    tr.add_argument("--values", required=True, help='JSON，如 {"名称":"苹果","价格":"3"}')
    tq = sub.add_parser("table-query", help="查表"); tq.add_argument("table")
    tq.add_argument("--filter", action="append", default=[], help="字段:操作符:值，可多次")
    tq.add_argument("--sort", default=None); tq.add_argument("--reverse", action="store_true")
    im = sub.add_parser("import-md", help="导入 Markdown"); im.add_argument("path")
    em = sub.add_parser("export-md", help="导出 Markdown"); em.add_argument("doc"); em.add_argument("path")
    ez = sub.add_parser("export-zip", help="导出 zip 备份"); ez.add_argument("path")
    h = sub.add_parser("history", help="查看文档历史版本"); h.add_argument("doc")
    rs = sub.add_parser("restore", help="恢复历史版本"); rs.add_argument("doc"); rs.add_argument("rev", type=int)
    df = sub.add_parser("diff", help="历史版本与当前差异"); df.add_argument("doc"); df.add_argument("rev", type=int)
    sub.add_parser("templates", help="列出文档模板")
    ta2 = sub.add_parser("template-add", help="自建模板（支持 {{title}}/{{date}}/{{time}}/{{datetime}}）")
    ta2.add_argument("name"); ta2.add_argument("--content", required=True)
    ta2.add_argument("--folder", default=""); ta2.add_argument("--tags", default="")
    td = sub.add_parser("template-delete", help="删自建模板"); td.add_argument("name")
    nf = sub.add_parser("new-from-template", help="用模板新建文档")
    nf.add_argument("template"); nf.add_argument("title", nargs="?", default="")
    eh = sub.add_parser("export-html", help="导出静态 HTML 站点"); eh.add_argument("dir")
    sub.add_parser("stats", help="知识库统计"); sub.add_parser("health", help="链接健康检查")
    rt = sub.add_parser("rename-tag", help="全库重命名标签"); rt.add_argument("old"); rt.add_argument("new")
    sub.add_parser("trash", help="列回收站")
    tr2 = sub.add_parser("trash-restore", help="从回收站恢复"); tr2.add_argument("doc")
    tp = sub.add_parser("trash-purge", help="彻底删除回收站一篇（不可恢复）"); tp.add_argument("doc")
    sub.add_parser("trash-empty", help="清空回收站（不可恢复）")
    pn = sub.add_parser("pin", help="置顶文档"); pn.add_argument("doc")
    up = sub.add_parser("unpin", help="取消置顶"); up.add_argument("doc")
    du = sub.add_parser("duplicate", help="复制文档"); du.add_argument("doc"); du.add_argument("--title")
    rc = sub.add_parser("recent", help="最近更新"); rc.add_argument("--limit", type=int, default=10)
    gr = sub.add_parser("graph", help="双链图谱数据"); gr.add_argument("doc", nargs="?")
    gr.add_argument("--depth", type=int, default=1)
    sub.add_parser("demo", help="端到端演示（临时目录，不动真实数据）")
    return p

def run_demo():
    with tempfile.TemporaryDirectory() as tmp:
        store = WikiStore(tmp)
        d1 = store.add_doc("Python 入门", "# Python 入门\nPython 是好学的编程语言，见 [[数据分析]]。", folder="学习", tags=["编程"])
        d2 = store.add_doc("数据分析", "# 数据分析\n用 Python 做数据分析与可视化，回到 [[Python 入门]]。", folder="学习", tags=["编程", "数据"])
        store.add_doc("旅行计划", "去成都吃火锅，逛宽窄巷子。", folder="生活", tags=["旅行"])
        print("文档:", [d["title"] for d in store.list_docs()])
        print("搜索「数据分析」:", [(r["doc"]["title"], r["score"]) for r in store.search("数据分析")])
        print("搜索 python:", [(r["doc"]["title"], r["score"]) for r in store.search("python")])
        print("《Python 入门》反链:", [d["title"] for d in store.backlinks(d1["id"])])
        board = store.add_board("灵感白板")
        n1 = store.add_note(board["id"], "想法A", 10, 10)
        n2 = store.add_note(board["id"], "想法B", 160, 60, "#b8e6c9")
        store.link_notes(board["id"], n1["id"], n2["id"])
        print("白板便签:", [(n["text"], n["x"], n["y"]) for n in board["notes"]], "连线:", board["links"])
        table = store.add_table("书单", ["书名", "评分"])
        store.add_row(table["id"], {"书名": "小王子", "评分": "9"})
        store.add_row(table["id"], {"书名": "三体", "评分": "9.5"})
        store.add_row(table["id"], {"书名": "闲书", "评分": "5"})
        rows = store.query_rows(table["id"], filters=[("评分", ">=", "9")], sort_by="评分", reverse=True)
        print("书单评分>=9 降序:", [r["values"] for r in rows])
        store.update_doc(d1["id"], content="# Python 入门\n改版后的正文，见 [[数据分析]] 和 [[不存在的页面]]。")
        print("历史版本:", [(h["rev"], h["title"]) for h in store.history(d1["id"])])
        print("diff 首行:", store.diff(d1["id"], 1).splitlines()[-1])
        tpl = store.create_from_template("会议纪要", "周会")
        print("模板新建:", tpl["title"], tpl["folder"], tpl["tags"])
        print("搜索操作符 tag:编程 python:", [r["doc"]["title"] for r in store.search("tag:编程 python")])
        print("反链上下文:", [(b["doc"]["title"], b["contexts"]) for b in store.backlinks_detailed("数据分析")])
        print("链接健康断链:", store.link_health()["broken"])
        print("统计:", {k: v for k, v in store.stats().items() if k not in ("tags", "hubs")})
        html_dir = Path(tmp) / "site"
        print("导出 HTML:", store.export_html(html_dir))
        zip_path = Path(tmp) / "backup.zip"
        store.export_zip(zip_path)
        print("导出 zip:", zip_path.name, zip_path.stat().st_size, "字节")
        store.set_pinned(d1["id"]); print("置顶后列表首位:", store.list_docs()[0]["title"])
        print("图谱:", store.graph("Python 入门", 1))
        tmp_doc = store.add_doc("误删测试", "x"); store.delete_doc(tmp_doc["id"])
        print("回收站:", [d["title"] for d in store.list_trash()],
              "恢复:", store.restore_trash(tmp_doc["id"])["title"])
        print("演示完成 ✅")

def main(argv=None):
    args = build_parser().parse_args(argv)
    if not args.cmd and not args.cli:
        from .gui import run_gui
        return run_gui(args.data_dir)
    if args.cmd == "demo":
        run_demo(); return 0
    store = WikiStore(args.data_dir)
    try:
        if args.cmd == "add":
            d = store.add_doc(args.title, args.content, args.folder, _tags(args.tags))
            print(f"已建文档 {d['id']} 《{d['title']}》")
        elif args.cmd == "list":
            for d in store.list_docs():
                print(f"{d['id']}  《{d['title']}》 文件夹={d['folder'] or '-'} 标签={','.join(d['tags']) or '-'} 更新={d['updated']}")
        elif args.cmd == "show":
            d = store.get_doc(args.doc); print(f"《{d['title']}》\n{d['content']}")
        elif args.cmd == "update":
            d = store.update_doc(args.doc, title=args.title, content=args.content,
                                 folder=args.folder,
                                 tags=_tags(args.tags) if args.tags is not None else None)
            print(f"已更新 《{d['title']}》")
        elif args.cmd == "delete":
            print(f"已移入回收站 《{store.delete_doc(args.doc)['title']}》（trash-restore 可恢复）")
        elif args.cmd == "search":
            hits = store.search(args.query)
            print("\n".join(f"{r['score']:.3f}  《{r['doc']['title']}》\n    {r['snippet']}"
                            for r in hits) or "无结果")
        elif args.cmd == "backlinks":
            detailed = store.backlinks_detailed(args.doc)
            print("\n".join(f"《{b['doc']['title']}》" +
                            "".join(f"\n    {c}" for c in b["contexts"])
                            for b in detailed) or "无反链")
        elif args.cmd == "folders":
            print("\n".join(store.folders()) or "（无文件夹）")
        elif args.cmd == "tags":
            print("\n".join(f"{t} x{c}" for t, c in store.tags()) or "（无标签）")
        elif args.cmd == "board-add":
            b = store.add_board(args.name); print(f"已建白板 {b['id']} {b['name']}")
        elif args.cmd == "board-list":
            for b in store.list_boards():
                print(f"{b['id']}  {b['name']} 便签={len(b['notes'])} 连线={len(b['links'])}")
        elif args.cmd == "note-add":
            n = store.add_note(args.board, args.text, args.x, args.y, args.color)
            print(f"已加便签 {n['id']}")
        elif args.cmd == "note-link":
            print("已连线", store.link_notes(args.board, args.from_id, args.to_id))
        elif args.cmd == "table-add":
            t = store.add_table(args.name, args.fields.split(","))
            print(f"已建表 {t['id']} {t['name']} 字段={t['fields']}")
        elif args.cmd == "row-add":
            r = store.add_row(args.table, json.loads(args.values)); print(f"已加行 {r['id']} {r['values']}")
        elif args.cmd == "table-query":
            filters = []
            for f in args.filter:
                field, op, value = f.split(":", 2); filters.append((field, op, value))
            for r in store.query_rows(args.table, filters, args.sort, args.reverse):
                print(r["values"])
        elif args.cmd == "import-md":
            d = store.import_md(args.path); print(f"已导入 《{d['title']}》 {d['id']}")
        elif args.cmd == "export-md":
            print("已导出", store.export_md(args.doc, args.path))
        elif args.cmd == "export-zip":
            print("已导出", store.export_zip(args.path))
        elif args.cmd == "history":
            hist = store.history(args.doc)
            print("\n".join(f"rev{h['rev']}  {h['saved_at']}  《{h['title']}》 {len(h['content'])}字"
                            for h in hist) or "无历史版本（改动后自动留快照）")
        elif args.cmd == "restore":
            d = store.restore(args.doc, args.rev)
            print(f"已恢复《{d['title']}》到 rev{args.rev}（当前状态已另存快照，可再恢复回来）")
        elif args.cmd == "diff":
            print(store.diff(args.doc, args.rev) or "（与当前正文无差异）")
        elif args.cmd == "templates":
            for t in store.list_templates():
                print(f"{t['name']}  [{t['source']}] 文件夹={t['folder'] or '-'} 标签={','.join(t['tags']) or '-'}")
        elif args.cmd == "template-add":
            print("已建模板", store.add_template(args.name, args.content, args.folder, _tags(args.tags)))
        elif args.cmd == "template-delete":
            store.delete_template(args.name); print(f"已删模板 {args.name}")
        elif args.cmd == "new-from-template":
            d = store.create_from_template(args.template, args.title)
            print(f"已用模板《{args.template}》新建 {d['id']} 《{d['title']}》")
        elif args.cmd == "export-html":
            r = store.export_html(args.dir)
            print(f"已导出静态站点：{r['pages']} 页 → {r['index']}")
        elif args.cmd == "stats":
            st = store.stats()
            print(f"文档 {st['docs']} 篇 / {st['chars']} 字 · 文件夹 {st['folders']} · "
                  f"白板 {st['boards']}（便签 {st['notes']}）· 表 {st['tables']}（行 {st['rows']}）")
            print("标签:", " ".join(f"{t}x{c}" for t, c in st["tags"]) or "（无）")
            print(f"断链 {st['broken_links']} · 孤儿文档 {st['orphans']}")
            print("枢纽:", " ".join(f"《{h['title']}》(入{h['incoming']}/出{h['outgoing']})"
                                    for h in st["hubs"]) or "（无）")
        elif args.cmd == "health":
            hl = store.link_health()
            print("断链（指向不存在的文档）:")
            print("\n".join(f"  [[{b['target']}]] ← {', '.join(b['from'])}"
                            for b in hl["broken"]) or "  （无）")
            print("孤儿文档（无任何入链）:", "、".join(hl["orphans"]) or "（无）")
            print("枢纽文档:", " ".join(f"《{h['title']}》(入{h['incoming']}/出{h['outgoing']})"
                                        for h in hl["hubs"]) or "（无）")
        elif args.cmd == "rename-tag":
            print(f"已把标签「{args.old}」改名为「{args.new}」，影响 {store.rename_tag(args.old, args.new)} 篇")
        elif args.cmd == "trash":
            print("\n".join(f"{d['id']}  《{d['title']}》 删除于 {d.get('deleted_at','')}"
                            for d in store.list_trash()) or "回收站为空")
        elif args.cmd == "trash-restore":
            print(f"已恢复 《{store.restore_trash(args.doc)['title']}》")
        elif args.cmd == "trash-purge":
            print(f"已彻底删除 《{store.purge_trash(args.doc)['title']}》")
        elif args.cmd == "trash-empty":
            print(f"已清空回收站 {store.empty_trash()} 篇")
        elif args.cmd in ("pin", "unpin"):
            d = store.set_pinned(args.doc, args.cmd == "pin")
            print(f"{'📌 已置顶' if d['pinned'] else '已取消置顶'} 《{d['title']}》")
        elif args.cmd == "duplicate":
            d = store.duplicate_doc(args.doc, args.title); print(f"已复制 {d['id']} 《{d['title']}》")
        elif args.cmd == "recent":
            for d in store.recent(args.limit):
                print(f"{'📌 ' if d.get('pinned') else ''}《{d['title']}》 更新={d['updated']}")
        elif args.cmd == "graph":
            g = store.graph(args.doc, args.depth)
            print(f"节点 {len(g['nodes'])} 边 {len(g['edges'])}")
            for n in g["nodes"]:
                print(f"  《{n['title']}》 度={n['degree']}{' 📌' if n['pinned'] else ''}")
            for e in g["edges"]:
                print(f"  《{e['from']}》 → 《{e['to']}》")
        else:
            build_parser().print_help()
    except (KeyError, ValueError, OSError, json.JSONDecodeError) as e:
        print(f"错误: {e}", file=sys.stderr); return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
