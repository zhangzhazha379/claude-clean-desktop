# Claude Clean Desktop

在 Windows 上用一个桌面管理器运行多套独立的 Claude 桌面。底层来自 [jidouqie 的 GoldCage（金丝笼）](https://github.com/jidouqie/goldcage)，仓库已包含[上游源码](upstream/goldcage)、管理器、地区配置、剪映工具和安装程序。无需另外克隆 GoldCage。

**Required Notice: Copyright 2026 jidouqie (https://github.com/jidouqie)**

GoldCage 采用 [PolyForm Noncommercial 1.0.0](LICENSE)。请遵守原作者的非商业使用限制。详见[来源及许可](NOTICE.md)。本项目与 Anthropic 无隶属关系。

## 第一次使用

1. 准备 Windows 10/11 x64、Microsoft Edge、[Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/) 和 [Python 3.12 x64](https://www.python.org/downloads/windows/)。使用默认安装路径，Python 保留 pip、venv、Tcl/Tk 和启动器。启动 Docker Desktop，等待 Linux 容器引擎就绪。系统需要 .NET Framework 4.8，预留充足磁盘空间。
2. 在 GitHub 选择 **Code → Download ZIP**，完整解压到可写的固定目录，例如 `D:\ClaudeClean`。请勿在压缩包中直接运行。3000–3003 端口须空闲。
3. **默认使用 Docker 常规网络**，不会自动创建独享 IP 或更改 VPN。如需代理，请先看[网络配置](network/README.md)，按自己的网络填写。
4. 双击 **Install.cmd**。安装器创建独立 Python 环境，编译管理器，生成四套配置，构建 Linux 桌面镜像并打开管理器。首次构建会联网下载依赖，需要访问镜像仓库、软件源和 Claude 官方下载服务。安装失败可查看窗口中的错误，修复后重试。
5. 在管理器点 **打开**。首次只启动选中的一套，每套分别创建五个数据卷。等待桌面就绪，确认网络后用自己的账号登录。以后双击 **Start.cmd**。

首次安装不要求提供 API 密钥、浏览器 Cookie 或 GitHub 令牌。Claude 服务的可用性、登录验证及订阅要求由服务提供方决定。

## 选择桌面

| 入口 | 默认用途 | 容器时区和语言 | 本机操作 |
| --- | --- | --- | --- |
| 3000 | 剪映基础工作台 | 台北 · 繁体中文 | 需手动授权 |
| 3001 | Lab 独立桌面 | 纽约 · 美式英文 | 无 Studio 工具 |
| 3002 | Crown 独立桌面 | 洛杉矶 · 美式英文 | 无 Studio 工具 |
| 3003 | Studio 剪映工作台 | 洛杉矶 · 美式英文 | 手动授权，可从托盘暂停 |
| 3100–3999 | 在管理器新建 | 洛杉矶 · 美式英文 | 无 Studio 工具 |
| 独立网页 | 单独的 Edge 用户配置 | 使用 Windows 设置 | 无 Studio 工具 |

这些是固定模板，不会按 IP 自动定位。要修改地区可在首次安装前调整 [provision.py](ClaudeManager/backend/provision.py) 中的地区映射。新增桌面沿用 3001 的网络选项。独立网页在 Windows 上运行，没有 Docker 隔离。

**日常管理**　在每行可以打开、停止和手动检测出口。检测会请求 Cloudflare 与 ipify。更多菜单支持改名、备注、归档和备份。停止会保留文件和登录，归档只隐藏入口。备份需先停止桌面，恢复会写入新桌面。备份是未加密的，可能含登录信息，只恢复自己的可信备份。升级容器内软件可使用 GoldCage 桌面的更新工具。

## 剪映和素材

- 需要本机安装剪映专业版。使用媒体信息和抽帧功能需要把 FFmpeg 与 ffprobe 放入 PATH 或 `C:\Program Files\ffmpeg\bin`。可选的 Photoshop 与 Premiere 路径见 [StudioLink/host.py](StudioLink/host.py)。
- 将可分享的素材放在个人文件夹下的 `Documents\ClaudeStudio` 内。建议为每个任务建立单独的子文件夹。只勾选本次需要的目录。
- 打开 3003 并登录 Claude，点击「3003 本机控制」，选择「仅查看素材」「剪映和素材」或「全部编辑器」和 15–120 分钟的时限，再手动确认。3000 使用自己的授权面板。若客户端刚注册工具后未显示，退出容器内 Claude 再重开。
- 先试一句“列出本次授权目录里的视频，告诉我时长，暂时不要操作剪映”。完成后点暂停。授权前不会自动开启 Windows 控制。
- 开启编辑器操作后，工具能查看窗口和模拟鼠标、快捷键，可能改动真实工程。先保存工作，关闭无关敏感内容。文件名、预览和窗口画面可能发送给 Claude，请先确认授权并脱敏。

## 隔离边界

桌面服务只发布到 127.0.0.1，各自持有配置、技能、桌面、下载和代码卷，不会挂载 Windows 用户目录或 Docker 套接字。其他本机程序仍可能访问桌面端口，请勿向公网转发，也不要在不可信的共享电脑上运行。Docker 容器共享宿主资源，默认网络可访问局域网。上游使用 --no-sandbox 启动部分应用，容器内钥匙环支持自动解锁。请勿把它当作运行恶意软件的安全沙箱。

新装包不含个人资料。已经使用过的桌面会持久保存数据，仅卸载管理器或删除目录不会删除 Docker 卷。请从仓库下载干净的源码包分发，不要分享使用中的安装目录、私有配置、数据卷或备份。

## 开发与排错

- 源码位于 [ClaudeManager](ClaudeManager)、[GoldCage-Studio](GoldCage-Studio)、[StudioLink](StudioLink)、[CrownLA](CrownLA)、[地区镜像](maintenance/region) 和 [GoldCage](upstream/goldcage)。四个启动器共用 [部署逻辑](setup_desktops.py)。
- 安装失败时先检查 Docker Desktop 的 Linux 引擎、网络、可用空间和端口。已有同名资源会阻止首次安装，避免覆盖。切勿为了重试而删除已有卷。
- 安装后在仓库根目录运行 `.venv\Scripts\python.exe -B verify.py`。检查使用临时目录，不启动桌面或开启本机控制。
- 上游原有的 Windows 和 Mac 脚本仅作为源码保留。此处的一键管理器支持 Windows x64。
