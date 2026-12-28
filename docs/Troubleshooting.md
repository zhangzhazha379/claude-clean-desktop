# 安装与使用排错手册

[返回首页](../README.md) · [网络配置](../network/README.md) · [提交问题](https://github.com/zhangzhazha379/claude-clean-desktop/issues)

**先不要卸载 Docker、删除卷或重置网络。** 双击项目目录里的 `Check.cmd`，它只检查本机，不安装软件、不启动桌面、不把报告发送到网上。新电脑第一次检查时，显示缺少 Python、Docker、虚拟环境或完成标记很正常。此时直接双击 `Install.cmd`。

### 根据现象定位

| 遇到的问题 | 去这里 |
| --- | --- |
| 双击没有反应、系统不支持、缺少文件、权限不足 | [E01 环境检查](#e01) |
| 官网下载失败、SSL/TLS、哈希或发布者错误 | [E10 下载和签名](#e10) |
| 电脑有 Python 还提示需要安装、虚拟环境错误 | [E20 解释器](#e20) |
| pip 一直重试、找不到对应版本、模块无法导入 | [E21 项目依赖](#e21) |
| 虚拟化、WSL 过旧、0x80370102、0x800701bc | [E30 虚拟化与 WSL](#e30) |
| 已经装完 WSL 却没继续、要求重启 | [E31 重启恢复](#e31) |
| Docker 安装失败、装完找不到程序 | [E32 Docker 安装](#e32) |
| Docker 一直 Starting、管道不存在、Linux 引擎未就绪 | [E33 Docker 引擎](#e33) |
| 端口冲突、已有同名容器、卷不全、配置不一致 | [E40 端口和配置](#e40) |
| C# 编译报错、文件被占用 | [E41 管理器编译](#e41) |
| failed to solve、拉取超时、空间不足 | [E50 镜像构建](#e50) |
| 桌面、网络、剪映或备份异常 | [运行时排错](#runtime) |
| 还是解决不了 | [反馈模板与隐私](#report) |

### 怎么看报错

- **窗口中最后一行不一定是原因。** 往上找第一次出现的失败行。例如最底下是 `E40–E50`，上面有 `[E50]` 和 `failed to resolve source metadata`，就按 E50 处理。
- 安装进度摘要在 `.setup\setup.log`，只有步骤、时间和失败阶段。pip、系统安装器和 Docker 输出的具体错误以窗口为准。
- 以下命令只在需要排查时使用。在资源管理器打开有 `Install.cmd` 的目录，在地址栏输入 `powershell` 并回车，即可在该目录打开 PowerShell。命令块里每行都是单独一条命令。
- 修好以后仍在原目录重新运行 **Install.cmd**。已通过检测的 Python 和 Docker 会被复用。构建步骤会再次执行，能否复用缓存取决于 Docker。

<a id="e01"></a>
## E01　启动、系统和目录

**双击后闪退或找不到 Bootstrap.ps1**

1. 确认下载的是完整 ZIP，右键「全部解压」，不能在压缩包预览窗口里双击脚本。
2. 请将完整目录放在自己的本地可写磁盘上。优先使用短路径，避开只读网络共享、临时目录、同步占位文件和系统目录。不要只移动 `Install.cmd`。
3. 如需保留窗口，按上面的说明打开 PowerShell，运行 `.\Install.cmd`。若脚本被组织策略拦截，请联系管理员核验来源和策略。无需全局修改 PowerShell 策略或关闭安全软件。
4. 只能运行一个安装器。若报 `install.lock` 被占用，回到原安装窗口查看进度。文件存在不代表仍被锁定。

**系统不满足条件**

- 按 `Win + R`，输入 `winver`，确认 Windows 版本。打开「设置 → 系统 → 系统信息」，检查是否为 x64。Windows 10 最低识别版本为 22H2，Windows 11 最低识别版本为 23H2。请使用 Docker 仍支持的 Windows 版本。
- 系统缺少 Edge 时从 [Microsoft Edge 官网](https://www.microsoft.com/edge/download) 安装或修复。缺少 .NET 时检查 [Microsoft .NET Framework](https://dotnet.microsoft.com/download/dotnet-framework) 和 Windows 更新。
- 台式机或笔记本显示虚拟化被禁用，请转到 [E30](#e30)。

<a id="e10"></a>
## E10　官网连接、下载或签名校验

| 原始报错 | 可能的原因 | 建议顺序 |
| --- | --- | --- |
| `curl (6)` | 服务器名称无法解析 | 浏览器打开对应官网，检查 DNS 与网络登录页 |
| `curl (7)`、`(28)` | 无法建立连接、请求超时 | 确保安装时网络稳定，检查组织网络是否允许访问，稍后重试 |
| `curl (35)`、`(60)`、`unexpected EOF` | TLS 握手中断或证书链不可信 | 检查日期、时间、Windows 更新、证书及 HTTPS 代理。不要跳过证书验证 |
| SHA-256 不匹配 | 缓存不完整、下载了其他版本或内容被替换 | 不要运行该文件。核对文件名、版本和官网来源，将有问题的文件移出缓存后重新下载 |
| 无法校验发布者 | 文件没有有效签名、签名主体不同，或系统暂时不能验证证书 | 右键文件 → 属性 → 数字签名。核对发布者，确认签名有效再重试 |

**在另一台联网电脑下载后拷过来也可以。** 只从下列官网获取文件，放入与 `Install.cmd` 同级的 `.setup` 文件夹，名字保持如下。仅在相应组件缺失时才使用这些文件，安装器仍会再次验证。

| 安装包文件名 | 官方下载 | 预期数字签名 |
| --- | --- | --- |
| `python-3.12.10-amd64.exe` | [Python 3.12.10 x64](https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe) | Python Software Foundation |
| `Docker Desktop Installer.exe` | [Docker Desktop x64](https://desktop.docker.com/win/main/amd64/Docker%20Desktop%20Installer.exe) | Docker Inc |

Python 安装文件的 SHA-256 为 `67B5635E80EA51072B87941312D00EC8927C4DB9BA18938F7AD2D27B328B95FB`。Docker 安装包使用滚动版本，按数字签名验证。预备两个安装包并不等于可以完全离线构建，后面的 pip、基础镜像和应用软件仍需要相应来源。

<a id="e20"></a>
## E20　Python 3.12 与虚拟环境

**装了 Python 3.13 或 3.14，为什么还装 3.12？** 项目使用 3.12 x64 及与之相配的二进制依赖。其他版本可以继续使用。安装器只为当前用户按需补装，不需要你手动编辑 PATH。

若提示虚拟环境创建失败，先关闭管理器、控制面板和占用本目录的终端。检查磁盘及写入权限。若电脑已有不完整的 3.12，可用 [Python 官方安装程序](https://www.python.org/downloads/release/python-31210/) 的 Modify 或 Repair 补齐 Tcl/Tk、pip 与标准库。

```powershell
.\.venv\Scripts\python.exe -I -c "import sys, struct, tkinter, ensurepip, ssl; print(sys.version, struct.calcsize('P')*8)"
```

正常显示 3.12.x 和 64。若 `.venv` 尚未创建，先运行 `Install.cmd`。安装器遇到不可用的项目环境会把它保留为 `.venv.saved-…` 后再建新的。不要把别人的虚拟环境直接拷到新电脑。

<a id="e21"></a>
## E21　pip 下载或模块导入失败

**先看最早一条警告。** 如果先出现 SSL、超时或 `Could not fetch URL`，最后出现 `No matching distribution found`，也可能只是下载源不可达。请先检查 [PyPI](https://pypi.org/) 和 `files.pythonhosted.org` 的访问，确认当前网络能够下载 Windows x64 的 wheel 文件。

```powershell
.\.venv\Scripts\python.exe -I -m pip --version
.\.venv\Scripts\python.exe -I -c "import PIL.Image, psutil, win32gui, win32event; print('OK')"
```

能输出 `OK` 才说明项目解释器可加载这些依赖。若 Python 架构不符或企业镜像没有指定版本，请让管理员同步 [requirements.txt](../requirements.txt) 中的准确版本。不要下载陌生网站的 DLL。

**可以预下载依赖。** 在另一台装有 Python 3.12 x64 且可以联网的 Windows 电脑上，在同版项目目录执行

```powershell
py -3.12 -m pip download --only-binary=:all: --dest .\wheels -r .\requirements.txt
```

把整个 `wheels` 文件夹放入目标电脑的 `.setup`，形成 `.setup\wheels\若干文件.whl`，重跑 `Install.cmd`。安装器发现这个文件夹时仅从本地装包。若想恢复在线安装，把该文件夹移出 `.setup`。只使用可信的文件来源。

<a id="e30"></a>
## E30　虚拟化与 WSL

1. 打开「任务管理器 → 性能 → CPU」，检查虚拟化。若显示「已禁用」，按电脑厂商文档进入 BIOS/UEFI 开启 Intel Virtualization Technology、VT-x 或 AMD SVM。若在虚拟机内，请向平台管理员确认支持嵌套虚拟化。
2. 系统组件的安装可能弹出 Windows 管理员授权。核对是 Windows 自带的 WSL 后再决定是否同意。没有权限时需要设备管理员帮助。
3. 在 PowerShell 检查

```powershell
wsl.exe --version
wsl.exe --status
```

WSL 2 后端需要 WSL 2.1.5 或更高版本。没有自行安装的 Ubuntu 不影响本项目。若系统只显示帮助、没有版本信息，请按 [微软 WSL 安装指南](https://learn.microsoft.com/windows/wsl/install) 更新 Windows 和 WSL。

| 提示 | 处理方法 |
| --- | --- |
| `0x80370102` | 检查虚拟化和 Windows「虚拟机平台」组件是否已启用，然后重启 |
| `0x800701bc` 或 `WSL needs updating` | 运行 `wsl.exe --update`，等待成功后重启 Docker Desktop |
| Microsoft Store 不可用 | 在组织允许时参考微软文档使用 `wsl.exe --update --web-download` |
| 已安装 Docker 但无法使用 WSL | 先按以上方法处理 WSL，再手动打开 Docker Desktop 检查状态。安装器会保留现有 Docker 后端设置 |

<a id="e31"></a>
## E31　需要重启或安装提示 3010

保存所有工作 → 通过 Windows「开始 → 电源 → 重启」正常重启 → 登录同一个 Windows 账号 → 打开原目录 → 再次双击 `Install.cmd`。安装器不会强制重启，不会注册长期自启动。

如果反复提示重启，请查看 Windows 更新是否仍等待完成，并按 E30 检查 WSL 和虚拟机平台。退出 Docker Desktop 前请先保存其他容器中的工作。

<a id="e32"></a>
## E32　Docker Desktop 安装失败

- 在开始菜单查找 Docker Desktop。仅装 `docker.exe` 命令行工具、Docker Engine 远程客户端或其他容器产品不足以提供本项目所用的本机 Linux 引擎。
- 支持 `%LOCALAPPDATA%\Programs\DockerDesktop` 和 `%ProgramFiles%\Docker\Docker`。自定义目录需要把该安装下的 `resources\bin` 放入 PATH，同时具备 `Docker Desktop.exe` 和对应 CLI。
- 如果安装程序报冲突，先检查是否已有系统级或当前用户级安装。已有重要卷时不要直接卸载。先按 [Docker 官方安装说明](https://docs.docker.com/desktop/setup/install/windows-install/) 核对版本及安装类型。
- 手动启动一次 Docker Desktop，自行阅读首次启动条款。公司或受管设备请确认使用许可。企业限制安装时请联系管理员。

<a id="e33"></a>
## E33　Docker 引擎等待超时

确认 Docker Desktop 状态已变为 Running，并使用 Linux containers。若菜单显示「Switch to Linux containers…」，说明当前处于 Windows 容器模式。切换前保存其他容器的工作，再通过 Docker Desktop 菜单切换。

```powershell
docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format '{{.OSType}}'
docker compose version
```

第一条应该输出 `linux`，第二条显示 Compose 版本。若刚安装后当前窗口找不到 `docker`，重新打开 PowerShell。也可以直接运行 `Check.cmd`，它会寻找默认目录。若报 `pipe not found`，请检查 Docker 是否仍在启动、是否有许可弹窗或 WSL 更新提示。不要把 Docker 服务暴露到公网，也不需要开启无加密 TCP 端口。

<a id="e40"></a>
## E40　端口、容器和网络配置冲突

**情况一　端口已经被占用**

```powershell
Get-NetTCPConnection -LocalPort 3000,3001,3002,3003 -State Listen -ErrorAction SilentlyContinue |
    Select-Object LocalPort,OwningProcess
docker --host npipe:////./pipe/dockerDesktopLinuxEngine ps -a --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
```

第一条列出正在监听的进程编号。用任务管理器「详细信息」核对 PID 和程序名称。第二条列出 Docker 项目，已停止的容器也可能保留端口分配。先保存工作，再从原程序或原管理器正常停止。不要按照不认识的 PID 强制结束进程。

如果是已有 GoldCage 或旧版管理器使用了 3000–3003，**仅停止容器可能仍不足以释放配置中的端口**。先为旧环境做备份并向原项目核对迁移步骤。此版本不会接管来源不明的容器，也不会自动重新分配四个内置编号。可在另一台空闲电脑部署，保留旧电脑环境。

**情况二　同名项目、卷不全、容器归属不符**

- 在 Docker Desktop 查看 `ccdclassic`、`ccdlab`、`ccdcrown`、`ccdstudio` 是否已存在。确认自己是否误开了重复解压的目录。
- 优先回到第一次成功部署的原目录检查。里面的 `INITIALIZED` 与 `ClaudeManager/data` 是本机登记信息。不要通过手工创建空标记接管现有卷。
- 若卷已缺失，停止进一步写入。保持现有卷原状，从自己可信的完整备份恢复到新端口。

**情况三　JSON、Compose 或网关配置不一致**

检查 `network/proxy.local.json` 中端口是否为数字，JSON 必须用英文双引号，末项不能带逗号。需要指定隧道时还要填写 `wireguard.local.json`。不要直接修改已生成的 `compose.yaml` 来跳过校验。先还原原有配置。模板变更和本机网关目录详见[网络说明](../network/README.md)。

<a id="e41"></a>
## E41　管理器编译失败

1. 从系统托盘退出管理器，仅关闭主窗口可能仍有托盘进程。关闭正在操作项目的面板。
2. 确认项目在本地可写目录中，检查是否被其他程序锁定。若企业终端防护拦截了编译，请按组织流程申请核验，不要关闭防护。
3. 运行下面的只读检查。应显示 `True`。若没有编译器或 WPF 引用，请修复 .NET Framework 4.8 后再运行安装器。

```powershell
Test-Path "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
```

<a id="e50"></a>
## E50　镜像构建和拉取失败

先看失败行里的服务器名称。安装目录里的代理 JSON 通常只影响启动后的桌面。

| 失败点 | 说明 | 可以做什么 |
| --- | --- | --- |
| `lscr.io/linuxserver/webtop`、`load metadata` | 无法获取基础镜像 | 确认 Docker Desktop 的代理、DNS 和网络策略可以访问 lscr.io 及其镜像存储 |
| Debian 仓库、`apt-get update` | 容器构建阶段无法取得依赖 | 检查构建网络、时间和软件源可用性。网络临时波动时稍后重试 |
| `downloads.claude.ai`、`dl.google.com` | 应用包或签名密钥下载失败 | 检查官方服务与网络。出现签名或指纹不符时停止，等待可信的项目更新 |
| `ghcr.io/sagernet/sing-box` | 网关镜像拉取失败 | 检查 GitHub Container Registry 访问。默认网络也需要该镜像 |
| `no space left on device`、磁盘写入失败 | 系统临时目录或 Docker 数据盘空间不足 | 检查 Docker Desktop → Settings → Resources 的磁盘位置和限制，再按下方命令查看用量 |
| `exit code 137` 或 Docker 进程意外退出 | 可能内存不足或进程被中止 | 保存工作并关掉不用的桌面和大型程序，再检查 Docker 或 WSL 的资源限制 |

只读检查磁盘空间及 Docker 占用

```powershell
Get-PSDrive -PSProvider FileSystem | Select-Object Name,Free,Used
docker --host npipe:////./pipe/dockerDesktopLinuxEngine system df
```

若希望单独确认拉取步骤，可执行下面两条。**会下载镜像并占用磁盘**，不会启动桌面。先确认网络和可用空间。

```powershell
docker --host npipe:////./pipe/dockerDesktopLinuxEngine pull lscr.io/linuxserver/webtop:debian-xfce
docker --host npipe:////./pipe/dockerDesktopLinuxEngine pull ghcr.io/sagernet/sing-box:latest
```

修复后重跑 `Install.cmd`。构建进度看似长时间停住时，先查看 Docker Desktop 的 Builds 页面。不要因为拉取失败而删除现有卷或执行全局清理。

<a id="runtime"></a>
## 已经安装好，使用时出了问题

### 显示「未创建」或「部分运行」

「未创建」表示模板已准备好，第一次点「启动」才创建桌面。若显示「部分运行」，先等初始化完成再刷新。若仍然不变，打开 Docker Desktop 的 Containers，检查该套项目下的 `net` 和 `desktop` 是否同时运行。先保存工作，再从管理器单独停止和重新启动这一套。

### 桌面白屏、拒绝连接或只看到 Linux 桌面

以 3003 为例，在桌面运行时检查

```powershell
Test-NetConnection 127.0.0.1 -Port 3003
```

- `TcpTestSucceeded : True` 表示端口可连接。尝试在 Edge 打开 `http://127.0.0.1:3003/`；若能看到 Linux 桌面，双击其中的 Claude 启动图标。
- `False` 时检查端口和 Docker 项目状态。若使用了专用出口，先核对网关；不要为了排错把端口映射到公网。
- 本机端口正常只说明查看窗口能连接，不代表 Claude 已登录或联网成功。客户端要求验证账号时请按照官方提示处理。

### 为什么两套桌面查到的 IP 相同

新建桌面分开的是存储和容器。默认网络可能共用电脑出口，自建桌面还会沿用 3001 的网络选项。若你要求不同出口，需自备不同上游并在首次安装前分别配置。管理器的「比对地址」只用于核对，不会替你换 IP。

若两项检测都失败，先查看代理软件能否联网、端口是否为 SOCKS5、Docker 能否连接 `host.docker.internal`，以及 Cloudflare 和 ipify 是否可达。不要为此关闭防火墙或把本地代理向公网开放。只有一项返回时不能确认两项一致。

### WireGuard 已连接，但 3002 或 3003 打不开

1. 确认网卡别名、网卡本地 IPv4、预期公网 IPv4 与自己的配置相符。三个字段不能照抄示例。
2. 双击 `WireGuard.cmd`，确认两个端口通过核验，并保留转发窗口。转发只服务于已配置的桌面，默认不运行。
3. 如提示端口占用，检查 18652、18653 是否已由另一份转发脚本使用。关闭旧的转发前先停止相应桌面。
4. 如果出口与预期不同，先检查自己的隧道、网关及网络提供方。切勿在公开反馈里粘贴密钥、二维码或完整公网地址。

### Claude 看不到剪映工具

- 确认使用管理器启动的 3000 或 3003 客户端。独立网页、3001、3002 和自建桌面没有对应的控制面板。
- 在容器内完全退出 Claude 客户端，再从管理器重新打开对应桌面。检查工具列表里的 `windows-studio` 和 Windows 端面板是否连接。
- 若提示现有配置冲突，系统会保留原文件。先做备份，检查原有 MCP 配置，避免直接删除登录资料。
- 看到工具不等于允许执行。Windows 上需要手动确认此次授权，断开、暂停或过期后需再次授权。

### 素材目录选不了或无法提取画面

把允许使用的测试片放进 `%USERPROFILE%\Documents\ClaudeStudio` 下的一个实际子目录。从面板「常用位置」进入，不选盘符根目录、网络共享、快捷方式、目录联接或符号链接。若列表中仍保留父目录，先移除父目录再授权子目录。

```powershell
Get-Command ffmpeg.exe,ffprobe.exe
ffprobe.exe -version
```

两个程序应位于同一个 bin 目录。若选择默认固定路径而没有改 PATH，可在 `C:\Program Files\ffmpeg\bin` 直接确认两个文件都存在。更改 PATH 后完全退出授权面板和管理器再打开。文件格式或编码不受支持时，先用一个可播放的本地 MP4 做对照。

### 剪映无法操作、鼠标没有响应

确认不是「仅查看素材」模式。手动把剪映切到前台并关闭遮挡的弹窗，要求 Claude 重新读取一次当前编辑器画面。切换窗口、移动面板或画面过期后旧坐标可能被拒绝。不要反复盲点。若应用安装在非默认目录，检查 [StudioLink/host.py](../StudioLink/host.py) 中的 `apps` 路径。保持普通用户权限，不要为了点击而关闭系统安全功能。

### 备份或恢复被拒绝

- 备份前必须是真正「已停止」的桌面，不能是一套从未启动的模板。备份期间不要重新打开原桌面。
- 选本机磁盘上包含 `manifest.json` 的那一层，确认五个 `.tar.gz` 文件都在。若校验失败，重新从可信来源复制完整目录。
- 恢复必须使用新端口。若恢复中断，不要手动移除 `RESTORING` 或覆盖卷。先保留现场，再选择另一个空闲端口。详细步骤见[备份和换电脑](../README.md#备份和换电脑)。

<a id="report"></a>
## 如何反馈问题

如果还不能解决，可在 [GitHub Issues](https://github.com/zhangzhazha379/claude-clean-desktop/issues) 提交下面这些信息。问题和截图可能公开，先去掉真实姓名、路径、IP、个人账号、登录码、代理凭据、医疗内容和素材画面。

```text
安装包版本或下载日期：
Windows 版本和 x64 架构：
第一次安装 / 从旧版更新：
失败阶段（例如 6/7）与错误编号：
第一条错误原文（已脱敏）：
Check.cmd 的 Python / WSL / Docker 结果：
涉及的桌面编号与网络模式（不填实际 IP）：
已尝试过的处理：
预期表现和实际表现：
```

请勿提交整个安装目录、卷备份、.env、代理 JSON、Docker 完整检查输出或未脱敏日志。
