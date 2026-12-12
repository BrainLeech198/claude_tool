// 官网的版本清单，最新的排在最前面。
//
// 平时不用手改：跑 build/打包.bat 的时候，最后一步会调 build/update_releases.py，
// 把刚打出来的这一版补进来（同一个版本号只更新、不重复，已经写过的说明保留）。
// 手改也行，格式就这么简单。
//
// 用 .js 不用 .json：json 得走 fetch，本地双击打开会被 CORS 拦掉、页面直接空一片。
// 这么写是同步加载的，挂在 Pages 上也一样，永远不会出现"加载中"。

// 安装包放在 Gitee 的「发行版」附件里，每版一个 tag（0.1.0，不带 v 前缀），附件名就是 Output 里
// 那个 setup.exe 的名字。以后要是加镜像源，改这一行就行。
window.DOWNLOAD_BASE = "https://gitee.com/Mr_brainleech/claude_tool/releases/download";

// 同一个安装包在 GitHub 上也传了一份（GitHub 是 Gitee 的仓库镜像，但发行版附件不跟着
// 镜像走，是手动传的）。填了它就多给一个「GitHub 下载」的入口，不填就只有上面那个主源。
// 单独某一版不想给镜像链接，就在那条记录里写 "mirror": null。
window.MIRROR_BASE = "https://github.com/BrainLeech198/claude_tool/releases/download";

// 一条记录 = 一个版本。windows / linux / macos 三个字段，有包就填成 {file, size}，
// 还没有就写 null——页面上那一格会自动画成灰的「还没做」。以后哪个平台的包出来了，
// 把 null 换成 {"file": "...", "size": 12345} 就行，**链接不用在这儿写**：Gitee 和
// GitHub 那两个地址都是拿上面两个 base 加版本号、加文件名现拼的，附件传上去就通。
// 唯一的例外是平台卡上那句说明（比如 Linux 的"64 位，解开放着就能跑"），那份写在
// docs/index.html 的 PLATFORMS 里，跟这儿是两处。
//
// 包里还能再填一个可选的 url：填了就直接拿它当下载地址，不填才按上面的
// DOWNLOAD_BASE 拼。指到别处（镜像源、别的盘）就填这个。重新打包不会把它抹掉。
//
// claude 那一格是"这一版配着哪个版本的 claude 测过的"，打包时自动读打包机上的
// claude --version 写进来（读不到就留空，页面上不显示那一格）。启动器查更新时
// 也拿官网上这个数当兜底（npm 问不到的时候用）——改它没用，那是打包时写死的。
window.RELEASES = [
  {
    "version": "1.5.5",
    "date": "2026-12-12",
    "notes": "这一版把界面上所有说明文字改成按字宽折行，几处被窗口裁掉的按钮和一排半截行一并修掉。\n\n新增\n- 胶囊按钮按可用宽度自动折行：设置窗「给哪个换」那一排、右栏动作排，窄窗下不再被窗口边缘裁掉。\n- 说明文字分成三种摆法：折行、中间省略（认人用的路径）、断在分隔符后面（要摆全的路径）。\n\n修复\n- 会话列表在默认和最小尺寸下都露出一行半截（高度没按整行取）。\n- 滚动条宽 1 像素等于看不见；深色三套配色下滚动条与底色几乎同色。\n- 插件管理窗把窗口钉死在 560×460，缩不窄。\n- 中文说明断在半行、标点顶在行首、西文单词被劈开、末行只剩一两个字；`.gitignore` 被断成「加进 .」+「gitignore」。\n- 插件「小说工作台」的面板与新建书对话框，说明文字不折行。",
    "claude": "2.1.150",
    "windows": {
      "file": "ClaudeLauncher-1.5.5-Setup.exe",
      "size": 10734421
    },
    "linux": null,
    "macos": null
  },
  {
    "version": "1.5.4",
    "date": "2026-12-11",
    "notes": "本次补丁修复 OpenAI Responses 模型连通性测试误报。\n\n新增\n无。\n\n修复\n- 连通性测试使用 Responses API 允许的最低输出上限，并要求简短回复；正常对话请求不变。",
    "claude": "",
    "windows": {
      "file": "ClaudeLauncher-1.5.4-Setup.exe",
      "size": 10709186
    },
    "linux": null,
    "macos": null
  },
  {
    "version": "1.5.3",
    "date": "2026-12-11",
    "notes": "Windows 启动器更新会自动停止占用安装文件的本地网关，新安装包也会存到系统 Downloads。\n\n新增\n- Windows 新版安装包保存到系统 Downloads，用户可查看和清理。\n\n修复\n- 安装前停止本地模型网关，避免其进程占用 claude_tool.exe。\n- 网关无法退出时取消安装交接并提示原因；提醒用户依赖网关的独立会话会断开。",
    "claude": "2.1.150",
    "windows": {
      "file": "ClaudeLauncher-1.5.3-Setup.exe",
      "size": 11276988
    },
    "linux": null,
    "macos": null
  },
  {
    "version": "1.5.2",
    "date": "2026-11-25",
    "notes": "Windows 更新会先在后台准备，等启动器退出再运行安装器。工作区搬迁会保护共享的会话记录，路径无效时保留输入。切换模型后续接指定会话，预设更换后不再显示旧测试结果。插件设置已接入启动器设置，同时修复了内嵌终端追踪、托盘恢复和安全启动重置窗口的问题。",
    "claude": "",
    "windows": {
      "file": "ClaudeLauncher-1.5.2-Setup.exe",
      "size": 10706372
    },
    "linux": null,
    "macos": null
  },
  {
    "version": "1.5.1",
    "date": "2026-11-24",
    "notes": "这一版收了几处「明明能用却报模型不存在」的毛病：老启动器存下的 OpenAI 官方预设（只有地址、没有协议标记）会按地址认出是 OpenAI Responses，自动改走本地网关；网关的 /v1/models 按 Anthropic 的样子补全了 first_id / last_id / created_at，Claude Code 启动验模型时不再误判；在「加模型」里把地址填成 api.openai.com 也会自动切到 OpenAI Responses，不用再手挑协议。另外网关补上了 HEAD 探活（Claude Code 启动会先 HEAD 一下，之前回 501）；网关状态里也记了版本号——升级启动器后旧网关进程会被停掉重起，不会继续用上一版的翻译逻辑；回话里的用量还会带上缓存命中数。顺手修了「添加模型」里选 AI 查询时，网关起不来会把两个查询按钮卡在禁用状态的问题。原有 Anthropic 预设不受影响。",
    "claude": "2.1.150",
    "windows": {
      "file": "ClaudeLauncher-1.5.1-Setup.exe",
      "size": 10709365
    },
    "linux": null,
    "macos": null
  },
  {
    "version": "1.5.0",
    "date": "2026-11-24",
    "notes": "这一版内置了本地协议转换网关，OpenAI 官方模型也能直接选。OpenAI 官方的接口只给 Responses 协议，而 Claude Code 只会发 Anthropic Messages，以前接不上。现在添加模型时多一栏「协议」：选「OpenAI Responses」（或直接挑内置的「OpenAI 官方」）并填好接口根，开会话时启动器会在 127.0.0.1 上自动拉起一个独立后台网关，把请求、流式回话、工具调用与工具返回都翻译过去，gpt-6.2-sol 这类官方模型因此能直接用。网关自带令牌、只绑本机、上游 key 只留在网关进程里，上游请求带 store:false，空闲 12 小时自己退；命令行新增 claude_tool gateway（查看状态 / 停止 / 前台跑），doctor 也会报网关状态。原有 Anthropic 兼容预设的用法一个字都没变。",
    "claude": "2.1.150",
    "windows": {
      "file": "ClaudeLauncher-1.5.0-Setup.exe",
      "size": 10707216
    },
    "linux": null,
    "macos": null
  },
  {
    "version": "1.4.0",
    "date": "2026-11-24",
    "notes": "这一版让启动器学会常驻托盘。点窗口的 X 默认收进系统托盘、不退出，正在跑的会话（包括内嵌终端）一个都不断；第一次收进去会弹一条通知说明去哪儿找。托盘图标单击或双击叫回窗口，右键菜单能打开启动器、开会话中心、把某条正在跑的会话自己的窗口调到前面、挑一个工作区直接开新会话、打开配置目录、切换「关闭时收进托盘」和退出。收托盘时设置、插件、会话中心会跟着一起藏，叫回来原样恢复，最大化状态也记着；第二次双击 exe 会唤醒托盘里那一扇，不会再开一个。设置 → 行为开关里能关掉这个行为，关掉之后 X 就是直接退出。托盘用纯 Win32 实现（Shell_NotifyIcon + 原生菜单），没引新的第三方依赖。",
    "claude": "2.1.150",
    "windows": {
      "file": "ClaudeLauncher-1.4.0-Setup.exe",
      "size": 10589141
    },
    "linux": null,
    "macos": null
  },
  {
    "version": "1.3.0",
    "date": "2026-10-31",
    "notes": "这一版不再把「正在自动升级」误认成「没装」。npm 升级 claude 时会先把旧的命令行删掉、等新版下完才重建，中间几分钟到十几分钟 PATH 上就是找不到——以前启动器在这段空档里劝人重装，点「装/修」正好踩进升级中间态，反而可能装坏。现在会先看盘上的痕迹（改名残骸、包还在但启动器没了、没下完的占位 exe），认出来就在顶栏横幅、安装面板、工作区启动提示和命令行 doctor / go 里统一说「正在自动升级、没被卸载，先别重装，等升级完再开」，同时给出真卡住时的手动重装命令和关掉自动升级的开关。真没装时还是原来的安装引导。",
    "claude": "2.1.150",
    "windows": {
      "file": "ClaudeLauncher-1.3.0-Setup.exe",
      "size": 10567898
    },
    "linux": null,
    "macos": null
  },
  {
    "version": "1.2.1",
    "date": "2026-10-29",
    "notes": "这一版专治小屏：安装 / 修复、AI 托管、添加模型、新建小说这几扇表单内容一长，以前会撑出屏幕外，底下的「开始装」「保存」够不着——现在窗口按屏幕收拢，正文可以滚，按钮钉在窗口底边。窗口收拢的算术补上了标题栏和边框那几十像素，768 高的本子上底边不会再落到任务栏下面；表单窗口也能自己拖大拖小了。滚动条改成内容装不下才出现，鼠标停在安装日志那种文本框上滚轮也不会带着整页一起动。",
    "claude": "2.1.150",
    "windows": {
      "file": "ClaudeLauncher-1.2.1-Setup.exe",
      "size": 10560771
    },
    "linux": null,
    "macos": null
  },
  {
    "version": "1.2.0",
    "date": "2026-10-28",
    "notes": "这一版把「安装 / 修复」修通了：Windows 上 npm 是个 .cmd，系统创建进程默认拉不起来，所以以前点 npm 那条路必失败——现在这类命令统一经 cmd 走一层，装、修都通了，npm 装的 claude / codebuddy 也能正常开会话、读出自己的版本号。「修复」会照这份 agent 原来的装法预选那条路（winget 装的不会再默认跑官方脚本），便携版 Node 那条也不再删掉目录重建，claude 和 codebuddy 共用同一个 Node 目录时不会互相带走。设置窗这边：页面有了来路，「← 返回」和 Esc 一页页往回退，退到头才收起；在设置里取消「添加模型」不会再连带把设置窗一起关掉；切换模型前先确认一次。主窗、设置、添加/编辑模型、插件、会话中心这些窗口都按所在屏幕的工作区收拢，小屏和副屏上不会再有一截跑到外面够不着。",
    "claude": "2.1.150",
    "windows": {
      "file": "ClaudeLauncher-1.2.0-Setup.exe",
      "size": 10557734
    },
    "linux": null,
    "macos": null
  },
  {
    "version": "1.1.0",
    "date": "2026-10-28",
    "notes": "这一版让「添加模型」更省事：选好供应商、贴上 key 之后，启动器会自动问这家在卖哪些模型，模型名那一格变成可输入的下拉，点一下就能挑。地址带 /anthropic 或已经带 /v1 的都能对上；拉不到也不影响保存，仍然可以手填，界面会直说是 key 不对、这家没开放模型列表，还是网络不通。",
    "claude": "2.1.150",
    "windows": {
      "file": "ClaudeLauncher-1.1.0-Setup.exe",
      "size": 10551051
    },
    "linux": null,
    "macos": null
  },
  {
    "version": "1.0.1",
    "date": "2026-10-25",
    "notes": "这一版修窗口位置。窗口最小化着关掉启动器时，Win32 给最小化窗口的是 -32000 一带的哨兵坐标，照存下次开窗就在屏幕外；现在存的是「还原后会摆在哪」。启动时还会按当前显示器把上次的矩形夹一遍：副屏拔了、分辨率变小、配置从别的机器拷过来，都保证整扇窗口落在屏幕内（比屏幕大就缩到屏幕大小），真挪过位置会在底部状态行说一句。另加了「安全启动」：右键程序或从开始菜单选它，不读旧位置，直接开在主屏中央——自动修复失灵时的最后一条路。",
    "claude": "2.1.150",
    "windows": {
      "file": "ClaudeLauncher-1.0.1-Setup.exe",
      "size": 10541472
    },
    "linux": null,
    "macos": null
  },
  {
    "version": "1.0.0",
    "date": "2026-10-22",
    "notes": "这一版把会话和插件都往前推了一大步。新增「会话中心」（Ctrl+K 或右栏按钮）：左侧按天排出所有工作区的会话时间线，上下键选、右侧先看最近 8 条再决定要不要接着聊；搜索分简单和深度两种，简单模式边打边筛标题、开场白和最近提示，深度模式按回车扫整份正文并显示进度，Esc 先清搜索词、再关窗口。会话现在能收藏（标题前 ★）和打标签（胶囊显示、多选按 AND 筛选），改名统一成弹窗，回车保存、Esc 取消。右栏改成「会话历史 / 插件」两页签，不再上下挤在一起，没有插件时标签栏自动收起。插件系统统一成真插件：启动器只认 ~/.claude_tool/plugins/ 这一个目录，随包的插件启动时播种进去，改过不覆盖、删了不复活；插件文件夹或 .zip 直接丢进目录，按「重新扫描」就装好（原包收进 .archives/），启用后立即热加载，不用重启。小说插件能干活了：顶栏「✍ 新建小说」选父目录、文件夹名和书名，任意文件夹里也能「在这里初始化小说工程」，只补 书籍信息.md 和 story/，不覆盖已有文件；插件宿主同时开放了 create_workspace 和 default_workplace 两个接口。还修了右栏会话列表只显示前 6 条、滚不到底的问题。",
    "claude": "2.1.150",
    "windows": {
      "file": "ClaudeLauncher-1.0.0-Setup.exe",
      "size": 10534263
    },
    "linux": null,
    "macos": null
  },
  {
    "version": "0.8.0",
    "date": "2026-10-21",
    "notes": "这一版把会话管起来了，也把配色做成了一套系统。右栏和「查看全部」里每条会话都能改名、删除——改名是往记录文件末尾追加一条 ai-title，CLI 和启动器仍共用同一份真源；运行中的会话不许删，删除会连它同名的工具结果目录一起收走。设置新开「命令行」页，每个 agent 一行，装没装、装在哪都摆出来，缺了就一键装、旧了就一键修，装完页面自己刷新。外观换成六套配色：暖纸青绿、奶油陶土、冷雾靛蓝、暖黑青绿、深海靛蓝、深梅紫，浅深各三套，「外观」页里点色卡当场换、下次开窗还记着，旧配置里的 light／dark 自动对上新的两套；分区标题、卡片圆角和左栏底部那一排入口也跟着统一了——四个入口现在等宽竖排、上下左右都对齐。修了三处：会话列表滚轮滚不动（改成光标在哪块滚动区就滚哪块）；会话删不掉；找不到 CodeBuddy 的安装／下载入口。",
    "claude": "2.1.150",
    "windows": {
      "file": "ClaudeLauncher-0.8.0-Setup.exe",
      "size": 10485501
    },
    "linux": null,
    "macos": null
  },
  {
    "version": "0.7.0",
    "date": "2026-10-17",
    "notes": "这一版整的是外观。多了一套深色配色，设置里新开「外观」页，点一下当场换（不用重开），Windows 的系统标题栏也一起刷黑，选过的记在配置里，下次开窗还是那套。左栏每一行末尾多了一枚小方块，标着这本是 Claude Code 还是 CodeBuddy（橙 C / 蓝 B），右栏标题前面也有一枚标签；选中那行左边加了强调色竖条，各分区标题前面也加了短竖条，底部状态行文字提亮，「模型连不上」那颗从普通按钮改成了警告红。修了两处：直接以深色启动时左栏列表还是白的（颜色被 import 时的默认参数冻住了）；Win11 上深色标题栏不生效（窗口还没露出来时设的那一遍 DWM 不认，得等映射完再来一次）。",
    "claude": "2.1.150",
    "windows": {
      "file": "ClaudeLauncher-0.7.0-Setup.exe",
      "size": 10401612
    },
    "linux": null,
    "macos": null
  },
  {
    "version": "0.6.0",
    "date": "2026-10-16",
    "notes": "这一版把启动器整个搬上了命令行：python -m claude_tool list／new／add／remove／go／model／use／doctor／version，一个 tkinter 都不 import，没界面的机器（服务器、SSH、CI）上也能跑，启动也快；装完包 claude_tool.exe 一样使。list 和 model 收 --json，方便脚本接；go 的序号就是左栏那个序号，--dry-run 先看命令再跑。模型这边：每本工作区可以绑一个预设，开会话时经 --settings 把环境变量注进去，全局 settings.json 一个字节不动，没绑的 CodeBuddy 就用它自带的模型；启动时后台体检当前预设连不连得上，连不上顶栏给颗提示，不弹窗；测试结果记了档，预设没改就不重测；预设还能整份复制、导入导出。修了两处：新建工作区文件夹点完没反应、要手动刷新列表；切工作区时顶栏的模型名不跟着变。",
    "claude": "2.1.150",
    "windows": {
      "file": "ClaudeLauncher-0.6.0-Setup.exe",
      "size": 10393806
    },
    "linux": null,
    "macos": null
  },
  {
    "version": "0.5.0",
    "date": "2026-10-09",
    "notes": "这一版的主角是 CodeBuddy。启动器不再只认 claude：右栏可以按每一本工作区选「claude 还是 CodeBuddy Code」，模型预设、版本检查、装法路线都各走各的档位（CodeBuddy 不提供一键安装）。两档还能共享记忆——项目根目录放一份 AGENTS.md，两条路开会话时都会读它。顺带把插件装上：插件有清单、能打成 zip 导入，主窗留好了挂载点，「小说工作台」是第一个能用的内置插件。另修两处：顶栏提示收起后白边没回收；带空格的路径被 cmd /k 劈错。",
    "claude": "2.1.150",
    "windows": {
      "file": "ClaudeLauncher-0.5.0-Setup.exe",
      "size": 10361977
    },
    "linux": null,
    "macos": null
  },
  {
    "version": "0.4.0",
    "date": "2026-09-24",
    "notes": "主窗整个重做：左边多出一列工作区导航，右边是详情区——工作区那些动作（改名、搬迁、上下挪、删交接文档）原来挤在底下一行里，现在都归到右栏，地方宽裕、也好找。设置从一个弹窗搬进独立窗口，左边分四页（模型／工作区／行为开关／关于），「关于」那页还多了一颗「检查更新」，不用等启动。底下那个「自动查启动器新版」的勾去掉了——现在每次启动自己查，查到就在顶栏给你一颗按钮。另外修了一批版式：页面四边的空档原来有三套数（20／16／14）在混用，左栏和右栏各自凸出去 6 像素，现在统一成 20；右栏几块原来整体错位（日常动作那三个按钮把「管理」那排和插件区挤到右半栏，宽度从 604 压到 339，最宽状态那颗「删交接文档」直接被裁掉看不见），现在各占一行、各归其位。窗口最窄宽度跟着右栏实测重算（713 → 804），最小高度不变。",
    "claude": "2.1.150",
    "windows": {
      "file": "ClaudeLauncher-0.4.0-Setup.exe",
      "size": 10286761
    },
    "linux": null,
    "macos": null
  },
  {
    "version": "0.3.0",
    "date": "2026-09-20",
    "notes": "顶栏那颗「有新版」不再只是把你送去官网，点开就是升级：先看你这份 claude 当初是哪条路装的（winget / Homebrew / npm / 官方脚本），把那条对的升级命令填好、预选上，其余每条都写明「不是这条装的，选它会再装一份」——认不出来就不替你选。另外多了一条装法「便携版 Node + npm」：机器上连 Node 都没有时，它把官方那个 Node 便携包整个下到 ~/.claude_tool/node 里，再用它自带的 npm 装 claude，不动系统 PATH。最后修了底下四个勾选框没对齐。",
    "claude": "2.1.150",
    "windows": {
      "file": "ClaudeLauncher-0.3.0-Setup.exe",
      "size": 10242935
    },
    "linux": {
      "file": "ClaudeLauncher-0.3.0-linux-x86_64.tar.gz",
      "size": 13832425
    },
    "macos": null
  },
  {
    "version": "0.2.1",
    "date": "2026-09-20",
    "notes": "修了「帮我装 claude」那个面板：撞上官方那个地址的地区限制、拿回来的是一张网页时，不再把它当脚本喂给解释器，而是直接告诉你去挂代理、或者换 winget / npm 那两条路。",
    "claude": "2.1.150",
    "windows": {
      "file": "ClaudeLauncher-0.2.1-Setup.exe",
      "size": 10236707
    },
    "linux": {
      "file": "ClaudeLauncher-0.2.1-linux-x86_64.tar.gz",
      "size": 13827653
    },
    "macos": null
  },
  {
    "version": "0.2.0",
    "date": "2026-09-20",
    "notes": "没装 claude 时能开个面板挑一种装法装上；启动器自己也认得出有没有新版，点一下就把安装包下下来、问一句再打开。",
    "claude": "2.1.150",
    "windows": {
      "file": "ClaudeLauncher-0.2.0-Setup.exe",
      "size": 10234495
    },
    "linux": {
      "file": "ClaudeLauncher-0.2.0-linux-x86_64.tar.gz",
      "size": 13825319
    },
    "macos": null
  },
  {
    "version": "0.1.0",
    "date": "2026-09-19",
    "notes": "第一个能转发出去给人装的版本。",
    "claude": "2.1.150",
    "windows": {
      "file": "ClaudeLauncher-0.1.0-Setup.exe",
      "size": 10145146
    },
    "linux": {
      "file": "ClaudeLauncher-0.1.0-linux-x86_64.tar.gz",
      "size": 13787980
    },
    "macos": null
  }
];
