"""所有目录、文件、命名规则常量都在这儿。

想知道"启动器往硬盘上写了什么"，只看这一个文件就够了：自己的东西全在
~/.claude_tool/ 下面，不跟 Claude Code 的配置混在一起。
"""
import os
import sys


CLAUDE_DIR = os.path.join(os.path.expanduser("~"), ".claude")
# 这个文件是 Claude Code 自己的，永远不动它——换模型就是往里覆盖一份新内容。
SETTINGS_FILE = os.path.join(CLAUDE_DIR, "settings.json")

# 启动器自己的东西全在这一个目录下，不跟 Claude Code 的配置混在一起。
#   ~/.claude_tool/
#     launcher.json     工作区列表、窗口位置、默认目录
#     claude_settings/  模型预设，一个模型一个 json，由启动器接管
#     workplace/        默认工作区目录，新建的文件夹都建在这儿
TOOL_DIR = os.path.join(os.path.expanduser("~"), ".claude_tool")
CONFIG_FILE = os.path.join(TOOL_DIR, "launcher.json")
PRESET_DIR = os.path.join(TOOL_DIR, "claude_settings")
WORKPLACE_DIR = os.path.join(TOOL_DIR, "workplace")

def _download_directory():
    """启动器升级包的可见缓存目录。

    Windows 跟随系统配置的 Downloads 已知文件夹（可能被重定向到别的盘）；
    注册表不可读时退回用户目录下的 Downloads。其他平台保留原有私有缓存位置。
    """
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
                value, _kind = winreg.QueryValueEx(
                    key, "{374DE290-123F-4565-9164-39C4925E467B}")
            value = os.path.expandvars(str(value).strip())
            if value and os.path.isabs(value):
                return value
        except (ImportError, OSError):
            pass
        return os.path.join(os.path.expanduser("~"), "Downloads")
    return os.path.join(TOOL_DIR, "downloads")


# Windows 上放进用户能看见、能自行清理的系统 Downloads 目录。文件名沿用安装包
# 自己的版本名；用户取消安装或安装失败时文件还留着，可直接双击重试。
DOWNLOAD_DIR = _download_directory()

# 便携版 Node + npm 那条路（见 install.node_setup）把东西搁在这儿：官方那个
# Node 便携包解在这，npm 的 --prefix 也指着它，所以 claude 的 shim 就跟 node
# 挨着——npm 生成的 shim 是去自己旁边找 node 来跑自己的，两个分开放就跑不起来。
# 整个目录都是启动器自己拉下来的，卸载就是把它删掉，系统里不留别的痕迹。
NODE_DIR = os.path.join(TOOL_DIR, "node")

# Claude Code 官方那个原生安装脚本把 claude 装在这儿（Windows 上同一个目录，
# 只是带扩展名）。这是**别人的**东西，启动器只读不写；摆在这个文件里是因为
# find_claude 得认它——刚装完这会儿启动器自己的 PATH 还没刷新，不认这儿就
# 找不到刚装好的那个。
LOCAL_BIN = os.path.join(os.path.expanduser("~"), ".local", "bin")
LOCAL_NAMES = ("claude", "claude.exe", "claude.cmd")

# 老版本的遗留位置，只用来各迁移一次，迁完就不再看它们
LEGACY_CONFIG = os.path.join(CLAUDE_DIR, "launcher.json")
LEGACY_PREFIX = "settings_"
LEGACY_PRESET_DIR = os.path.join(TOOL_DIR, "models")

# 窗口图标。源码跑的时候在仓库的 build/ 底下，打包之后 PyInstaller 会把它摊在
# sys._MEIPASS（onedir 就是 exe 旁边那个 _internal/）里，两条路都得认，
# spec 里 datas 那一行就是管后面这条的。
ICON_FILE = (
    os.path.join(sys._MEIPASS, "icon.png")
    if getattr(sys, "frozen", False)
    else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "build", "icon.png")
)

# 系统托盘图标。托盘那边 Shell_NotifyIcon 只吃 HICON，LoadImage 也只认 .ico，
# 不认上面那张 png，所以两样都得带。spec 的 datas 里两条一起摊到 _MEIPASS 根下。
TRAY_ICON_FILE = (
    os.path.join(sys._MEIPASS, "icon.ico")
    if getattr(sys, "frozen", False)
    else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "build", "icon.ico")
)

PRESET_SUFFIX = ".json"
ILLEGAL_CHARS = r'[<>:"/\\|?*\s]'


def for_agent(agent_id):
    """按 agent id 拿它的目录布局（config_dir / settings_file / preset_dir …）。

    返回的就是 agents.Agent 那个对象——它已经带着这些字段了，不另造壳。
    认不出来的 id 由 agents.get 兜底回落 claude，不抛异常。

    这儿延迟 import agents 是因为 agents 顶层就 import 了本模块的常量
    （CLAUDE_DIR 等），放到函数里才不会绕成环。
    """
    from claude_tool import agents
    return agents.get(agent_id)

# 预设名要落成 <名字>.json 这个文件，管的只是"文件名里不能出现什么"，所以空格是
# 合法的：Windows 那条路给 --settings 拼命令行时会整个包引号（见 claude_command），
# Linux 那边是一项一个元素的 argv，两边都不怕空格。
# 原来这里跟 ILLEGAL_CHARS 共用一条规则、把空格也挡了，可内置供应商表里就有 6 家
# 名字带空格（「智谱 GLM」这种），从下拉里挑一家就把一个存不下去的名字填进了表单。
ILLEGAL_FILE_CHARS = r'[<>:"/\\|?*]'


# 随启动器附带的插件源码。跟 ICON_FILE 一样两条路：源码跑的时候在包自己的
# plugins/ 底下，打包之后 PyInstaller 把 datas 摊在 sys._MEIPASS（onedir 就是
# exe 旁边那个 _internal/）里。
#
# **运行时不再从这里加载**：启动时由 plugins/seed.py 把这里的插件播种到
# USER_PLUGIN_DIR，之后一律只认用户目录。这样"启用了哪份、改的是哪份、备份的是
# 哪份"永远是同一个地方，不用再解释"内置的看不见、用户的能看见"。
#
# **不要用 hiddenimports 收插件**（spec 里那份是手工维护的清单）：加一个插件就得
# 改一次 spec，而插件本来就是"往目录里丢一个文件夹"的东西。当 datas 收源码、
# 播种时复制过去。
PLUGIN_DIR = (
    os.path.join(sys._MEIPASS, "plugins")
    if getattr(sys, "frozen", False)
    else os.path.join(os.path.dirname(os.path.abspath(__file__)), "plugins")
)

# 插件唯一的运行目录。附带的那几份会被播种到这里，用户导入的也落在这里。
# 它是**用户数据**，跟 launcher.json 一样待在自己的数据目录里，升级、卸载重装
# 都不受影响（卸干净才一起走）。用户能直接打开、改、备份，所见即所得。
USER_PLUGIN_DIR = os.path.join(TOOL_DIR, "plugins")

# 插件在启动器这边的状态（信没信过、启没启用）。**跟 launcher.json 分开放**：
# 那份是用户的工作区配置，这份是"我信任过哪些插件的哪个版本"，混在一起以后两边
# 的迁移会互相拖累——用户想重置工作区不该顺带把信任记录也清了。
PLUGIN_STATE_FILE = os.path.join(TOOL_DIR, "plugins.json")

# 附带插件播种到用户目录的账本：哪些 id 已经播过、当时每个文件的哈希是多少。
# 跟信任记录分开：这本账管"要不要复制/能不能安全覆盖"，那份管"敢不敢跑"。
PLUGIN_SEED_FILE = os.path.join(TOOL_DIR, "plugin_seeds.json")
