<h1 align="center">Claude Clean Desktop</h1>
<p align="center"><b>在一台 Windows 电脑上管理多套 Claude 桌面</b><br>按项目分开保存登录、文件和代码。需要剪映时，再临时授权指定的 Windows 工具。</p>

<p align="center">
<a href="https://github.com/zhangzhazha379/claude-clean-desktop/archive/refs/heads/main.zip"><b>下载最新完整 ZIP</b></a> ·
<a href="#安装">安装步骤</a> · <a href="#选择桌面">选桌面</a> ·
<a href="#剪映与素材">剪映与素材</a> · <a href="#备份和换电脑">备份迁移</a> ·
<a href="docs/Troubleshooting.md"><b>遇到问题</b></a>
</p>

![Claude 环境管理器初次打开时的实际界面，包含四套未创建的桌面和一个独立网页](docs/overview.png)

**第一次用？** 下载后点「全部解压」，进入能看到 `Install.cmd` 的文件夹，双击它。安装好后先启动 **3001 Lab 桌面** 体验 Claude。要操作 Windows 上的剪映，请改用 **3003 Studio 剪映工作台**。

> [!IMPORTANT]
> 安装器会自动检测 Python、Docker Desktop 和本机 Linux 引擎，按需下载和安装软件。Windows 可能要求管理员确认或重启，Docker 可能要求本人阅读并同意条款。请自己完成这些提示。安装器不会重启电脑、替你登录 Claude 或开启剪映控制。

基于 [jidouqie 的 GoldCage（金丝笼）](https://github.com/jidouqie/goldcage) 构建，包含对应版本的[底层源码](upstream/goldcage)。感谢原作者提供 Linux 桌面、应用启动器、输入支持和网络模板。本项目由社区维护，与 Anthropic 无隶属关系。上游采用[非商业许可](LICENSE)，使用前请阅读[许可和来源](NOTICE.md)。

## 能做什么

| 想做的事 | 用哪个功能 | 使用前要知道 |
| --- | --- | --- |
| 把工作和私人资料分开 | 启动两套桌面 | 配置、登录和工作文件分别保存。两套桌面仍可能使用同一个公网 IP |
| 不想再装一台完整的虚拟机 | 用 Docker Desktop 运行 Linux 桌面 | 多套桌面复用镜像层，运行时各自消耗内存和 CPU |
| 写代码、浏览网页、使用桌面客户端 | 进入桌面后打开 Claude Desktop、Claude Code 或 Chrome | Claude Code 首次启动可能仍在下载，服务账号由本人登录 |
| 让 Claude 看素材、协助剪辑 | 使用 3003，打开「本机控制」 | 分别选择目录、权限、时限。只查看素材时不必授权操作编辑器 |
| 给不同项目选择不同网络 | 使用[网络配置](network/README.md) | 默认使用 Docker 常规联网。可选自备 SOCKS5，3002 和 3003 也支持自备 WireGuard |
| 临时做一个空白实验 | 点「新建桌面」 | 自动建议 3100–3999 内的空闲端口，首次启动创建新卷 |
| 迁移到另一台电脑 | 停止后点「备份数据卷…」 | 在另一台电脑恢复到一个新编号，原桌面保持不变 |

## 安装

### 1. 先看电脑是否支持

| 项目 | 要求与建议 |
| --- | --- |
| 系统 | Windows x64 桌面系统。优先选受支持的 Windows 11 23H2 或更新版本。安装器也识别 Windows 10 22H2。具体版本、版本支持周期及授权以 [Docker 官方要求](https://docs.docker.com/desktop/setup/install/windows-install/) 为准 |
| CPU 和虚拟化 | Intel / AMD 64 位处理器，硬件虚拟化已启用。任务管理器 → 性能 → CPU，检查「虚拟化」是否为「已启用」 |
| 内存与空间 | 建议至少 8 GB 内存，常用多套桌面建议 16 GB 或更多。建议系统盘和 Docker 数据盘预留 25 GB 以上。构建缓存、下载和备份会继续占用空间 |
| Windows 组件 | Microsoft Edge、.NET Framework 4.8、Windows PowerShell 5.1 和系统 curl。普通 Windows 安装通常已包含这些组件 |
| 需要联网 | 首次可能下载 Python 和 Docker 安装程序、Python 依赖、Linux 镜像及 Claude 与 Chrome 软件包。耗时主要取决于网络和是否已有构建缓存 |
| 端口 | 本机 3000、3001、3002、3003。安装前请确保没有其他项目占用。检查方法见 [E40](docs/Troubleshooting.md#e40) |
| 不用提前准备 | 无需事先安装 Git、GitHub 客户端、Python、Docker Desktop，也不要求 GitHub 账号、Claude API Key 或手工编辑 YAML |

Windows on ARM、Windows Server、macOS 和 Linux 暂不支持本版 Windows 管理器。仓库里的上游 Mac 脚本属于源码快照。

### 2. 下载和解压

1. 点击 **[下载最新完整 ZIP](https://github.com/zhangzhazha379/claude-clean-desktop/archive/refs/heads/main.zip)**。也可以在仓库首页选择 **Code → Download ZIP**。
2. 右键 ZIP → **全部解压**。建议使用固定的本地目录，例如 `D:\ClaudeClean` 或个人文件夹下的 `ClaudeClean`。安装后请保留这个目录。
3. 进入解压后能同时看到 `Install.cmd`、`Start.cmd`、`Check.cmd` 和 `README.md` 的那一层。不要只复制一个脚本出来。
4. **普通联网用户可以直接进入下一步。** 如果桌面必须经自己的代理上网，请先按[网络配置](network/README.md)准备本机文件。启动后再改网络类型可能与已有容器不一致。

### 3. 双击 Install.cmd

用日常使用的 Windows 账号运行即可。下面是正常的安装过程，已有的合格组件会复用。

| 屏幕进度 | 自动处理 | 你可能会看到 |
| --- | --- | --- |
| 1 / 7 检查系统 | 检查 Windows 架构、系统版本、Edge、.NET 和必要文件 | 文件未解压完整时提示 E01 |
| 2 / 7 Python | 寻找 3.12 x64，检查 Tk、venv、SSL。缺失时从 python.org 安装 3.12.10，在项目中建立 `.venv` | 已安装其他 Python 版本也可以保留，安装器不改系统 PATH |
| 3 / 7 Docker | 检查系统级和当前用户级安装。新装时检查 WSL，按需请求启用或更新，再安装 Docker Desktop 并等待本机 Linux 引擎 | 可能弹出 Windows 授权、Docker 许可或首次设置窗口。引擎启动等待约 5 分钟 |
| 4 / 7 项目依赖 | 将图像处理、Windows 控制和进程管理依赖装入项目虚拟环境 | 出现 pip 和下载进度属正常现象 |
| 5 / 7 管理器 | 核对端口、容器和卷归属，生成四套 Compose 配置，编译桌面程序 | 已有其他同名资源时会停止，避免误接旧数据 |
| 6 / 7 基础镜像 | 从随附 GoldCage 源码构建 Linux 桌面，下载桌面应用 | 首次运行最耗时。窗口里会有大量英文构建输出 |
| 7 / 7 地区和网关 | 构建台北、纽约、洛杉矶三个地区版本，拉取网关镜像，打开管理器 | 看到「环境总览」后，从一套桌面开始使用 |

**如果提示重启**，先保存工作，手动重启 Windows，在**原目录**再双击 `Install.cmd`。安装器会重新检查已完成的步骤。不要删除项目文件夹或重置 Docker。

**如何判断成功？** 管理器左下角显示 Docker 正在运行。四行显示「未创建」属于正常状态。首次点某行「启动」时才创建对应容器和数据卷。点击「使用说明」可在本地打开本页。

<details>
<summary><b>自动下载哪些文件？为什么有 Windows 授权窗口？</b></summary>

- [Python 官方 x64 安装包](https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe) 经过 SHA-256 和 Windows 数字签名验证，预期签名者为 Python Software Foundation。
- [Docker Desktop 官方 x64 安装包](https://desktop.docker.com/win/main/amd64/Docker%20Desktop%20Installer.exe) 下载后验证签名者 Docker Inc。新装使用当前用户模式和 WSL 2 后端。系统中已可用的 Docker Desktop 不会被强制升级。
- 安装 WSL 组件时可能需要管理员权限。新装路径使用 Windows 自带的 `wsl.exe`，不额外要求安装 Ubuntu。已可用的本机 Linux 引擎不会因为 WSL 版本不同被强制重配。
- 已有 Docker Desktop 但引擎启动失败时，请按 [E33](docs/Troubleshooting.md#e33) 排查。安装器不会卸载已有环境，也不会修改你当前的 Docker 上下文。
- 安装器在 `.setup` 留下下载缓存和简要步骤日志。重新使用缓存前还会检查签名。遇到校验错误不要关闭安全软件或跳过验证。
- Docker Desktop、Claude 和其他第三方软件有独立的使用条款，请自行确认。颁发者与预期不符时请取消。

</details>

## 选择桌面

| 管理器入口 | 固定时区 | 系统语言 | 适合的任务 | Windows Studio |
| --- | --- | --- | --- | --- |
| **3003 Studio 剪映工作台** | America/Los_Angeles | 美式英文 | 素材筛选、剪映协作 | 可临时授权，支持托盘暂停 |
| **3001 Lab 桌面** | America/New_York | 美式英文 | 体验 Claude、写代码、做测试 | 不注册 |
| **3002 Crown 桌面** | America/Los_Angeles | 美式英文 | 与 3003 分开保存的第二套工作环境 | 不注册 |
| **3000 剪映工作台** | Asia/Taipei | 繁体中文 | 另一套剪辑项目 | 独立的 3000 授权面板 |
| **3100–3999 自建桌面** | America/Los_Angeles | 美式英文 | 按项目扩展、恢复备份 | 不自动配置控制面板 |
| **独立网页** | 使用 Windows 设置 | 使用浏览器设置 | 只需要 Claude 网页时 | 不注册 |

桌面编号同时是本机访问端口。地区是固定模板，不会按出口 IP 自动改动，也不代表网络实际所在位置。应用界面语言仍可能受到客户端设置和账号偏好影响。

### 第一次登录与验收

1. 选 **3001 → 启动**，等待 Edge 打开一个应用窗口。窗口里是 Linux 桌面。桌面就绪后会尝试拉起 Claude；如果没有自动出现，可在桌面双击 Claude 图标。
2. 回到管理器，点该行「检测」。这会从对应容器访问 Cloudflare 与 ipify。两项结果相同表示两次请求看到相同的公网地址。若网络有指定出口要求，先核对再登录。
3. 在 Linux 桌面里用自己的账号登录。登录、验证码和服务条款需要自己处理。不要把登录凭据粘贴到 GitHub Issue。
4. 在桌面「下载」目录保存一个无隐私的测试文件，保存工作后在管理器「停止」，再「启动」。确认文件仍在。另开 3002 时不应看到这个文件。
5. 以后双击 **Start.cmd**。如果安装中断或缺少完成标记，它会转入安装流程。需要重新检查电脑时，双击 **Check.cmd**。

> **只想用网页版？** 选择「独立网页」。它在 Windows 上使用独立的 Edge 用户配置，不是 Linux 桌面。它和容器的登录、下载、网络设置可能不同。不要在网页入口里寻找剪映工具。

## 日常管理

| 入口 | 怎么用 |
| --- | --- |
| 环境总览 → 启动 / 打开 | 启动选中的桌面，或重新打开它的查看窗口。已经登录的资料保存在对应数据卷中 |
| 刷新 / 检测 | 刷新读取本机状态。检测才查询公网出口。可在「编辑名称与备注」里填写预期公网 IP，方便之后对照 |
| 停止 | 先保存工作。管理器停止这一套桌面和网关，保留数据卷。关闭 Edge 窗口或隐藏管理器不会同步停止容器 |
| 资源占用 | 查看运行中桌面及其网关的 CPU、内存和卷占用。共享镜像与构建缓存另计 |
| ··· → 环境详情 | 查看项目、端口、网络选择和检测结果 |
| ··· → 编辑名称与备注 | 可以改显示名、颜色和备注。端口和底层项目名不会跟着改 |
| ··· → 移至归档 | 停止后隐藏不常用的桌面。点击「已归档 → 移回」即可恢复显示。归档不会释放磁盘 |
| 新建桌面 | 接受推荐端口或填入空闲端口，填写名称并保存，首次「启动」时创建容器 |
| 从备份恢复 | 选择完整备份目录，指定新的空闲端口和名称 |
| 3003 本机控制 | 打开授权面板。可在管理器或托盘查看授权状态并请求暂停 |
| 网络配置目录 | 打开本地 `network` 文件夹，里面有示例和说明 |

### 多开时如何分工

例如把 3001 命名为「脚本和文案」，3002 命名为「资料研究」，3003 命名为「剪映工作台」。每一套都有自己的五个命名卷和网络容器。新建的桌面复用 3001 的网关选项，不会复制它的登录、浏览记录和文件。每套桌面容器的内存上限为 4 GB，实际占用取决于应用。内存不足时先停止不用的桌面。

**想开一个完全空白的项目**，请点「新建桌面」。**想沿用原项目的文件和登录资料**，请用「从备份恢复」。服务端仍可能要求重新登录。

## 剪映与素材

### 一次最小授权的完整示例

1. **准备素材。** 按 `Win + R`，输入 `%USERPROFILE%\Documents\ClaudeStudio` 打开安装器建立的素材目录。在里面新建 `试剪`，放一个允许分享的短片。授权范围以这个本地目录及其子目录为限，不接受整盘、网络共享或目录链接。
2. **选择桌面。** 打开 3003 并登录 Claude Desktop。管理器在启动时会尝试注册 `windows-studio` 工具。注册本身不会开启 Windows 操作权限。
3. **缩小范围。** 点「3003 本机控制」。如果列表中已有 `ClaudeStudio` 父目录，先选中它并点「移除所选」，然后「添加目录」只选 `试剪`。仅添加子目录并不会自动撤销父目录权限。
4. **先查看。** 选择「仅查看素材」和「15 分钟」，点「开启授权」，读完确认框后再同意。可向 Claude 发送下面第一条示例。
5. **再剪辑。** 在面板暂停，打开本机剪映专业版并新建一个测试工程。重新选择「剪映和素材」，确认可读目录和时间，保持剪映在前台，再发第二条示例。
6. **收回权限。** 点「暂停」，或让授权面板处于前台并按 Esc。3003 也可从管理器托盘请求暂停。核对显示已暂停后再切换到私人窗口。点击「关闭连接」可退出面板。

```text
查看这次已授权的素材目录，只列出视频文件名、时长和分辨率。
先不要提取画面，也不要操作任何编辑器。
```

```text
只把刚才选定的那一个视频导入当前剪映测试工程的素材区。
导入后检查结果并停下来。不要改时间线，不要覆盖或导出工程。
```

### 权限对照

| 授权模式 | 读取选定素材 | 预览画面 | 可以操作的窗口 |
| --- | --- | --- | --- |
| 暂停或未授权 | 否 | 否 | 无 |
| 仅查看素材 | 是 | 可提取素材帧 | 无 |
| 剪映和素材 | 是 | 素材帧、剪映画面 | 前台剪映，可改变工程 |
| 全部编辑器 | 是 | 素材帧、获准编辑器画面 | 剪映、Photoshop、Premiere |

可选时限为 15、30、60、120 分钟。3000 和 3003 分别授权。剪映运行在 Windows 主机上，容器只通过工具发起请求。面板不会自动帮你安装剪映或 Adobe 软件。

- **列目录与查看参数。** `media_list`、`media_info`、`media_frame` 用于列文件、查询参数、读取指定时间点的预览帧。查看参数和抽帧需要 [FFmpeg](https://ffmpeg.org/download.html) 与 ffprobe 在同一个 bin 目录，并加入 PATH 或放在 `C:\Program Files\ffmpeg\bin`。
- **编辑器交互。** `editor_open`、`editor_view`、`editor_mouse`、`editor_key`、`jianying_import` 用于打开、查看、输入和请求导入。不要在工具操作中途挪动鼠标或切换窗口。`studio_status` 可用于核对当前授权。
- **隐私。** 工具能读取的文件名、路径、预览帧和编辑器画面可能发送给 Claude。请确认使用授权并先脱敏。素材只读限制不阻止编辑器修改真实工程。不要让编辑器显示无关的隐私内容。先复制工程做试验。

## 网络选择

| 场景 | 首装前准备 | 启动方法 |
| --- | --- | --- |
| 跟随电脑当前网络 | 无需配置 | 直接「启动」。多个桌面可能使用同一公网地址 |
| 给指定桌面使用本机 SOCKS5 | 在 `network` 里将 `proxy.example.json` 复制为 `proxy.local.json`，只保留需要代理的编号，填入端口 | 先开自己的代理，再启动相应桌面 |
| 3002、3003 走自己的 WireGuard | 配好 `wireguard.local.json`，将指定端口的代理值设为 `"wireguard"` | 激活自己的隧道 → 双击 `WireGuard.cmd` 并保留窗口 → 启动对应桌面 |
| 仅独立网页使用 WireGuard | 只填 `wireguard.local.json` | 关闭原网页窗口并激活网卡，再打开独立网页。它会使用单独的浏览器资料目录 |

**示例**　如果 3001 使用本机 7890 端口，另外两个桌面使用已配置的 WireGuard，3000 走默认网络，`network/proxy.local.json` 可写为

```json
{
  "3001": 7890,
  "3002": "wireguard",
  "3003": "wireguard"
}
```

没有自备隧道时不要照搬上面的 WireGuard 项。代理端口只是一项示例，实际端口由本机代理软件决定。详情见[配置格式、端口和修改步骤](network/README.md)。

**区分三处网络。** 安装器下载软件时使用 Windows 网络，Docker 构建镜像时还需要 Docker 自身能访问镜像站，启动后的桌面才使用各自的网关。只改桌面代理文件无法修复 Windows 下载失败。默认模式不提供独享 IP 或断网保护。预期 IP 用于手动检测时比对，WireGuard 专用启动器另有启动前核验。普通桌面不会根据检测结果自动切换线路。

## 数据放在哪里

```mermaid
flowchart TB
    A[Windows 管理器] --> B[本机 Docker Desktop]
    A --> C[独立 Edge 网页]
    B --> D[3001 网关和桌面]
    B --> E[3003 网关和桌面]
    D --> F[3001 的五个卷]
    E --> G[3003 的五个卷]
    E -. 临时授权 .-> H[Windows Studio 面板]
    H --> I[指定素材目录和获准编辑器]
```

| 内容 | 保存位置 | 停止后 |
| --- | --- | --- |
| 账号、客户端设置、用户目录 | `home` 卷 → `/config` | 保留 |
| 技能 | `skills` 卷 → `/skills` | 保留 |
| 工作区桌面、下载、代码 | `desktop`、`downloads`、`code` → `/workspace/Desktop`、`/workspace/Downloads`、`/workspace/code` | 保留 |
| 管理器备注、最近检测结果、自建桌面模板 | `ClaudeManager/data/` | 保留，不包含在卷备份中 |
| 本机网络配置 | `network/*.local.json`、`GoldCage-Lab/private/` | 保留，不包含在卷备份中 |
| 本机浏览器配置 | `%LOCALAPPDATA%\Claude-Clean` 与 `%LOCALAPPDATA%\Claude-Clean-Web` | 保留，不属于桌面卷备份 |
| 剪映工程及本机素材 | Windows 上各应用和用户选择的位置 | 需要单独备份 |
| 安装缓存和简要日志 | `.setup/`；其中 `setup.log` 记录步骤和失败阶段 | 可用于排错，不包含完整的外部构建输出 |

## 备份和换电脑

### 备份当前桌面

1. 在容器内保存工作并退出应用，暂停 Windows 授权。在管理器点「停止」，等状态变成「已停止」。
2. 点击该行 **··· → 备份数据卷…**，选择本机磁盘中的存放目录，保持桌面停止直到结束。
3. 在新生成的 `Claude-编号-日期-标识` 文件夹查看 `manifest.json`、`home.tar.gz`、`skills.tar.gz`、`desktop.tar.gz`、`downloads.tar.gz`、`code.tar.gz`。清单记录文件大小和 SHA-256。不要拆开、单独改名或编辑文件。
4. 整个备份按敏感资料保管，建议放在加密磁盘。备份可能含登录状态且本身没有加密。不要上传至公开仓库。

### 在另一台电脑恢复

1. 在新电脑按本文安装，先确认可独立启动一套桌面。把完整备份文件夹复制到新电脑的本地磁盘。
2. 点「从备份恢复」，选择**包含清单的目录**，填写新名称和空闲端口。工具先检查文件，再写到新的数据卷。
3. 恢复后从新编号启动。核对几个重要文件、应用和登录状态，分别检查网络、Windows 素材和外部工程引用。
4. 恢复目标是自建桌面，使用自建模板及 3001 的网络选项。即便备份来自 3003，也不会获得 3003 的本机授权。资料和工具权限需要分别核对。

**分享给朋友**请直接发仓库下载链接。已有账号和历史数据的卷备份只适合本人迁移。

## 更新与移除

- **更新容器内的 Claude。** 保存工作，在对应 Linux 桌面使用上游的 `Update Claude` 工具。更新完成后退出并重新打开客户端。多套已创建的桌面需要分别检查。重新构建镜像不会自动替换现有容器。
- **从 v0.1.0 升级管理器。** 先备份已用桌面，停止它们，从托盘退出管理器和控制面板。解压新版后把新版仓库内的文件复制到原目录，保留 `ClaudeManager/data`、各桌面的 `INITIALIZED`、已生成的 `compose.yaml`、私有配置和备份。不要用会删除目标多余文件的镜像同步。双击原目录里的 `Install.cmd`，完成后用 `Start.cmd`。
- **暂时不用。** 停止桌面后移至归档，不会丢失状态。若准备移除应用，先备份和核对卷、工程、素材及本机网络配置。删除程序文件夹会丢失管理器登记信息，Docker 卷仍会保留。
- **不要把清空 Docker 当成修复方法。** Docker Desktop 的恢复出厂设置、删除数据卷或清理所有项目可能导致不可恢复的数据损失。

## 常见问题

| 症状 | 先做什么 | 详细步骤 |
| --- | --- | --- |
| 双击后窗口消失、显示系统不支持 | 确认完整解压、系统版本、Edge 和 .NET | [E01](docs/Troubleshooting.md#e01) |
| 下载超时、TLS 失败、签名不对 | 核对时间和官网连通性，保留安全检查 | [E10](docs/Troubleshooting.md#e10) |
| 已经有 Python 仍显示缺依赖 | 查看是否为 3.12 x64，区分解释器与 pip 报错 | [E20 / E21](docs/Troubleshooting.md#e20) |
| Docker 不启动或一直提示重启 | 查看任务管理器中的虚拟化、WSL 版本及 Docker 首次确认窗口 | [E30–E33](docs/Troubleshooting.md#e30) |
| 提示端口已占用、卷冲突 | 确认旧桌面、停止状态下的容器和占用进程 | [E40](docs/Troubleshooting.md#e40) |
| 编译失败、构建镜像下载中断 | 区分管理器编译与 Docker 构建阶段 | [E41 / E50](docs/Troubleshooting.md#e41) |
| 桌面打不开、出口不对、剪映无响应、备份失败 | 先双击 `Check.cmd`，再看对应场景 | [运行时排错](docs/Troubleshooting.md#runtime) |

**[打开完整排错手册](docs/Troubleshooting.md)**，包含命令、预期返回、下一步和脱敏后的问题反馈模板。

## 隔离边界

- 桌面只映射到本机 `127.0.0.1`，桌面访问端口不额外要求登录。其他本机程序仍可能访问这些端口。不要将端口转发到公网，不要在不可信的多人共享电脑上使用。
- 每套桌面的应用数据分开存放，但仍共享宿主资源。常规网络可以访问局域网。不同桌面登录同一在线账号时，服务端同步的内容仍可能相同。
- 本版默认不配置宿主机免密 SSH、任意命令执行、Windows 用户目录共享或 Docker 套接字挂载。Studio 授权与上游其他版本的 `hostrun` 是不同能力。
- 上游部分应用使用 `--no-sandbox`，钥匙环支持自动解锁。Docker 隔离有局限，请不要运行来源不明的软件或打开不可信的备份。

## 项目结构与开发检查

```text
Install.cmd / Bootstrap.ps1     统一安装入口、签名验证和系统依赖检查
Start.cmd / Check.cmd           日常启动与本机诊断
setup_desktops.py               生成 Compose、编译管理器、构建镜像
ClaudeManager/src/              C# WPF 管理器、托盘、授权状态
ClaudeManager/backend/          桌面生命周期、资源、备份恢复和出口检测
GoldCage-Lab/                   3001 启动器及网关所需配置
GoldCage-Crown/                 3002 启动器
GoldCage-Studio/                3003 启动器、注册器与授权面板
StudioLink/                     3000 及共用的 Windows 素材工具
CrownLA/                        网页入口和可选 WireGuard 转发
network/                        网络样例与操作说明
maintenance/region/             地区镜像和系统语言设置
upstream/goldcage/              GoldCage 对应提交的源码与许可
tests/ / verify.py              安装器、管理器、授权与模板检查
```

在安装目录用 PowerShell 执行以下命令。安装器测试模拟需要安装和重启的分支，部署检查使用临时目录，需要 Docker Compose 命令可用。两者均不实际重装 Docker 或启动桌面。

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tests\Bootstrap.Tests.ps1
.\.venv\Scripts\python.exe -B -X utf8 .\verify.py
```

## 许可与致谢

Required Notice: Copyright 2026 jidouqie (https://github.com/jidouqie)

上游 [GoldCage](https://github.com/jidouqie/goldcage) 采用 [PolyForm Noncommercial License 1.0.0](LICENSE)。本项目保留对应版本的源代码、许可全文及署名。商业用途请联系原作者确认授权。未重新分发上游形象图片，首页展示本项目管理器实际界面。具体快照与调整见 [NOTICE.md](NOTICE.md)。

Docker Desktop、Claude Desktop、Claude Code、Chrome、Microsoft Edge、Python、剪映及其他第三方组件分别遵循各自条款。本包不附送服务账号、订阅、代理或虚拟专用网络。
