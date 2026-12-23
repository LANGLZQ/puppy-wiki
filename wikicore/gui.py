"""小狗知识库 GUI：三栏（文档列表+搜索 / 编辑 / 标签·反链·白板·表格·统计）。
v1.1：按钮分组（文档/历史/导出）、模板新建、历史恢复、导出 HTML、深浅主题切换。"""
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from .core import WikiStore, parse_links, VERSION

THEMES = {
    "light": {"bg": "#f6f8f7", "panel": "#ffffff", "accent": "#2e9e6b",
              "accent_dark": "#237a52", "text": "#22302a", "muted": "#6b7a72",
              "border": "#d8e2dc", "canvas": "#fffdf2", "danger": "#c0392b"},
    "dark": {"bg": "#17201b", "panel": "#22302a", "accent": "#2e9e6b",
             "accent_dark": "#237a52", "text": "#e4ede7", "muted": "#9db3a7",
             "border": "#3a4a41", "canvas": "#1d2922", "danger": "#e06c5c"},
}
COLORS = THEMES["light"]  # 兼容旧引用

def build_app(root, data_dir=None):
    store = WikiStore(data_dir)
    root.title(f"🐶 小狗知识库 v{VERSION}")
    root.geometry("1140x660")
    state = {"doc_id": None, "theme": "light"}
    themed = []  # (widget, {选项: 主题键})，切换深浅时统一重涂，保证一致

    def reg(widget, **mapping):
        themed.append((widget, mapping))
        return widget

    def apply_theme(name):
        state["theme"] = name
        c = THEMES[name]
        root.configure(bg=c["bg"])
        for w, mapping in themed:
            try:
                w.configure(**{opt: c[key] for opt, key in mapping.items()})
            except tk.TclError:
                pass
        refresh_side()

    status = reg(tk.Label(root, text="就绪", anchor="w"), bg="bg", fg="muted")
    status.pack(side="bottom", fill="x", padx=8, pady=4)
    def say(msg): status.config(text=msg)

    body = reg(tk.Frame(root), bg="bg")
    body.pack(fill="both", expand=True, padx=8, pady=8)

    # 左栏：搜索 + 文档列表
    left = reg(tk.Frame(body, highlightthickness=1), bg="panel", highlightbackground="border")
    left.pack(side="left", fill="y", padx=(0, 8))
    reg(tk.Label(left, text="📚 文档", font=("", 12, "bold")), bg="panel", fg="text").pack(anchor="w", padx=8, pady=6)
    search_var = tk.StringVar()
    reg(tk.Entry(left, textvariable=search_var, width=26), bg="panel", fg="text").pack(padx=8, fill="x")
    reg(tk.Label(left, text="支持 tag: folder: title: -排除 \"短语\"", font=("", 8)),
        bg="panel", fg="muted").pack(anchor="w", padx=8)
    doc_list = reg(tk.Listbox(left, width=28, height=22, selectforeground="white"),
                   bg="panel", fg="text", selectbackground="accent")
    doc_list.pack(padx=8, pady=6, fill="both", expand=True)

    def mk_btn(parent, text, cmd, danger=False):
        b = reg(tk.Button(parent, text=text, command=cmd, fg="white", relief="flat", padx=8),
                bg="danger" if danger else "accent", activebackground="accent_dark")
        b.pack(side="left", padx=3, pady=2)
        return b

    search_btns = reg(tk.Frame(left), bg="panel"); search_btns.pack(fill="x", padx=8, pady=(0, 8))
    mk_btn(search_btns, "🔍 搜索", lambda: refresh_list(search_var.get().strip()))
    mk_btn(search_btns, "↺ 全部", lambda: (search_var.set(""), refresh_list()))
    mk_btn(search_btns, "🌙 深浅", lambda: apply_theme(
        "dark" if state["theme"] == "light" else "light"))

    # 中栏：编辑 + 分组按钮
    mid = reg(tk.Frame(body, highlightthickness=1), bg="panel", highlightbackground="border")
    mid.pack(side="left", fill="both", expand=True, padx=(0, 8))
    title_var = tk.StringVar()
    reg(tk.Entry(mid, textvariable=title_var, font=("", 14, "bold")),
        bg="panel", fg="text").pack(fill="x", padx=8, pady=6)
    meta_var = tk.StringVar()
    reg(tk.Label(mid, textvariable=meta_var), bg="panel", fg="muted").pack(anchor="w", padx=8)
    editor = reg(tk.Text(mid, wrap="word"), bg="panel", fg="text")
    editor.pack(fill="both", expand=True, padx=8, pady=6)
    btn_row = reg(tk.Frame(mid), bg="panel"); btn_row.pack(fill="x", padx=8, pady=(0, 8))
    groups = {}
    for gname in ("文档", "历史", "导出"):
        gf = reg(tk.LabelFrame(btn_row, text=gname), bg="panel", fg="muted")
        gf.pack(side="left", padx=4, fill="y")
        groups[gname] = gf

    # 右栏：标签/反链、白板、表格、统计/健康
    right = reg(tk.Frame(body, highlightthickness=1), bg="panel", highlightbackground="border")
    right.pack(side="left", fill="y")
    tabs = ttk.Notebook(right); tabs.pack(fill="both", expand=True)
    info = reg(tk.Text(tabs, width=32, height=24, wrap="word"), bg="panel", fg="text")
    tabs.add(info, text="标签/反链")
    board_canvas = reg(tk.Canvas(tabs, width=280, height=380), bg="canvas")
    tabs.add(board_canvas, text="白板")
    table_text = reg(tk.Text(tabs, width=32, height=24, wrap="word"), bg="panel", fg="text")
    tabs.add(table_text, text="表格")
    stats_text = reg(tk.Text(tabs, width=32, height=24, wrap="word"), bg="panel", fg="text")
    tabs.add(stats_text, text="统计/健康")

    docs_cache = []
    def refresh_list(query=""):
        doc_list.delete(0, "end"); docs_cache.clear()
        docs = [r["doc"] for r in store.search(query)] if query else store.list_docs()
        for d in docs:
            docs_cache.append(d)
            doc_list.insert("end", f"{'📌 ' if d.get('pinned') else ''}{d['folder'] + '/' if d['folder'] else ''}{d['title']}")
        say(f"共 {len(docs)} 篇文档")

    def refresh_side():
        c = THEMES[state["theme"]]
        info.delete("1.0", "end"); table_text.delete("1.0", "end"); stats_text.delete("1.0", "end")
        info.insert("end", "🏷 标签:\n" + ("\n".join(f"  {t} x{n}" for t, n in store.tags()) or "  （无）"))
        if state["doc_id"]:
            try:
                doc = store.get_doc(state["doc_id"])
            except KeyError:
                doc = None
            if doc:
                info.insert("end", "\n\n🔗 链向:\n" + ("\n".join(
                    "  [[" + t + "]]" for t in parse_links(doc["content"])) or "  （无）"))
                backs = store.backlinks_detailed(doc["id"])
                info.insert("end", "\n\n↩ 反链:\n" + ("\n".join(
                    "  《" + b["doc"]["title"] + "》" +
                    "".join("\n    " + ctx for ctx in b["contexts"])
                    for b in backs) or "  （无）"))
                info.insert("end", f"\n\n🕰 历史版本: {len(store.history(doc['id']))} 版"
                                   f"（当前 rev{doc.get('rev', 1)}）")
        for t in store.list_tables():
            table_text.insert("end", f"🗄 {t['name']}（{' / '.join(t['fields'])}）\n")
            for r in t["rows"][:20]:
                table_text.insert("end", "  " + " | ".join(str(r["values"].get(f, "")) for f in t["fields"]) + "\n")
        st, hl = store.stats(), store.link_health()
        stats_text.insert("end", f"📊 文档 {st['docs']} 篇 / {st['chars']} 字\n"
                                 f"文件夹 {st['folders']} · 白板 {st['boards']}（便签 {st['notes']}）\n"
                                 f"表 {st['tables']}（行 {st['rows']}）\n\n")
        stats_text.insert("end", "🔴 断链:\n" + ("\n".join(
            f"  [[{b['target']}]] ← {', '.join(b['from'])}" for b in hl["broken"]) or "  （无）"))
        stats_text.insert("end", "\n\n🏝 孤儿文档:\n" + ("\n".join(
            "  " + t for t in hl["orphans"]) or "  （无）"))
        stats_text.insert("end", "\n\n⭐ 枢纽:\n" + ("\n".join(
            f"  《{h['title']}》入{h['incoming']}/出{h['outgoing']}" for h in hl["hubs"]) or "  （无）"))
        board_canvas.delete("all")
        boards = store.list_boards()
        if boards:
            board = boards[0]
            pos = {n["id"]: (n["x"], n["y"]) for n in board["notes"]}
            for link in board["links"]:
                if link["from"] in pos and link["to"] in pos:
                    x1, y1 = pos[link["from"]]; x2, y2 = pos[link["to"]]
                    board_canvas.create_line(x1 + 40, y1 + 18, x2 + 40, y2 + 18,
                                             fill=c["muted"], arrow="last")
            for n in board["notes"]:
                board_canvas.create_rectangle(n["x"], n["y"], n["x"] + 80, n["y"] + 36,
                                              fill=n["color"], outline=c["border"])
                board_canvas.create_text(n["x"] + 40, n["y"] + 18,
                                         text=n["text"][:12], fill="#22302a")
        else:
            board_canvas.create_text(140, 40, text="（暂无白板，用 CLI board-add 新建）",
                                     fill=c["muted"])

    def open_doc(doc):
        state["doc_id"] = doc["id"]
        title_var.set(doc["title"])
        meta_var.set(f"文件夹: {doc['folder'] or '-'}  标签: {','.join(doc['tags']) or '-'}"
                     f"  更新: {doc['updated']}  rev{doc.get('rev', 1)}")
        editor.delete("1.0", "end"); editor.insert("1.0", doc["content"])
        refresh_side(); say(f"已打开《{doc['title']}》")

    def on_select(_event=None):
        sel = doc_list.curselection()
        if sel:
            open_doc(docs_cache[sel[0]])
    doc_list.bind("<<ListboxSelect>>", on_select)

    def new_doc():
        doc = store.add_doc("未命名文档", "# 未命名文档\n\n用 [[标题]] 链接其他文档。")
        refresh_list(); open_doc(doc); say("已新建文档")
    def new_from_template():
        names = [t["name"] for t in store.list_templates()]
        name = simpledialog.askstring(
            "模板新建", "可用模板：" + "、".join(names) + "\n输入模板名：", parent=root)
        if not name:
            return
        title = simpledialog.askstring("模板新建", "新文档标题（可空）：", parent=root) or ""
        try:
            doc = store.create_from_template(name.strip(), title.strip())
        except KeyError as e:
            messagebox.showerror("模板不存在", str(e)); return
        refresh_list(); open_doc(doc); say(f"已用模板《{name.strip()}》新建")
    def save_doc():
        if not state["doc_id"]:
            say("先选择或新建一篇文档"); return
        doc = store.update_doc(state["doc_id"], title=title_var.get() or "未命名文档",
                               content=editor.get("1.0", "end-1c"))
        refresh_list(); open_doc(doc); say("已保存 ✅（旧版已留历史快照）")
    def delete_doc():
        if state["doc_id"] and messagebox.askyesno("确认删除", "确定删除这篇文档吗？"):
            store.delete_doc(state["doc_id"]); state["doc_id"] = None
            title_var.set(""); editor.delete("1.0", "end")
            refresh_list(); refresh_side(); say("已删除")
    def show_history():
        if not state["doc_id"]:
            say("先选择一篇文档"); return
        hist = store.history(state["doc_id"])
        if not hist:
            messagebox.showinfo("历史版本", "暂无历史版本（改动保存后自动留快照）"); return
        win = tk.Toplevel(root); win.title("🕰 历史版本（双击恢复）")
        lb = tk.Listbox(win, width=56, height=12); lb.pack(padx=8, pady=8)
        for h in hist:
            lb.insert("end", f"rev{h['rev']}  {h['saved_at']}  《{h['title']}》 {len(h['content'])}字")
        diff_text = tk.Text(win, width=72, height=14, wrap="word"); diff_text.pack(padx=8, pady=4)
        def on_pick(_e=None):
            sel = lb.curselection()
            if sel:
                diff_text.delete("1.0", "end")
                diff_text.insert("1.0", store.diff(state["doc_id"], hist[sel[0]]["rev"])
                                 or "（与当前正文无差异）")
        def on_restore(_e=None):
            sel = lb.curselection()
            if sel and messagebox.askyesno("恢复版本", "恢复到该版本？当前状态会另存快照，可再恢复回来。"):
                doc = store.restore(state["doc_id"], hist[sel[0]]["rev"])
                win.destroy(); refresh_list(); open_doc(doc); say("已恢复历史版本 ✅")
        lb.bind("<<ListboxSelect>>", on_pick)
        lb.bind("<Double-Button-1>", on_restore)
        tk.Button(win, text="恢复选中版本", command=on_restore).pack(pady=6)
    def export_html():
        out = filedialog.askdirectory(title="选择静态 HTML 导出目录", parent=root)
        if not out:
            return
        r = store.export_html(str(Path(out) / "puppy-wiki-site"))
        say(f"已导出 {r['pages']} 页 → {r['index']}")
        messagebox.showinfo("导出完成", f"共 {r['pages']} 页\n入口：{r['index']}")
    def export_zip():
        path = filedialog.asksaveasfilename(title="导出 zip 备份", defaultextension=".zip",
                                            filetypes=[("Zip", "*.zip")], parent=root)
        if path:
            say("已导出备份 " + store.export_zip(path))

    mk_btn(groups["文档"], "➕ 新建", new_doc)
    mk_btn(groups["文档"], "📋 模板", new_from_template)
    mk_btn(groups["文档"], "💾 保存", save_doc)
    mk_btn(groups["文档"], "🗑 删除", delete_doc, danger=True)
    mk_btn(groups["历史"], "🕰 历史/恢复", show_history)
    mk_btn(groups["导出"], "🌐 HTML", export_html)
    mk_btn(groups["导出"], "📦 Zip", export_zip)

    apply_theme("light")
    refresh_list()
    if docs_cache:
        doc_list.selection_set(0); open_doc(docs_cache[0])
    root._puppy_state = state  # 供自检脚本读取主题状态
    return store

def run_gui(data_dir=None):
    root = tk.Tk()
    build_app(root, data_dir)
    root.mainloop()
    return 0
