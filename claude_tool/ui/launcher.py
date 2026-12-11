"""主窗口。

左导航（工作区）加右详情（选中那本的动作），顶栏只留"需要立刻知道"的更新胶囊，
底下一条状态行——这是骨架：窗口怎么起、两栏的装配顺序、以及不属于任何一域的那
几个小方法。模型区、工作区区、那排开关都收进了设置窗（见 ui/settings.py）。

各个域按 mixin 拆在 ui/ 底下（见 设计说明-0.4.md 第三节）：
  nav.py         左栏导航：工作区列表、筛选、选中态
  detail.py      右栏详情：选中那本的模型、路径、日常与管理动作
  settings.py    设置窗：模型 / 工作区 / 行为开关 / 关于
  dialogs.py     加模型、加工作区、点工作区那次询问
  update.py      顶栏版本检查 + 启动器自更新
  models.py      模型列表、测试、换模型那条流水线
  workspaces.py  工作区列表、搬迁改名、默认目录
  sessions.py    开出去的会话、「正在跑」、交接文档
  terminal.py    内嵌终端（只在 Windows 上有）
它们跟主窗口共享 config_data / feedback_var 那些状态，全部留在本文件的 __init__ 里。
"""
import os
import queue
import tkinter as tk
from tkinter import messagebox, ttk

from claude_tool.paths import (
    CONFIG_FILE,
    ICON_FILE,
    PRESET_DIR,
    TOOL_DIR,
)
from claude_tool.theme import (
    ALERT_BG,
    BORDER,
    MUTED,
    PAGE_BG,
    PAGE_GUTTER,
    PANEL_BG,
    SIDE_GAP,
    TEXT,
    WARN,
    font,
)
from claude_tool.presets import migrate_presets
from claude_tool.config import (
    default_config,
    load_config,
    merge_scanned,
    save_config,
)
from claude_tool import agents, theme, upgrading
from claude_tool.agent import agent_path
from claude_tool.host import (
    EMBED_SUPPORTED,
    open_path,
    place_window,
    window_rect,
    work_area,
)
from claude_tool.geometry import fit_rect
from claude_tool.startup import LAUNCHER_TITLE, reset_window_requested
from claude_tool.widgets import (
    PillButton,
    PillFlow,
    ScrollArea,
    Tip,
    frame_insets,
    make_entry,
    section_title,
)

from claude_tool.ui.detail import DETAIL_MIN_WIDTH, DetailMixin
from claude_tool.ui.dialogs import LauncherDialogs
from claude_tool.ui.models import ModelsMixin
from claude_tool.ui.nav import NAV_WIDTH, NavMixin
from claude_tool.ui.plugins import PluginsMixin
from claude_tool.ui.session_center import SessionCenterMixin
from claude_tool.ui.sessions import SessionsMixin
from claude_tool.ui.settings import SettingsMixin
from claude_tool.ui.terminal import TerminalMixin
from claude_tool.ui.tray import TrayMixin
from claude_tool.ui.update import UpdateMixin
from claude_tool.ui.workspaces import WorkspacesMixin


# 内嵌终端那一栏的宽度。它从右边长出来，窗口跟着变宽，左导航不动。
TERMINAL_MIN_WIDTH = 900
# 左导航和右详情之间那道缝。**页面四条边那个统一空档是 theme.PAGE_GUTTER**，
# 别拿这个去当页面边距（0.4 收尾前就是这么用的，结果正文比顶栏凸出去 6 像素）。
# 左栏和终端栏之间那个 SIDE_GAP 也在 theme.py——内嵌终端和会话启动那两处也要
# 用它，搁这儿它们 import 不到。
PAGE_PAD = 16

# 窗口下限按内容的自然尺寸算（见 _apply_min_size），这两条是它的兜底和冗余。
# 冗余别省：字体在不同机器上宽窄有出入，贴着内容算迟早还会切掉一两个字。
# 48 而不是 32：状态行那行初始提示比正文还宽一点，它按设计不进下限计算
# （会随反馈消息变长变短），这点余量留给它。
MIN_MARGIN = 48
MIN_HEIGHT_FLOOR = 660
# 关窗时留给内嵌会话收尾的时间（毫秒）。过了这个点还赖着，销毁父窗口自然会
# 把它连窗口带进程一起带走。
CLOSE_GRACE_MS = 800

def default_window_size(screen_w, screen_h):
    """没存过尺寸时窗口开多大：写死 964x950。

    中间试过一版按屏幕比例算（宽 0.36、高 0.72，两头卡区间），理由是免得在
    768 高的笔记本上顶到屏幕外。但那版让"多大合适"变成了跟屏幕有关的事——
    同一份界面在不同机器上开出来不一样大，而这里其实就那么两块列表，该由里
    面的内容定。所以退回写死。

    宽度跟 _apply_min_size 的下限对齐（964）：0.5 加了 agent 切换按钮后
    DETAIL_MIN_WIDTH 从 460 涨到 620，下限跟着涨到 964。默认还留在 900 的话
    开窗就被 minsize 顶上去，"默认"这个数就名存实亡了。

    screen_w/screen_h 还是要的：屏幕本身就比 964x950 小的，按屏幕收一下，不
    然会有一截落在屏幕外够不着。位置那边另有 place_window 管。
    """
    return min(964, screen_w - 20), min(950, screen_h - 100)


class Launcher(NavMixin, DetailMixin, SettingsMixin, UpdateMixin, ModelsMixin,
               WorkspacesMixin, SessionsMixin, SessionCenterMixin, TerminalMixin,
               TrayMixin, PluginsMixin, LauncherDialogs, tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(LAUNCHER_TITLE)
        self.geometry("{}x{}".format(*default_window_size(
            self.winfo_screenwidth(), self.winfo_screenheight())))
        self.configure(bg=PAGE_BG)
        # 图得挂在 self 上留个引用：PhotoImage 只被局部变量拿着的话，__init__ 一
        # 返回就被回收，标题栏和任务栏那个图标会默默变回 Tk 自带的。
        # master 必须显式写 self：不写的话这张图会挂到 tkinter 的"默认根窗口"上，
        # 进程里要是先建过别的 Tk（探针就是这么干的），两个解释器对不上，
        # iconphoto 会当场报 "not a photo image"。
        self.icon = tk.PhotoImage(master=self, file=ICON_FILE)
        # default=True：以后新开的 Toplevel（那几个对话框）跟着一起用这个图。
        self.iconphoto(True, self.icon)

        self.active_name = None
        # 设置窗「模型」页现在在管哪个 agent 的预设（claude / codebuddy）。那页
        # 顶上有排切换按钮改它（见 ui/settings.py）；默认 claude。
        self.model_agent = agents.DEFAULT_AGENT
        self.embedded = None      # 当前塞在窗口里的那个 conhost
        self._pending = None      # 正在等窗口冒出来的那次启动
        self._placing = False
        self._width_before_embed = None
        self.ws_filter = tk.StringVar()   # 工作区筛选框
        self.ws_view = []                 # 当前真正显示出来的工作区，快捷键按它算序号
        # 左栏当前选中那一本（记路径不记名字：改名不影响选中）。真值在 config_data
        # 里，这儿只是它的一份界面侧副本；对不上的时候由 nav._sync_selection 兜。
        self.selected_path = None
        # 「模型」那一区 0.4 起搬进了设置窗（见 ui/settings.py），窗口没开过时这个
        # 列表还不存在。凡是用它的地方都得先认 None（refresh_models 头一行就是）。
        self.model_list = None
        # 「默认工作区」那一行的路径标签也是懒建的——它跟着设置窗的「工作区」页
        # 一块儿出来（ui/workspaces.py 的 refresh_workplace_label 拿它）。设置窗没
        # 开过时它是 None，那儿得先认一句。以前是裸引用，0.4 把这一行搬进设置窗
        # 之后就忘了：没开过设置窗时点「新建工作区文件夹」的创建，会当场抛
        # AttributeError，卡在保存之后、刷新列表之前——工作区落盘了但列表不刷新。
        self.workplace_var = None
        # 设置窗只有一个，开过一次就留着（关是 withdraw 不是 destroy，见
        # ui/settings.py 的说明）。这三个格子在 _build_settings_window 里填。
        self._settings_win = None
        self._settings_pages = {}
        self._settings_page = None
        # 系统托盘。建不起来（非 Windows、explorer 没起）就是 None，关窗照旧
        # 直接退。菜单每弹一次现算，_tray_actions 记那一轮里 cmd 对应的东西。
        self._tray = None
        self._tray_actions = {}
        # 收进托盘时跟着一起藏起来的附属窗（设置 / 插件 / 会话中心），叫回来
        # 时原样放出去。见 ui/tray.py 的 _tray_child_windows。
        self._tray_hidden = []
        self._tray_state = "normal"   # 收起来之前是普通还是最大化
        self.model_rows = {}              # 名称 -> 卡片，测试结果要回填到上面
        self._testing = False
        self._results = queue.Queue()
        self._handoff_proc = None         # 正在写交接文档的那个 claude
        self._handoff_ctx = None          # (工作区, 目标文件, 写之前的 mtime)
        self._handoff_log = None
        # 这个启动器开出去、还开着的 claude：[{name, path, proc, hwnd}]
        self.running = []
        self._running_shown = False       # 「正在跑」那块现在摆没摆出来
        # 换模型时那条流水线：关旧的 → 用新模型接着重开，一个接一个。队列就是
        # "还没轮到的"，从头取，所以 _task_total 是当初选了几个、_task_queue 是
        # 还剩几个，第几个 = 总数 - 剩的 + 1。
        self._task_queue = []
        self._task_total = 0
        self._task_running = False
        self._task_visible = False
        self._task_text = None
        self._task_started = 0.0
        self._task_timer = None
        # 搬工作区：整个目录复制 → 对账 → 旧的丢回收站。跟换模型那条流水线共用
        # 同一块进度区，所以两者互斥（见 _busy）。复制跑在后台线程里，进度走
        # 队列回主线程——几个 G 的目录在主线程上复制，窗口会僵在那儿不动。
        self._move_running = False
        self._move_job = None
        self._move_queue = queue.Queue()
        self._jobs_shown = False          # 顶上那块进度容器现在摆没摆出来
        self.version_queue = queue.Queue()   # 后台问出来的 claude 版本号，主线程来取
        # 本机版本号拿到手之后，"要不要更新"那一问的结果走这条队列回主线程。
        # 队列里每项是 (是不是手动点的, versions.check() 的返回值或 None)。
        self.version_check_queue = queue.Queue()
        self._local_version = ""     # 顶栏那个版本号的原文，比大小时拿它跟网上比
        self._update_pill = None     # 「有新版」那个胶囊，第一次查出落后才建
        # 用户从「有新版」那颗胶囊点进安装面板、真把 claude 升级成功了的话，这一格
        # 就是 True：_poll_running 下次读到版本号（升完那一下会重问一遍，见
        # _recheck_claude）时，就算"自动查新版"没勾也得去网上问一次——刚升完，顶上
        # 那个版本号和那颗「有新版」总得跟着变，不然用户以为白升了。
        self._force_version_check = False
        # 启动器**自己**有没有新版，跟上面那套是分开的两件事（一个问 npm，一个问
        # 我们自己的官网）。查版本、下载、安装助手就绪都走这条队列回主线程。
        self.self_queue = queue.Queue()
        self._self_pill = None       # 「下载最新版 X」那颗，查出落后才建
        self._self_release = None    # 那颗胶囊对应的清单记录，下载要用
        self._self_action = None     # 下载、确认和安装交接期间忽略重复点击
        self._closing = False
        # 启动时探一次当前生效的模型预设通不通，结果走这条队列回主线程（每项是
        # (预设名, 通不通, 说明)）。连不上才在顶栏挂一颗「模型连不上」——**不弹框**，
        # 免得每次开机都被一条网络问题拦一下。
        self.health_queue = queue.Queue()
        self._health_pill = None
        # 目录骨架和一次性迁移都在启动时做完，之后各处只管用，不必再判存在。
        for directory in (TOOL_DIR, PRESET_DIR):
            try:
                os.makedirs(directory, exist_ok=True)
            except OSError:
                pass
        self.migrated_presets = migrate_presets()

        self.config_data = load_config()
        fresh = self.config_data is None
        if fresh:
            self.config_data = default_config()
        if not os.path.exists(CONFIG_FILE):
            # 首次在新位置落盘：全新安装顺手把默认工作区目录建出来，从旧位置
            # 迁过来的就原样照搬，不再多扫一遍目录。
            try:
                os.makedirs(self.config_data["workplace"], exist_ok=True)
            except OSError:
                pass
            if fresh:
                merge_scanned(self.config_data)
            save_config(self.config_data)

        # 外观：先套主题，再建样式和界面。theme.apply 会把各模块已经 import 的
        # 那批颜色常量重绑一遍（见 theme.py 开头），所以后面建出来的控件直接
        # 就是选中的那套配色，不用建完再扫一遍。
        theme.apply(self.config_data.get("theme") or "paper")
        self.configure(bg=theme.PAGE_BG)
        theme.titlebar(self)
        self._setup_styles()

        # 底下那几个勾的变量在这儿建：它们现在长在设置窗的「行为开关」页上
        # （见 ui/settings.py），但会话启动那几条路（launch_workspace 读
        # embed_var / auto_continue_var）跟设置窗开没开没关系，所以变量本身
        # 属于主窗，得先有。
        #
        # 内嵌终端只在 Windows 上有（见 host.EMBED_SUPPORTED）。别处这个勾一律
        # 当没勾——配置文件是跟着用户走的，从 Windows 拷过来的 launcher.json
        # 里很可能留着 embed=true。
        self.embed_var = tk.BooleanVar(
            value=EMBED_SUPPORTED and bool(self.config_data.get("embed")))
        # 会花用户 token、会替用户拍板的功能，默认关；这几个勾只影响新开的会话，
        # 不动已经跑着的
        self.auto_continue_var = tk.BooleanVar(
            value=bool(self.config_data.get("auto_continue")))
        self.auto_version_var = tk.BooleanVar(
            value=bool(self.config_data.get("auto_version_check")))
        # 启动时自动查启动器自己有没有新版。默认开（见 config.default_config），
        # 关掉之后手动入口还在（设置「关于」页 / 顶栏）。
        self.auto_self_check_var = tk.BooleanVar(
            value=bool(self.config_data.get("auto_self_check", True)))
        # 点 X 是收进托盘还是直接退。非 Windows 上没托盘，这个值不生效（见
        # ui/tray.py），但配置跟着用户走，还是照记。
        self.close_to_tray_var = tk.BooleanVar(
            value=bool(self.config_data.get("close_to_tray", True)))
        # 设置窗「关于」页那行字：手动查启动器新版的结果。反馈栏只有主窗底下
        # 那一条，而设置窗是独立的 Toplevel、常常正盖在主窗上面——结果得在眼皮
        # 底下能看见，所以单独存一份给它（update._say_self_check 往这儿写）。
        self.self_check_note_var = tk.StringVar(value="")

        # 上次选的那本接着选中。记路径不记名字，改名不影响它。
        # 目录要是已经没了（删了、改名了、整条被移除了），refresh_workspaces 里的
        # nav._sync_selection 会退到第一条——那件事放在那儿，是因为工作区在运行
        # 期间也会被移除，只在启动这一次算是不够的。
        self.selected_path = self.config_data.get("selected_workspace")

        self._build_ui()
        self.refresh_models()
        self.refresh_workspaces()
        # 插件得等两栏都建好才接：挂载点（顶栏那块、右栏的插件区）在 _build_ui 里
        # 建。这里只发现 + 加载"用户启用过的"，不问任何问题（见 ui/plugins.py）。
        self._setup_plugins()
        self._apply_min_size()
        self._probe_claude_version()
        # 启动器自己有没有新版：默认每次启动都查一次（设置里能关），查的是我们
        # 自己的官网，不是 npm，量很小。这条不依赖本机 claude 的版本号（问的是
        # 我们自己），所以不跟 claude 那条一起挂在 version_queue 上，直接起。
        if self.auto_self_check_var.get():
            self._start_self_check()
        # 模型通不通也顺手探一次：开着启动器才发现 key 过期/被墙，比开完会话撞一脸
        # 报错好。这条不联网查版本，是拿当前预设真打一次请求。
        self._start_model_health_check()
        self.after(1000, self._poll_running)
        self.ws_filter.trace_add("write", lambda *_: self.refresh_workspaces())
        self.bind_all("<MouseWheel>", self._on_wheel)
        self.bind_all("<Control-f>", self._focus_filter)
        self.bind_all("<Control-F>", self._focus_filter)
        # 会话中心：哪本工作区都行，Ctrl+K 直接把所有会话摊开找。
        self.bind_all("<Control-k>", lambda _e: self.toggle_session_center())
        self.bind_all("<Control-K>", lambda _e: self.toggle_session_center())
        for number in range(1, 10):
            self.bind_all("<Control-Key-{}>".format(number),
                          lambda _e, n=number: self._launch_nth_shortcut(n))
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.bind("<Destroy>", self._on_self_update_destroy, add="+")
        # 内嵌的那个是贴在终端栏上的独立窗口，本窗口自身的挪动它跟不动——挪窗口
        # 时 Tk 只给顶层窗口发 <Configure>，终端栏那边一个都不发，_on_term_resize
        # 那个绑定管不着（量过）。
        self.bind("<Configure>", self._on_window_move)
        self._restore_geometry()
        # 托盘放在最后建：图标、提示、菜单都要用到上面这些状态。
        self._setup_tray()

    def _setup_styles(self):
        """ttk 那几样原生控件的皮。

        单独抽成方法、不留在 __init__ 里，是因为换主题要重跑一遍：ttk 的样式
        表只认 configure 那一刻塞进去的颜色，theme 模块里的常量变了它不知道。
        """
        style = ttk.Style(self)
        style.theme_use("clam")
        style.layout("Slim.Vertical.TScrollbar", [
            ("Vertical.Scrollbar.trough", {
                "children": [("Vertical.Scrollbar.thumb",
                              {"expand": "1", "sticky": "nswe"})],
                "sticky": "ns"})])
        style.configure("Slim.Vertical.TScrollbar",
                        background=theme.SCROLL_THUMB,
                        troughcolor=theme.PAGE_BG, bordercolor=theme.PAGE_BG,
                        darkcolor=theme.SCROLL_THUMB,
                        lightcolor=theme.SCROLL_THUMB,
                        arrowsize=0, width=8)
        style.map("Slim.Vertical.TScrollbar",
                  background=[("active", theme.SCROLL_THUMB_HOVER)])
        # 交接进度条：细一点，跟旁边那排小字一个量级；clam 默认那条太粗。
        style.configure("Task.Horizontal.TProgressbar", background=theme.ACCENT,
                        troughcolor=theme.HOVER_BG, bordercolor=theme.HOVER_BG,
                        lightcolor=theme.ACCENT, darkcolor=theme.ACCENT, thickness=6)

        # clam 默认把只读下拉画成灰底，看着像禁用了。改成跟旁边的输入框一个样。
        style.configure("TCombobox", fieldbackground=theme.PANEL_BG,
                        background=theme.PANEL_BG, foreground=theme.TEXT,
                        arrowcolor=theme.MUTED, bordercolor=theme.BORDER,
                        lightcolor=theme.BORDER, darkcolor=theme.BORDER, padding=4)
        style.map("TCombobox",
                  fieldbackground=[("readonly", theme.PANEL_BG)],
                  background=[("readonly", theme.PANEL_BG)],
                  foreground=[("readonly", theme.TEXT)],
                  arrowcolor=[("readonly", theme.MUTED)])
        # 下拉弹出来的列表是独立的 Listbox，样式不跟着 Combobox 走，得单独上色
        for pattern, value in (
                ("*TCombobox*Listbox.background", theme.PANEL_BG),
                ("*TCombobox*Listbox.foreground", theme.TEXT),
                ("*TCombobox*Listbox.selectBackground", theme.ACCENT_SOFT),
                ("*TCombobox*Listbox.selectForeground", theme.TEXT),
                ("*TCombobox*Listbox.font", font(10))):
            self.option_add(pattern, value)

    def apply_theme(self, name):
        """换配色：立刻生效，并记进配置。

        顺序不能反：先换调色板（之后新画的控件才是新色），再重设 ttk 那几条
        样式，最后把已经摆在屏幕上的控件扫一遍重上色。设置窗里那排配色卡
        也要跟着重画，不然选中的还是旧的那一张。
        """
        # 老名字（light / dark）也认，统一翻成调色板名再比、再存。
        name = theme.canonical(name) or "paper"
        if name == theme.current():
            return
        theme.apply(name)
        self.config_data["theme"] = name
        save_config(self.config_data)
        self.configure(bg=theme.PAGE_BG)
        theme.titlebar(self)
        # 设置窗、插件窗这些独立窗口的标题栏也跟着刷；它们不在 recolor_tree
        # 管辖的颜色表里（那是系统画的）。
        for child in self.winfo_children():
            if isinstance(child, tk.Toplevel):
                theme.titlebar(child)
        self._setup_styles()
        theme.recolor_tree(self)
        render = getattr(self, "_render_theme_choice", None)
        if callable(render):
            render()
        self.feedback_var.set("配色换成「{}」了。".format(
            theme.PALETTE_INFO[name]["label"]))

    def _apply_min_size(self, area=None):
        """窗口下限按内容量出来，别写死。

        正文那两栏是新的基准：左导航定宽（NAV_WIDTH），右栏得摆得下【管理】那一
        排六个按钮不换行（DETAIL_MIN_WIDTH），中间一道 PAGE_PAD，正文两侧再各留
        一道 PAGE_GUTTER。加起来的那个数就是窗口该有的最窄宽度：

            240 + 16 + 460 + 2*20 = 756，再留 MIN_MARGIN 的余量 = 804

        「正文两侧那道缝」必须跟 `_build_ui` 里 body 真正用的那个数一致，否则这
        条式子就是算着好看：0.4 收尾前 body 用的是 SIDE_GAP(14) 而这条式子按
        PAGE_PAD(16) 算，两边的差一直被 MIN_MARGIN 悄悄吃掉。现在两边都指
        PAGE_GUTTER。

        0.4 之前量的不是这个——那时候最宽的是底栏那排勾（自然宽 552 像素，比左列
        还宽，所以下限归它管）。那排勾搬进设置窗之后，主窗就没有"按内容会变宽"
        的一块了：两栏的宽度都是定数，下限也就跟着定下来，不用再 update_idletasks
        等布局算完。留着那一句是因为内嵌终端的宽度分支还要用真实尺寸。

        **设置窗的下限跟这个没关系**：那是另一个窗，尺寸在 ui/settings.py 里定死。

        高度**不**跟着算：左栏列表是可滚动的，它的自然高度不该拿来当下限——而且
        这个数还跟问的时机有关（列表 fit() 前是 823、fit() 完是 410，差一倍）。
        高度就守 MIN_HEIGHT_FLOOR 这个可用底线。

        **小屏接管**：下限本身不能把窗口顶到屏幕外。按传进来的工作区（不传就按
        主屏）把宽和高各封一道顶——宁可让控件挤一点，也好过窗口有一截在屏幕外
        够不着。
        """
        content = NAV_WIDTH + PAGE_PAD + DETAIL_MIN_WIDTH
        width = content + 2 * PAGE_GUTTER + MIN_MARGIN
        if self._width_before_embed is not None:
            # 内嵌时右边那栏是外挂上去的，下限得跟着抬；不然用户往回一缩，
            # 先挨挤的还是上面那两栏。
            width = max(width, self._width_before_embed + SIDE_GAP
                        + TERMINAL_MIN_WIDTH)
        if area is None:
            area = work_area(self, 0, 0)
        # 下限说的是客户区；工作区里先扣掉标题栏和边框，不然窗口外框会多出
        # 那 40 多像素，小屏上正好落到屏幕外面去（见 widgets.frame_insets）。
        is_mapped = getattr(self, "winfo_ismapped", None)
        if is_mapped is not None and not is_mapped():
            try:
                self.update_idletasks()
            except (AttributeError, tk.TclError):
                pass
        inset_w, inset_h = frame_insets(self)
        room_w = max(area[2] - area[0] - inset_w, 1)
        room_h = max(area[3] - area[1] - inset_h, 1)
        self.minsize(min(width, room_w), min(MIN_HEIGHT_FLOOR, room_h))

    def _restore_geometry(self):
        """把上次关窗时的位置和尺寸摆回去，但先确认它还在屏幕上。

        早先高度是"只往上记、不往下记"（比默认矮就按默认开），当时的理由是
        用户嫌过窗口矮。实践下来这条是错的：他手调的那个高度才是他的偏好，
        启动器拿默认值去盖，出来的效果就是"有点太高了，稍微矮一点"。真存了
        个矮到没法用的，minsize 那道下限也兜得住（见 _apply_min_size）。

        **位置不能照存照用**：副屏拔了、分辨率改小了，或者上次是最小化时关的
        （Win32 对最小化窗口给 -32000 那一带的坐标），窗口就摆到看不见的地方去
        了。这里按"离存的坐标最近的那块屏幕"夹一遍：整扇窗口都要落在工作区里，
        比屏幕大就缩到屏幕那么大，但不小于界面自己的下限。

        带 `--reset-window`（安装器的「安全启动」）时不读存的位置，直接摆主屏中央
        ——自动夹取都救不回来的怪情况，这是最后一条确定能看见窗口的路。
        """
        if reset_window_requested():
            self._center_on_primary()
            self.feedback_var.set("已按「安全启动」把窗口摆到主屏中央。")
            return
        saved = self.config_data["window"]
        if not saved:
            return
        area = work_area(self, saved["x"], saved["y"])
        # 上次那扇可能在副屏上，下限得照那块屏重算一遍——主屏的下限放到小屏上
        # 照样会把窗口顶出去。
        self._apply_min_size(area)
        min_w, min_h = self.minsize()
        inset_w, inset_h = frame_insets(self)
        x, y, outer_w, outer_h = fit_rect(
            saved["x"], saved["y"], saved["w"] + inset_w, saved["h"] + inset_h,
            area, min_w + inset_w, min_h + inset_h)
        w, h = outer_w - inset_w, outer_h - inset_h
        self.geometry("{}x{}".format(w, h))
        self.update_idletasks()
        place_window(self, x, y)
        # 只在"原位置真的放不进屏幕"时提示；只是被 minsize 抬了下限不算。
        if not (saved["x"] >= area[0] and saved["y"] >= area[1]
                and saved["x"] + saved["w"] + inset_w <= area[2]
                and saved["y"] + saved["h"] + inset_h <= area[3]):
            self.feedback_var.set("上次的窗口位置放不进当前屏幕，已经摆回可见范围。")

    def _reset_running_window(self):
        """已有实例收到「安全启动」：叫回窗口，以普通大小摆到主屏中央。"""
        if self._closing:
            return
        if self.state() == "withdrawn":
            self._tray_state = "normal"
        self.show_from_tray()
        if self.state() != "normal":
            self.state("normal")
        self._center_on_primary()
        self.feedback_var.set("已按「安全启动」把窗口摆到主屏中央。")

    def _center_on_primary(self):
        """主屏中央，尺寸用默认值（不沿用可能超出屏幕的旧尺寸）。"""
        area = work_area(self, 0, 0)
        self._apply_min_size(area)
        w, h = default_window_size(self.winfo_screenwidth(),
                                   self.winfo_screenheight())
        inset_w, inset_h = frame_insets(self)
        min_w, min_h = self.minsize()
        x = area[0] + (area[2] - area[0] - w - inset_w) // 2
        y = area[1] + (area[3] - area[1] - h - inset_h) // 2
        x, y, outer_w, outer_h = fit_rect(
            x, y, w + inset_w, h + inset_h, area,
            min_w + inset_w, min_h + inset_h)
        w, h = outer_w - inset_w, outer_h - inset_h
        self.geometry("{}x{}".format(w, h))
        self.update_idletasks()
        place_window(self, x, y)

    def _busy(self):
        """启动器手上有活占着进度区没有。

        换模型那条流水线和搬工作区共用同一块进度区和同一条"正在干什么"，同一
        时刻只能有一个在跑——两个都上，进度条和那几行字会被两边抢着改。
        """
        return self._task_running or self._move_running

    def _on_close(self):
        """点窗口的 X：默认收进托盘，设置里关掉了才真退。

        收进托盘不动任何会话——内嵌的那个跟着窗口一起藏起来，claude 还在跑。
        托盘没建起来（explorer 没起、非 Windows）时也走真退，不能把窗口藏得
        找不回来。
        """
        if self._closing:
            return
        self._cancel_self_update()
        if self.close_to_tray_var.get() and self.hide_to_tray():
            return
        self.close_for_real()

    def close_for_real(self):
        """真退：有活先问一句，内嵌的先道别，然后销毁窗口。"""
        if self._closing:
            return
        self._cancel_self_update()
        if self._busy():
            # 从托盘菜单点「退出」时窗口可能是藏着的，问话框得有个可见的窗接着。
            if str(self.state()) == "withdrawn":
                self.show_from_tray()
            if not messagebox.askyesno(
                    "还有活没干完",
                    "启动器手上的活还没弄完（换模型那条流水线，或者正在搬工作区）。\n\n"
                    "现在关掉的话，可能正好卡在中间那一步：某个会话停在「旧的已经关"
                    "了、新的还没开」，那一轮上下文就断了；搬工作区停在复制了一半，"
                    "新位置留下半份、旧的还在。\n\n真要现在关吗？"):
                return
        self._closing = True
        if self.embedded is not None:
            # 内嵌的那个认了本窗口当 owner，窗口一销毁它跟着一起没。所以不能只是
            # "放它走"（那等于连窗口带会话一起抽掉），也不能说完就立刻销毁（等于
            # 拔电）。先正经道个别——等同点它标题栏的 X，给 claude 一点时间把手
            # 上的活收尾——歇一下再关自己。
            try:
                self.embedded.close()
            except Exception:
                pass
            self.embedded = None
            self.after(CLOSE_GRACE_MS, self._shutdown)
            return
        self._shutdown()

    def _save_geometry(self):
        """把窗口矩形记进配置。失败就算了，不值得为存位置弹个框。

        withdraw 之后不存：那时候量出来的是外框，而且 hide_to_tray 在收起之
        前已经存过一份。按外框存会让下次开窗大一圈，开关几轮小屏就顶满了。
        """
        if str(self.state()) == "withdrawn":
            return
        try:
            # window_rect 对最小化窗口给的是"还原后会摆在哪"，不会存下 -32000。
            # 存之前也夹一遍：下次开窗读到的就一定是屏幕内的矩形，万一这份配置被
            # 拷到别的机器上也不会把窗口丢出去。
            x, y, w, h = window_rect(self)
            if str(self.state()) == "normal":
                # window_rect 是**外框**（标题栏 + Windows 的透明边框），Tk 的
                # geometry 说的却是客户区。混着存，下次开窗把外框当客户区，
                # 外面再套一圈边框——每开一次大一圈，小屏上几轮就顶满。
                # 正常显示时按客户区存；最小化时才用 window_rect（它给的是
                # 还原后的位置，客户区尺寸这会儿读不可靠）。
                w, h = self.winfo_width(), self.winfo_height()
            # 存进去的是"没内嵌时候"的宽度：内嵌时窗口是临时撑宽的，下次开
            # 机不该照那个宽度铺一扇空荡荡的窗口。
            w = self._width_before_embed or w
            min_w, min_h = self.minsize()
            area = work_area(self, x, y)
            inset_w, inset_h = frame_insets(self)
            x, y, outer_w, outer_h = fit_rect(
                x, y, w + inset_w, h + inset_h, area,
                min_w + inset_w, min_h + inset_h)
            self.config_data["window"] = {
                "x": x, "y": y, "w": outer_w - inset_w, "h": outer_h - inset_h}
            save_config(self.config_data)
        except Exception:
            pass

    def _shutdown(self):
        self._save_geometry()
        # 托盘图标得自己摘：进程没了之后 Windows 虽然会清掉，但鼠标扫过之前那
        # 个空位还留着，看着像没死干净。
        if self._tray is not None:
            try:
                self._tray.destroy()
            except Exception:
                pass
            self._tray = None
        self.destroy()

    # ── 布局 ──

    def _build_ui(self):
        """左导航 + 右详情。

        0.4 之前这四件事是平铺在一屏里的：顶栏（模型 + 版本 + 查更新 + 配置目录）、
        「模型」区、「工作区」区、底栏那排勾。编辑类操作和日常操作混在一起，两块
        列表上下摞着，窗口又高又杂——而它日常只需要干一件事：选一个目录，开 claude。

        所以现在按"选"和"看"分左右两栏，三块平铺的东西各有归处：
          - 「模型」区、「AI 托管」「默认工作区」、那三个勾 → 设置窗（ui/settings.py）
          - 工作区列表 → 左栏导航（ui/nav.py），行上的管理动作 → 右栏（ui/detail.py）
          - 模型名和版本号 → 右栏详情（它们是"看着某一本时"才知道的）
        顶栏只留"需要立刻知道"的那两颗更新胶囊（有新版才建），状态行照旧。

        不写一遍"Claude 启动器"——窗口标题栏上已经有那个名字了。
        """
        # 顶栏：平时是条空线，只有查出新版时那两颗胶囊才往上挂（见 ui/update.py
        # 的 _show_update / _show_self_update，它们都 pack 进 self.top_line）。
        #
        # 这条线的左右空档就是全页的统一空档（PAGE_GUTTER），正文、状态行、告警
        # 条都照它对齐——见 theme.py 那段说明。
        header = tk.Frame(self, bg=PANEL_BG)
        header.pack(fill="x")
        line = tk.Frame(header, bg=PANEL_BG)
        line.pack(fill="x", padx=PAGE_GUTTER, pady=10)
        self.top_line = line
        # 左边一枚小标 + 名字。顶栏原来整条是空的（只有右边两颗按钮），看着像
        # 一块没画完的留白；有个 wordmark 才像"一个应用"。
        brand = tk.Frame(line, bg=PANEL_BG)
        brand.pack(side="left")
        try:
            # 256 的原图缩到 28：标题栏和状态栏都够用了，顶栏里不抢戏。
            self._brand_icon = self.icon.subsample(9)
            tk.Label(brand, image=self._brand_icon, bg=PANEL_BG).pack(side="left")
        except tk.TclError:
            pass  # 缩放不了就不摆图标，字照留
        tk.Label(brand, text="Claude 启动器", bg=PANEL_BG, fg=TEXT,
                 font=font(10, True)).pack(side="left", padx=(8, 0))
        # "配置目录"四个字对没上手的人等于没解释，得补一句这是哪儿。挂悬停提示，
        # 鼠标停上去才出——顶栏只留一条线，塞不下一句话。
        tool_dir = PillButton(line, "打开配置目录", self._open_tool_dir, bg=PANEL_BG)
        tool_dir.pack(side="right")
        Tip(tool_dir, "模型预设和工作区都记在这儿，想手改文件就从这儿进去")
        # 插件的全局入口（toolbar 挂载点）挂在「打开配置目录」左边。pack 的
        # side="right" 是**先摆的占最右**，所以这条先建会挤在 config 目录右侧——
        # 反过来，让插件排在它左边：这一块后摆。见 ui/plugins.py 的 _render。
        self.toolbar_actions = tk.Frame(line, bg=PANEL_BG)
        self.toolbar_actions.pack(side="right")
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x")

        # 没装 claude 才挂出来的告警条，装好了整条不占地方
        self.banner = tk.Frame(self, bg=ALERT_BG)
        self._build_claude_banner()

        # 「正在跑」和交接进度整条横跨窗口，摆在正文上面。它们说的是"现在有什么
        # 在动"——跟左栏选中哪一本没关系，所以不塞进任何一栏（塞进 240 宽的左栏
        # 只会把路径和那排按钮挤没）。
        #
        # 两块都是先建好不摆出来，有活了才 pack（见 sessions.py 的 _render_running
        # / _show_task_area），没活的时候界面上看不出有这么一块。
        self.notice_area = tk.Frame(self, bg=PAGE_BG)
        self.notice_area.pack(fill="x", padx=PAGE_GUTTER)
        self._build_running(self.notice_area)
        self._build_tasks(self.notice_area)

        # 状态行必须先摆（side="bottom"）：pack 是按调用顺序抢位置的，先摆这条，
        # 后面 expand 的正文才会把剩下的空间全吃掉而不压到它。窗口被拉矮时该挤的
        # 是正文那两栏，不是这行提示——它是反馈的唯一出口。
        footer = tk.Frame(self, bg=PAGE_BG)
        footer.pack(fill="x", side="bottom")
        tk.Frame(footer, bg=BORDER, height=1).pack(fill="x")
        self.feedback_var = tk.StringVar(
            value="左边点一本，右边按「新会话」；行首那个数字按住 Ctrl 就能直接开，"
                  "Ctrl+F 跳到筛选框。")
        feedback = tk.Label(footer, textvariable=self.feedback_var, bg=PAGE_BG,
                            fg=TEXT, font=font(9), anchor="w", justify="left")
        feedback.pack(fill="x", padx=PAGE_GUTTER, pady=8)
        # 长消息（搬迁之后那条整路径之类）得能折行——不折就被横着裁掉半截。折到
        # 多宽跟着自己的实际宽度走：窗口拉宽拉窄都跟着变，不用去猜窗口尺寸。
        # 宽度还没量出来时（首帧可能是 1）不折，否则会按 1 像素把每个字拆成一行。
        feedback.bind("<Configure>",
                      lambda e: feedback.configure(
                          wraplength=e.width if e.width > 40 else 0))

        body = tk.Frame(self, bg=PAGE_BG)
        body.pack(fill="both", expand=True, padx=PAGE_GUTTER)

        # side 是那条定宽的左导航（名字沿用：内嵌终端量窗口宽度时拿它当"左边那
        # 部分"，_probe_embed 也认这个名字）。定宽不跟着窗口变：它是导航，省下来
        # 的横向空间全给右栏的详情。
        #
        # panel 是内嵌终端，平时不摆出来。两者都 side="left"，终端一出现就从右侧
        # 长出来，窗口跟着变宽。非 Windows 上干脆不建——那一栏从头到尾没有会摆
        # 出来的时候。
        self.side = tk.Frame(body, bg=PAGE_BG, width=NAV_WIDTH)
        self.side.pack(side="left", fill="y")
        # propagate 关掉，configure 的宽度才算数；不然里面那块列表一宽就把导航
        # 栏顶宽了。
        self.side.pack_propagate(False)
        self._build_nav(self.side)
        self.panel = None

        detail = tk.Frame(body, bg=PAGE_BG)
        detail.pack(side="left", fill="both", expand=True, padx=(PAGE_PAD, 0))
        self.detail_area = detail
        self._build_detail(detail)

        if EMBED_SUPPORTED:
            self.panel = tk.Frame(body, bg=PAGE_BG)
            self._build_terminal(self.panel)

    def _build_claude_banner(self):
        """找不到 claude 时在顶上挂一条。找到就什么都不摆。

        「找不到」有两种：真没装，和 npm 自动升级的空档（升级先把启动器删掉、
        新版下完才重建，中间十几分钟 PATH 上就是没有，人其实没被卸载）。后者
        千万别劝重装——正好踩进升级中间态，口径见 upgrading.notice。

        右起第一颗是「帮我装 claude」，开那个安装面板（见 dialogs 那边的
        _open_install_dialog）：哪几条装法这台机器走得通、每条要跑什么命令、
        跑起来的输出，都在那一个窗口里。早先这儿直接挂一颗 winget 一键装，
        别的平台还挂不出来——面板把这些都收进去了，这条横幅只留"进去看看"
        和"再看看装上了没"。
        """
        profile = agents.get("claude")
        self.claude_path = agent_path(profile)
        if self.claude_path is not None:
            return
        notes = upgrading.evidence(profile)
        banner = self.banner
        # 建的时候 body 还没 pack，所以这一 pack 就正好落在标题栏和正文之间
        banner.pack(fill="x")
        inner = tk.Frame(banner, bg=ALERT_BG)
        inner.pack(fill="x", padx=PAGE_GUTTER, pady=10)
        if notes:
            text = "claude 正在自动升级——没被卸载，先别重装，等升级完再开。"
        else:
            text = "没找到 claude，装好才能启动。"
        label = tk.Label(inner, text=text, bg=ALERT_BG,
                         fg=WARN, font=font(10, True))
        label.pack(side="left")
        if notes:
            Tip(label, upgrading.notice(profile))
        PillButton(inner, "重新检测", self._recheck_claude, bg=ALERT_BG,
                   ).pack(side="right", padx=(6, 0))
        install_pill = PillButton(inner, "帮我装 claude", self._open_install_dialog,
                                  primary=True, bg=ALERT_BG)
        install_pill.pack(side="right")
        Tip(install_pill, "照这台机器能走的装法一条条摆出来，挑一条就能装")
        tk.Frame(banner, bg=BORDER, height=1).pack(fill="x", side="bottom")

    def _recheck_claude(self):
        profile = agents.get("claude")
        self.claude_path = agent_path(profile)
        if self.claude_path is None:
            if upgrading.evidence(profile):
                self.feedback_var.set(
                    "claude 还在自动升级——没被卸载，先别重装，等升级完再开。")
            else:
                self.feedback_var.set("还是没找到。装完可能要重开一次启动器，PATH 才会刷新。")
            return
        self.banner.pack_forget()
        # 顺手把版本号重问一遍：刚装上的那个 claude 是什么版本，顶栏该跟着变。
        # 勾着"自动查新版"的话，这一问带出来的那次联网查也就跟着跑了。
        self._probe_claude_version()
        self.feedback_var.set("找到 claude 了：{}".format(self.claude_path))

    def _build_terminal(self, parent):
        """内嵌终端那一块，先建好但不摆出来，等真要内嵌时再 pack。"""
        self.term_head = tk.Frame(parent, bg=PAGE_BG)
        tk.Label(self.term_head, text="终端", bg=PAGE_BG, fg=TEXT,
                 font=font(11, True)).pack(side="left")
        self.term_name_var = tk.StringVar()
        tk.Label(self.term_head, textvariable=self.term_name_var, bg=PAGE_BG,
                 fg=MUTED, font=font(10)).pack(side="left", padx=(10, 0))
        PillButton(self.term_head, "放到独立窗口", self.detach_terminal,
                   bg=PAGE_BG).pack(side="right", padx=(6, 0))
        PillButton(self.term_head, "关掉", self.close_terminal,
                   bg=PAGE_BG).pack(side="right", padx=(6, 0))

        # 这一栏宽度写死：内嵌时它从右边长出来，宽窄不该由里面那行字决定，
        # 更不该反过来去挤左边那半张脸。propagate 关掉，configure 的宽度才算数。
        parent.pack_propagate(False)
        parent.configure(width=TERMINAL_MIN_WIDTH)

        self.term_holder = tk.Frame(parent, bg=theme.TERM_BG, height=240)
        self.term_holder.pack_propagate(False)
        self.term_holder.bind("<Configure>", self._on_term_resize)

    def _build_section(self, parent, title, max_height, actions, expand=False,
                       search=None, top=None):
        head = tk.Frame(parent, bg=PAGE_BG)
        head.pack(fill="x", pady=(16, 6))
        section_title(head, title).pack(side="left")
        # 动作按钮**另起一行**，占满整幅宽度，靠右排。
        #
        # 原来跟标题挤在同一行、pack(side="right")：设置窗能拖到 580 宽，六个按钮
        # 加标题在那个宽度下放不下，最右那颗直接顶出窗口；640 宽下也只剩 430 给
        # 按钮（标题吃掉 24），六颗要 446，于是「刷新」单独折到第二行、跟标题同一
        # 水平线，看着像标题右边挂了个孤立按钮。给它整幅宽度，一行就放得下。
        if actions:
            flow = PillFlow(parent, [(text, command, False)
                                     for text, command in actions],
                            bg=PAGE_BG, row_gap=4, align="e")
            flow.pack(fill="x", pady=(0, 6))
        # 标题和筛选框中间那一条。搜索框得跟在标题后面、列表前面，不然 pack 顺序
        # 会把列表挤到它上面去，所以这一条也得赶在搜索框之前 pack。
        if top is not None:
            top(parent)
        if search is not None:
            box = tk.Frame(parent, bg=PAGE_BG)
            box.pack(fill="x", pady=(0, 6))
            tk.Label(box, text="筛选", bg=PAGE_BG, fg=MUTED,
                     font=font(9)).pack(side="left", padx=(2, 6))
            self.filter_entry = make_entry(box, search, width=10)
            self.filter_entry.pack(side="left", fill="x", expand=True)
        area = ScrollArea(parent, max_height=max_height)
        # 记下标题栏，"正在跑"那块要靠它把自己插到模型区上面
        area.head = head
        if expand:
            area.pack(fill="both", expand=True)
        else:
            area.pack(fill="x")
        return area

    def _build_workspace_rows(self, parent):
        """「工作区」设置页顶上那两行：托管入口，和默认工作区在哪儿。

        0.4 之前它们长在主窗「工作区」标题底下，现在整块搬进设置窗（见
        ui/settings.py 的「工作区」页）。

        托管摆在这儿而不是顶栏，是因为托管要挑的就是一个工作区——「托管哪个目录、
        用哪一档」跟在哪儿挑工作区是同一件事，凑在一起看才顺。

        默认工作区那行同理：它管的就是列表里那些东西从哪儿冒出来的（新建文件夹
        建在哪儿、扫描扫哪儿）。这行早先撤过一版，结果这个设置只剩「新建文件夹」
        对话框里一条路能改，而且改完不点「创建」还会白改——所以请回来了，
        让它跟它管的那张列表挨着。
        """
        line = tk.Frame(parent, bg=PAGE_BG)
        line.pack(fill="x", pady=(0, 8))
        PillButton(line, "AI 托管", self._open_autonomy_dialog, primary=True,
                   bg=PAGE_BG).pack(side="left")
        tk.Label(line, text="布置一个任务，交给它自己跑", bg=PAGE_BG, fg=MUTED,
                 font=font(9)).pack(side="left", padx=(10, 0))

        base = tk.Frame(parent, bg=PAGE_BG)
        base.pack(fill="x", pady=(0, 8))
        tk.Label(base, text="默认工作区", bg=PAGE_BG, fg=MUTED,
                 font=font(9)).pack(side="left")
        # 两个按钮先占右边，路径再铺在剩下的地方。反过来 pack 的话，路径一长
        # Tk 不会自己裁，按钮会被顶出框外。
        PillButton(base, "打开",
                   lambda: self.open_folder(self.config_data["workplace"]),
                   bg=PAGE_BG).pack(side="right")
        PillButton(base, "更改目录", lambda: self.pick_workplace(self), bg=PAGE_BG,
                   ).pack(side="right", padx=(6, 0))
        self.workplace_var = tk.StringVar(value=self.config_data["workplace"])
        # 路径这条得自己收窄：pack 的 fill="x" 只保证"分到多少宽"，长了 Tk 不会
        # 自己截——0.5 实测 640 宽下被硬切成 "D:\File\idea\ai\claude_tool\temp"，
        # 连省略号都没有，看的人不知道后面还有没有。按实际宽度量着截，末尾补「…」。
        path_label = tk.Label(base, text=self.config_data["workplace"],
                              bg=PAGE_BG, fg=TEXT, font=font(9), anchor="w")
        path_label.pack(side="left", padx=(8, 8), fill="x", expand=True)
        self._workplace_label = path_label

        def _fit_path(_event=None, label=path_label):
            width = label.winfo_width() - 2
            text = self.workplace_var.get()
            label.configure(text=theme.ellipsize(text, width, 9)
                            if width > 20 else text)

        path_label.bind("<Configure>", _fit_path)
        self.workplace_var.trace_add("write", lambda *_: _fit_path())

    def _on_wheel(self, event):
        widget = self.winfo_containing(event.x_root, event.y_root)
        if widget is None:
            return
        # 文本框、列表框自己带滚轮绑定，别再让外头那层滚动区跟着滚一遍——不然
        # 光标停在安装日志那种 Text 上，一滚是两处一起动。
        if widget.winfo_class() in ("Text", "Listbox"):
            return
        # 绑的是 bind_all，所以滚轮事件是整进程的——设置窗、对话框里滚也走这儿。
        # 从光标底下那个控件往上找**最近的** ScrollArea：左栏工作区、右栏会话、
        # 设置窗模型列表、会话记录对话框，全走这一条。以前只认写死的那两块，
        # 右栏会话列表滚上去只会干瞪眼；每加一块列表就往名单里补一行也迟早漏。
        target = widget
        while target is not None:
            if isinstance(target, ScrollArea):
                target.scroll(-int(event.delta / 120))
                return
            target = getattr(target, "master", None)

    # 光标落在这些控件里时一律当"用户在打字"，全局快捷键让路。
    _TYPING_CLASSES = ("Entry", "TEntry", "Text", "TCombobox", "Spinbox",
                       "TSpinbox")

    def _typing(self):
        """光标现在是不是在某个输入控件里。

        Ctrl+数字 / Ctrl+F 都是用 `bind_all` 绑到整个进程的（见 __init__），
        设置窗、对话框里的输入框也吃这个绑定。不判一下的话：在筛选框里敲个
        日期按下 Ctrl+3，主窗就弹出「新会话」了。
        """
        widget = self.focus_get()
        return widget is not None and widget.winfo_class() in self._TYPING_CLASSES

    def _launch_nth_shortcut(self, number):
        """Ctrl+1~9 的快路入口：在打字就不接，否则交给 sessions.launch_nth。"""
        if self._typing():
            return None
        return self.launch_nth(number)

    def open_folder(self, path):
        if not os.path.isdir(path):
            messagebox.showerror("目录不存在", "找不到目录：\n{}".format(path))
            return
        open_path(path)

    def _open_tool_dir(self):
        """顶栏那个按钮：把 ~/.claude_tool 用文件管理器打开。

        配置、模型预设、交接文档的记账本都在这儿，手改的时候比在界面里点来点去快。
        目录不存在就先建出来——首次启动本来就该有，但用户手删了也别报个错就完事。
        """
        try:
            os.makedirs(TOOL_DIR, exist_ok=True)
            open_path(TOOL_DIR)
        except OSError as exc:
            messagebox.showerror("打不开", "打开 {} 失败：\n{}".format(TOOL_DIR, exc))

