#!/bin/bash
set -e

#=========================================================
# WSL2 下 WireGuard 客户端一键部署脚本 (Docker)
# 支持 IPv4 通 VPS 内网, 外网不受影响, 支持二维码导入手机
#=========================================================

CONFIG_DIR="$HOME/wireguard-client"
mkdir -p "$CONFIG_DIR"

echo "==> 生成 WireGuard 客户端配置文件..."
cat > "$CONFIG_DIR/wg0.conf" <<'EOF'
[Interface]
Address = 10.200.200.2
PrivateKey = +B9xxQezKGEHykLBDur3AvelzKbt6YlvjKdjD3zFmmY=
ListenPort = 51820
DNS = 223.5.5.5

[Peer]
PublicKey = lUCDiw2J0R43Vn3VrjCrMGUnjYaj5OaL8rL7P+D6+kA=
PresharedKey = rQfidmfFA/hPdqZT37dyHKfn2kST67n/K3szE+boM+U=
Endpoint = 39.106.223.120:51820
AllowedIPs = 10.200.200.0/24
PersistentKeepalive = 25
EOF

#=========================================================
# 删除旧容器
#=========================================================
if [ "$(docker ps -aq -f name=wireguard-client)" ]; then
    echo "==> 删除已有的 wireguard-client 容器..."
    docker rm -f wireguard-client
fi

#=========================================================
# 启动 WireGuard 客户端容器
#=========================================================
echo "==> 启动 WireGuard 客户端容器..."
docker run -d \
  --name wireguard-client \
  --cap-add=NET_ADMIN \
  --privileged \
  -v $CONFIG_DIR:/config/wg_confs \
  -v /lib/modules:/lib/modules \
  --network host \
  ghcr.io/linuxserver/wireguard:latest

sleep 5

echo "==> WireGuard 客户端启动完成"
echo "==> 客户端配置文件路径: $CONFIG_DIR/wg0.conf"
echo "==> 如果需要二维码导入手机，可安装 qrencode 并执行:"
echo "   qrencode -t ansiutf8 < $CONFIG_DIR/wg0.conf"
echo "==> 注意：AllowedIPs 只包含 VPS 内网，外网不受影响"
