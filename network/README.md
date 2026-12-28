# 选择网络

默认使用 Docker 的常规联网方式，四套桌面可能共用公网 IP。独立 Edge 网页使用 Windows 默认网络。软件不会替你购买代理、修改系统路由或开关 VPN。

## 可选的桌面代理

在第一次运行 Install.cmd 前，把同目录的 proxy.example.json 复制为 proxy.local.json。填写自己的 SOCKS5 端口。Docker 必须能通过 host.docker.internal 访问该端口，请勿为此把代理向公网开放。未列出的桌面保持默认网络。3100–3999 沿用 3001 的选择。安装时从上游模板生成 sing-box 配置，存放在 GoldCage-Lab/private 中。不要分享这个目录。

首次启动后再次运行安装器不会覆盖已有网关或切换联网模式。配置丢失、与已生成的模板冲突时会停止。更换代理端口时先停止相应桌面，再编辑 private 中对应 JSON 的 outbounds[0].server_port 并重新打开。3001 对应 network.json，其余为端口号.json。请在登录前手动检测出口，代理可用性和实际出口取决于自己的网络。

## 可选的网页 WireGuard

关掉独立 Edge，复制 wireguard.example.json 为 wireguard.local.json，填写网卡名称、网卡本地 IPv4 和预期公网 IPv4。示例是文档占位值。需要自己先连接 WireGuard。打开时会绑定指定网卡，通过 ipify 和 Cloudflare 核验，无法核验或发现不同地址就停止。此模式单独存储 Edge 配置。不要在使用中断开 VPN。

## 让 3002 和 3003 共用自备 WireGuard

在首次安装前填写上述 wireguard.local.json，同时在 proxy.local.json 设定 `{"3002":"wireguard","3003":"wireguard"}`。可按需给 3000 和 3001 另填 SOCKS5 端口。完成安装后，先手动激活隧道，再双击 WireGuard.cmd 并保持窗口打开，然后启动对应桌面。两个本机 HTTPS 转发端口为 18652 和 18653。使用期间请保证 Docker 可以访问宿主机回环服务，勿将端口向公网开放。启动器会在打开桌面前核对网卡和容器出口。请先停止桌面再关闭转发窗口。该模式未附送 VPN 服务器或密钥。

本机文件不会出现在 Git 仓库内。请勿将使用过的整个安装目录直接打包给别人。
