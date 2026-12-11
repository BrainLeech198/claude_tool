"""设置窗：一个窗口 + 左侧分页。

设计说明-0.4.md 第二节定的：入口只有左栏底部那一个「⚙ 设置」，主窗和顶栏都不再
重复。一个窗而不是每域一个窗，是为了以后加设置项不用再加窗口——0.4 之前"凌乱"
的观感，恰恰是入口太多造成的。

五页：模型 / 工作区 / 行为开关 这三页把原来平铺在主窗上的三块搬进来，「外观」
那页挑一套配色（六选一），「关于」那页收版本号、官网链接和手动查启动器新版。

**关窗只是 withdraw，不是 destroy**：模型那页的「测试」是后台线程往队列里灌结果、
主线程取出来回填到那几行卡片上的（见 ui/models.py 的 _drain_results）。窗口一销毁，
卡片没了，回填那一下就会 TclError。收起来不销毁，这一整类"关着窗的时候活还在跑"
的问题就不存在了；重开时刷新一遍，看到的还是最新的。
"""
import tkinter as tk
from tkinter import messagebox

from claude_tool import __version__
from claude_tool import agents, theme
from claude_tool import versions
from claude_tool.agent import agent_path
from claude_tool.config import save_config
from claude_tool.host import EMBED_SUPPORTED, TRAY_SUPPORTED, open_url
from claude_tool.theme import MUTED, OK, PAGE_BG, PANEL_BG, TEXT, WARN, font
from claude_tool.widgets import (
    PaletteCard,
    PillButton,
    PillFlow,
    ScrollArea,
    Tip,
    fit_window,
    note_label,
)


# 分页顺序就是这儿定的，_settings_rail 照着画。
PAGES = ("模型", "命令行", "工作区", "外观", "行为开关", "关于")
# 每个分页由哪个方法建。名字在这儿配一次，_settings_show_page 照着调。
BUILDERS = {
    "模型": "_settings_page_models",
    "命令行": "_settings_page_tools",
    "工作区": "_settings_page_workspaces",
    "外观": "_settings_page_appearance",
    "行为开关": "_settings_page_switches",
    "关于": "_settings_page_about",
}
SETTINGS_W, SETTINGS_H = 640, 560
# 屏幕真放不下时能缩到多小。正文里那些说明文字按 SETTINGS_W 定宽换行，再窄
# 就会被切掉——所以只在小屏上才缩，不把它当成常规下限。
SETTINGS_MIN_W, SETTINGS_MIN_H = 580, 460
# 模型列表滚到多高封顶。原来跟 WORKSPACE_MAX 一起摆在 launcher.py 顶部，工作区
# 那份随列表搬去左栏、改由 NAV_MAX 管（见 ui/nav.py），这份跟着模型区搬到这儿。
MODEL_MAX = 300


class SettingsMixin:

    def open_settings(self, page=None):
        """开设置窗，或者把它从收起状态叫回来。"""
        if self._settings_win is None or not self._settings_win.winfo_exists():
            self._build_settings_window()
        else:
            self._settings_win.deiconify()
            self._settings_win.lift()
        self._settings_sync_plugin_pages()
        self._settings_show_page(page or self._settings_page or PAGES[0])

    def _build_settings_window(self):
        win = tk.Toplevel(self)
        win.title("设置")
        win.configure(bg=PAGE_BG)
        win.protocol("WM_DELETE_WINDOW", self._close_settings)
        # Esc 先沿着来过的页面往回退；退到头才收起窗口（withdraw，不是销毁——
        # 理由见文件开头那段）。这样在「模型」里点进「外观」看一眼，Esc 不会把
        # 整个设置窗一起带走。
        win.bind("<Escape>", lambda _e: self._settings_escape())

        # 底部那排：左边「← 返回」只在有来路时可点，右边「完成」负责真把窗收起。
        # 摆在整个窗口上而不是每页里，翻页时它就一直在、位置也不跳。
        foot = tk.Frame(win, bg=PAGE_BG)
        foot.pack(side="bottom", fill="x", padx=16, pady=(0, 14))
        self._settings_back = PillButton(foot, "← 返回", self._settings_back_step,
                                         bg=PAGE_BG, enabled=False)
        self._settings_back.pack(side="left")
        PillButton(foot, "完成", self._close_settings, primary=True,
                   bg=PAGE_BG).pack(side="right")

        box = tk.Frame(win, bg=PAGE_BG)
        box.pack(fill="both", expand=True)
        rail = self._settings_rail_area = ScrollArea(box, max_height=SETTINGS_H, auto_size=True)
        rail.pack(side="left", fill="y", padx=(16, 0), pady=(16, 0))
        self._settings_rail = rail.inner
        win.bind("<MouseWheel>", lambda e: rail.scroll(-int(e.delta / 120))
                 if rail.contains(e.widget) else None)
        self._settings_body = tk.Frame(box, bg=PAGE_BG)
        self._settings_body.pack(side="left", fill="both", expand=True,
                                 padx=(16, 16), pady=(16, 0))

        self._settings_pages = {}
        self._settings_plugin_pages = {}
        self._settings_page = None
        # 来过的页面，最后一项是"上一页"。这是「← 返回」和 Esc 的来路。
        self._settings_history = []
        self._settings_win = win
        # 先按屏幕工作区收一遍：小屏上 640×560 可能顶到任务栏或被切掉一截。
        _x, _y, width, height = fit_window(
            win, SETTINGS_W, SETTINGS_H, anchor=self,
            min_w=SETTINGS_MIN_W, min_h=SETTINGS_MIN_H, margin=16)
        win.minsize(width, height)
        theme.titlebar(win)

    def _close_settings(self):
        if self._settings_win is not None and self._settings_win.winfo_exists():
            self._settings_win.withdraw()

    def _settings_escape(self):
        """Esc：一页页退回起点，退到头才收起设置窗。"""
        if self._settings_history:
            self._settings_back_step()
            return
        self._close_settings()

    def _settings_back_step(self):
        """回上一页。没有来路就什么都不做（那颗按钮这时是灰的）。"""
        if not self._settings_history:
            return
        self._settings_show_page(self._settings_history.pop(), back=True)

    def _settings_sync_plugin_pages(self):
        win = self._settings_win
        if win is None or not win.winfo_exists():
            return
        host = getattr(self, "plugin_host", None)
        entries = host.settings_pages() if host is not None else ()
        # 标题只是显示文字：重名的注册各有自己的页面、缓存和返回记录。
        pages = {id(entry): entry for entry in entries}
        old = self._settings_plugin_pages
        if list(pages) == list(old):
            return
        self._settings_plugin_pages = pages
        for key in old.keys() - pages.keys():
            frame = self._settings_pages.pop(key, None)
            if frame is not None:
                frame.destroy()

        history = []
        for key in self._settings_history:
            if (key in PAGES or key in pages) and (not history or history[-1] != key):
                history.append(key)
        current = self._settings_page
        if history and history[-1] == current:
            history.pop()
        self._settings_history = history
        if current is not None and current not in PAGES and current not in pages:
            self._settings_page = history.pop() if history else PAGES[0]
            self._settings_show_page(self._settings_page, back=True)
            return
        self._settings_render_rail()
        self._settings_render_foot()

    def _settings_show_page(self, name, back=False):
        """切到某一页，没建过就现建。

        建过的不销毁：模型那页有正在跑的测试，重开一次就把结果丢一次。

        back=True 是「返回」走的路，不再往历史里压一条，否则返回一次反而把
        刚离开的那页又记成来路，来回点就出不去了。
        """
        if name not in PAGES and name not in self._settings_plugin_pages:
            return
        if not back and self._settings_page is not None and self._settings_page != name:
            self._settings_history.append(self._settings_page)
        self._settings_page = name
        for frame in self._settings_pages.values():
            frame.pack_forget()
        frame = self._settings_pages.get(name)
        if frame is not None and name == "命令行":
            # 这页写的是"现在装没装"，缓存的那份一装完就过时，每次进来重查。
            frame.destroy()
            frame = None
        if frame is None:
            frame = tk.Frame(self._settings_body, bg=PAGE_BG)
            self._settings_pages[name] = frame
            if name in BUILDERS:
                getattr(self, BUILDERS[name])(frame)
            else:
                frame = self._settings_build_plugin_page(name, frame)
        if frame is None or self._settings_page != name:
            return
        frame.pack(fill="both", expand=True)
        self._settings_render_rail()
        self._settings_render_foot()

    def _settings_build_plugin_page(self, key, frame):
        title, build = self._settings_plugin_pages[key]
        try:
            build(frame)
        except Exception as exc:                  # noqa: BLE001
            reason = "（{}）".format(type(exc).__name__)
        else:
            if frame.winfo_exists():
                return frame
            reason = ""
        if key not in self._settings_plugin_pages or not self._settings_body.winfo_exists():
            return None
        # 不保留画到一半的控件，也不让插件异常打断设置窗的导航。
        if frame.winfo_exists():
            frame.destroy()
        frame = tk.Frame(self._settings_body, bg=PAGE_BG)
        self._settings_pages[key] = frame
        tk.Label(frame, text="无法打开插件设置「{}」{}。".format(title, reason),
                 bg=PAGE_BG, fg=WARN, font=font(9), anchor="w", justify="left",
                 wraplength=SETTINGS_MIN_W - 200).pack(anchor="w")
        return frame

    def _settings_render_foot(self):
        back = getattr(self, "_settings_back", None)
        if back is not None and back.winfo_exists():
            back.set_enabled(bool(self._settings_history))

    def _settings_render_rail(self):
        """左边那条分页栏。当前那页用强调色，一眼看出人在哪儿。"""
        for child in self._settings_rail.winfo_children():
            child.destroy()
        pages = [(name, name) for name in PAGES]
        labels = set(PAGES)
        for key, (title, _build) in self._settings_plugin_pages.items():
            label, index = title or "插件设置", 2
            while label in labels:
                label = "{} ({})".format(title or "插件设置", index)
                index += 1
            labels.add(label)
            pages.append((key, label))
        rail = self._settings_rail_area
        # 分页按钮统一成一条宽：按最长那个标签量一次，六颗左边缘和右边缘都对齐。
        # 原来是自然宽，六个按钮参差成一把梳子，扫视时先看到的是锯齿而不是页码。
        widest = max((theme.measure(label, 10) for _key, label in pages),
                     default=0) + 26
        for key, label in pages:
            button = PillButton(self._settings_rail, label,
                                lambda n=key: self._settings_show_page(n),
                                primary=(key == self._settings_page), bg=PAGE_BG,
                                width=max(widest, 80))
            button.pack(fill="x", pady=(0, 6))
            button.bind("<FocusIn>", lambda e: rail.see(e.widget), add="+")

    # ── 模型 ──

    def _settings_page_models(self, parent):
        # 还是 _build_section 那套（标题 + 右上那排动作 + 滚动列表），只是换了
        # 挂载的父控件。出来就是 self.model_list，下头的流水线一个字没改。
        #
        # top 那排是 0.5 加的 agent 切换：两个 agent 各有一份预设目录、各写各的
        # settings.json，得先让人说清这页在管哪一个。不选的话默认 claude。
        self.model_list = self._build_section(
            parent, "模型", max_height=MODEL_MAX,
            actions=[("＋ 添加", self._open_model_dialog),
                     ("导入当前", self._import_current),
                     ("导出", self._export_models),
                     ("导入", self._import_models),
                     ("测试", self.test_all_models),
                     ("刷新", self.refresh_models)],
            expand=True, top=self._build_model_agent_bar)
        self.refresh_models()

    def _build_model_agent_bar(self, parent):
        """「模型」页顶上那排：这页现在在给哪个 agent 换模型。

        两个 agent 的模型预设是分开的两摊（claude_settings / codebuddy_settings），
        点哪个就切到哪一摊，切换写的是各自那份 settings.json。
        """
        self._model_agent_bar = tk.Frame(parent, bg=PAGE_BG)
        self._model_agent_bar.pack(fill="x", pady=(0, 6))
        self._render_model_agent_bar()

    def _render_model_agent_bar(self):
        """重画那排按钮：当前那档用强调色（跟设置窗左边分页栏一个路数）。

        按钮交给 PillFlow：三档的名字长短差很多（"CodeBuddy Code 国际版" 最长），
        640 宽下并排正好卡在边界上，第三颗会被右边裁掉半截。窄了就折行，不再裁字。
        """
        for child in self._model_agent_bar.winfo_children():
            child.destroy()
        tk.Label(self._model_agent_bar, text="给哪个换", bg=PAGE_BG, fg=MUTED,
                 font=font(9)).pack(side="left", padx=(0, 8))
        flow = PillFlow(
            self._model_agent_bar,
            [(agents.get(agent_id).label,
              lambda a=agent_id: self._pick_model_agent(a),
              agent_id == self.model_agent) for agent_id in agents.ids()],
            bg=PAGE_BG)
        flow.pack(side="left", fill="x", expand=True)

    def _pick_model_agent(self, agent_id):
        if agent_id == self.model_agent:
            return
        self.model_agent = agent_id
        self._render_model_agent_bar()
        self.refresh_models()

    # ── 命令行 ──

    def _settings_page_tools(self, parent):
        """每个 agent 一张卡：装没装、装在哪、一键装或修。

        状态是现查的（这一页每次显示都重建，见 _settings_show_page），装完回来
        看一眼就知道变没变。
        """
        tk.Label(parent, text="命令行", bg=PAGE_BG, fg=TEXT,
                 font=font(13, True), anchor="w").pack(fill="x")
        note_label(parent,
                   "每个 agent 都得先有自己的命令行，启动器才能替你开会话。"
                   "「安装 / 修复」会走它自己的官方安装路线，跑完这页自己刷新。",
                   SETTINGS_W - 200).pack(fill="x", pady=(4, 12))

        for agent_id in agents.ids():
            profile = agents.get(agent_id)
            found = agent_path(profile)
            card = tk.Frame(parent, bg=PANEL_BG)
            card.pack(fill="x", pady=(0, 8))
            inner = tk.Frame(card, bg=PANEL_BG)
            inner.pack(fill="x", padx=12, pady=10)
            PillButton(inner, "修复" if found else "安装",
                       lambda p=profile: self._open_install_dialog(profile=p),
                       bg=PANEL_BG, primary=not found).pack(side="right",
                                                           padx=(10, 0))
            text = tk.Frame(inner, bg=PANEL_BG)
            text.pack(side="left", fill="x", expand=True)
            tk.Label(text, text=profile.label, bg=PANEL_BG, fg=TEXT,
                     font=font(10, True), anchor="w").pack(fill="x")
            tk.Label(text,
                     text=found or "没找到。装上它才能用这一档开会话。",
                     bg=PANEL_BG, fg=OK if found else WARN, font=font(9),
                     anchor="w", justify="left",
                     wraplength=SETTINGS_W - 300).pack(fill="x", pady=(2, 0))

    def _refresh_tools_page(self):
        """装完回来把「命令行」那页重画一遍。没开着设置窗、或者不在这页就算了。"""
        if self._settings_win is None or not self._settings_win.winfo_exists():
            return
        if self._settings_page == "命令行":
            self._settings_show_page("命令行")

    # ── 工作区 ──

    def _settings_page_workspaces(self, parent):
        # 跟「命令行」「外观」「关于」一样先给页标题：原来这页直接从「AI 托管」
        # 那行开始，跟别的页比像少了一段头，扫视时不知道自己在看什么。
        tk.Label(parent, text="工作区", bg=PAGE_BG, fg=TEXT,
                 font=font(13, True), anchor="w").pack(fill="x")
        note_label(parent,
                   "列表里那些工作区从这儿冒出来：新建文件夹建在默认目录下，"
                   "「重新扫描」也只扫这个目录。",
                   SETTINGS_W - 200).pack(fill="x", pady=(4, 12))
        # AI 托管、默认工作区这两行原来长在主窗「工作区」标题底下（见
        # launcher._build_workspace_rows），整块搬过来。
        self._build_workspace_rows(parent)
        line = tk.Frame(parent, bg=PAGE_BG)
        line.pack(fill="x", pady=(0, 8))
        PillButton(line, "＋ 添加工作区", self._open_add_workspace_picker,
                   bg=PAGE_BG).pack(side="left")
        PillButton(line, "重新扫描", self.rescan, bg=PAGE_BG,
                   ).pack(side="left", padx=(6, 0))
        note_label(parent,
                   "某一本自己的事（改名、搬迁、移除）在右栏「管理」那一排，"
                   "对着选中的那一本做。",
                   SETTINGS_W - 200).pack(fill="x")

    # ── 外观 ──

    def _settings_page_appearance(self, parent):
        tk.Label(parent, text="配色", bg=PAGE_BG, fg=TEXT,
                 font=font(13, True), anchor="w").pack(fill="x")
        tk.Label(parent, text="六套配色，点一张就换。换完立刻生效，下次开窗也记着。",
                 bg=PAGE_BG, fg=MUTED, font=font(9), anchor="w",
                 ).pack(fill="x", pady=(2, 12))
        self._theme_choice = tk.Frame(parent, bg=PAGE_BG)
        self._theme_choice.pack(fill="x")
        self._render_theme_choice()
        note_label(parent,
                   "浅色三套压着饱和度，白天长时间看不刺眼；深色三套把底色压深、"
                   "文字提亮，强调色也各自调过。卡片左边那块示意就是这套配色的样子。",
                   SETTINGS_W - 200).pack(fill="x", pady=(10, 0))

    def _render_theme_choice(self):
        """重画那六张配色卡，当前那套描一圈强调色。

        卡片不缓存、整排重建：换主题之后卡片的边框和文字得跟着新配色走，
        而色卡里面的示意块又必须保持各自那套的颜色，重建最简单也最不会错。
        """
        frame = getattr(self, "_theme_choice", None)
        if frame is None or not frame.winfo_exists():
            return
        for child in frame.winfo_children():
            child.destroy()
        now = theme.current()
        for index, (name, info) in enumerate(theme.PALETTE_INFO.items()):
            card = PaletteCard(
                frame, name, theme.PALETTES[name], info["label"], info["dark"],
                name == now, lambda n=name: self.apply_theme(n))
            card.grid(row=index // 2, column=index % 2,
                      sticky="w", padx=(0, 12), pady=(0, 10))

    # ── 行为开关 ──

    def _settings_page_switches(self, parent):
        # 页标题跟别的页对齐（见「工作区」页那段说明）。
        tk.Label(parent, text="行为开关", bg=PAGE_BG, fg=TEXT,
                 font=font(13, True), anchor="w").pack(fill="x")
        note_label(parent,
                   "这几个只影响之后新开的会话；已经在跑的那些不会被动。",
                   SETTINGS_W - 200).pack(fill="x", pady=(4, 12))
        # 名字还叫 switches：窗口下限和探针（_probe_size_state 量它的自然宽度、
        # _probe_footer_align 数里面那几个勾）都按这个名字找。
        self.switches = switches = tk.Frame(parent, bg=PAGE_BG)
        switches.pack(fill="x", pady=(0, 0))

        # 括号里写的是各自的真名：内嵌那条走的是 conhost（不是默认的 Windows
        # Terminal，字形回退差些），另一条挂的是 Claude Code 的 Stop hook。
        # 熟练用户要的是这几个词，好去翻文档、翻配置文件；只写大白话他就得猜。
        #
        # 行按功能分：怎么开终端、挂不挂 Stop hook、查不查新版。每行都从
        # 第 0 列起头，几个勾的左边缘对齐。现在「自动查启动器新版」也有了单独
        # 的勾（0.4 到 1.0.1 是无条件查）——默认开着，关掉之后手动查还在。
        #
        # 内嵌那个勾只在 Windows 上摆，摆上了它独占第 0 行。别的平台上这行是空
        # 的，于是下面那几行就落到第 0、1 行——行号得跟着挪，不然中间空出一行。
        base = 1 if EMBED_SUPPORTED else 0
        rows = []
        if EMBED_SUPPORTED:
            rows.append((self.embed_var,
                         "内嵌终端 conhost（不勾就在新窗口里开）",
                         self._on_embed_toggle, 0, 0))
        rows += [
            (self.auto_continue_var, "自动继续 Stop hook（替用户拍板）",
             self._on_auto_continue_toggle, base, 0),
            (self.auto_version_var, "自动查 claude 新版（联网）",
             self._on_version_check_toggle, base + 1, 0),
            (self.auto_self_check_var, "自动查启动器新版（联网）",
             self._on_self_check_toggle, base + 2, 0),
        ]
        if TRAY_SUPPORTED:
            # 托盘只在 Windows 上有。摆在这一排最后：它是"关窗之后"的行为，
            # 跟前面几个"开会话时怎么着"不是一类，但都算偏好，归这一页。
            rows.append((self.close_to_tray_var, "关闭窗口时收进系统托盘",
                         self._on_close_to_tray_toggle, base + 3, 0))
        for var, text, command, row, col in rows:
            tk.Checkbutton(switches, text=text, variable=var, command=command,
                           bg=PAGE_BG, fg=TEXT, font=font(10),
                           activebackground=PAGE_BG, selectcolor=PANEL_BG,
                           highlightthickness=0, bd=0,
                           ).grid(row=row, column=col, sticky="w",
                                  padx=(0, 18), pady=(0, 6))

        # 上面那行括号里说的是"勾上会怎么样"，可 conhost、Stop hook 这两个词本身
        # 还是黑话。一行注解把词解释掉，术语照留——熟手认词，新手读注解。
        #
        # conhost 那句只在 Windows 上留着：别处没有那个勾，解释了也无处可指。
        note = "Stop hook 是 claude 干完活停下来时触发的动作。"
        if EMBED_SUPPORTED:
            note = "conhost 是 Claude Code 自带的终端窗口；" + note
        note_label(parent, note, SETTINGS_W - 200).pack(fill="x", pady=(10, 0))
        tail = "这几个勾记的是偏好，不会动已经在跑的那些会话。"
        if TRAY_SUPPORTED:
            tail += "收进托盘只是把窗口藏起来，会话照跑；真要退出走托盘右键菜单。"
        note_label(parent, tail, SETTINGS_W - 200).pack(fill="x", pady=(6, 0))

    def _on_close_to_tray_toggle(self):
        self.config_data["close_to_tray"] = self.close_to_tray_var.get()
        save_config(self.config_data)
        if self.close_to_tray_var.get():
            self.feedback_var.set(
                "开着了：点窗口的 X 会收进托盘，会话照跑；退出走托盘右键菜单。")
        else:
            self.feedback_var.set("关掉了：点窗口的 X 会直接退出启动器。")

    # ── 关于 ──

    def _settings_page_about(self, parent):
        """这一版叫什么、官网在哪儿、想立刻问一次新版按哪儿。

        手动查那颗按钮走的是 update 那边的 `_start_self_check(manual=True)`。
        它不受「自动查启动器新版」那个勾影响——自动查关了，这里照样能查。
        """
        tk.Label(parent, text="Claude 启动器", bg=PAGE_BG, fg=TEXT,
                 font=font(13, True), anchor="w").pack(fill="x")
        tk.Label(parent, text="版本 {}".format(__version__), bg=PAGE_BG,
                 fg=MUTED, font=font(10), anchor="w").pack(fill="x", pady=(2, 14))

        row = tk.Frame(parent, bg=PAGE_BG)
        row.pack(fill="x")
        PillButton(row, "打开官网", self._open_launcher_site, bg=PAGE_BG,
                   ).pack(side="left")
        check = PillButton(row, "查启动器新版", self._check_launcher_update,
                           primary=True, bg=PAGE_BG)
        check.pack(side="left", padx=(6, 0))
        Tip(check, "现在就去官网问一次有没有新版")
        # 地址换成独占一行：跟两颗按钮挤在同一行时，640 宽下它被裁成
        # "https://brainleech198.github.io/clau"，后半截没了（想手抄的人反而抄不到
        # 全的）。单独一行给它整幅宽度，还放不下就折行。
        tk.Label(parent, text=versions.SITE, bg=PAGE_BG, fg=MUTED, font=font(9),
                 anchor="w", justify="left",
                 wraplength=SETTINGS_W - 200).pack(fill="x", pady=(8, 0))

        # 查的结果落在这一行上（update._say_self_check 往这儿写）。只看主窗底栏
        # 那条反馈是不够的——设置窗是独立的 Toplevel，常常正盖在主窗上面。
        tk.Label(parent, textvariable=self.self_check_note_var, bg=PAGE_BG,
                 fg=TEXT, font=font(9), anchor="w", justify="left",
                 wraplength=SETTINGS_W - 200).pack(fill="x", pady=(14, 0))

        note_label(parent,
                   "启动器每次开都会自己去官网看一眼，落后了才在顶栏提一句；"
                   "这颗按钮只是「我现在就想问一次」。",
                   SETTINGS_W - 200).pack(fill="x", pady=(10, 0))

    def _open_launcher_site(self):
        try:
            open_url(versions.SITE)
        except OSError as error:
            messagebox.showerror("打不开", "拉不起浏览器：\n{}".format(error))
            return
        self.feedback_var.set("已在浏览器里打开官网：{}".format(versions.SITE))

    def _check_launcher_update(self):
        """手动查一次启动器自己有没有新版。

        先去上一句「正在问…」：这一问要联网，快也要一两秒，中间不给个回音，
        用户会以为按钮没反应、再点第二下。
        """
        self.self_check_note_var.set("正在问官网，稍等一下……")
        self._start_self_check(manual=True)
