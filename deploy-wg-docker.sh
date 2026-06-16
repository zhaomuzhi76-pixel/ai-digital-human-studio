#!/bin/bash
set -e

#=========================================================
# 一键部署 WireGuard Docker (国内可用)
#=========================================================

CONFIG_DIR="$HOME/wireguard-docker"
mkdir -p "$CONFIG_DIR/config"

echo "==> 安装必要依赖..."
sudo yum install -y yum-utils device-mapper-persistent-data lvm2 

echo "==> 安装 Docker CE (国内镜像源)..."
sudo yum-config-manager --add-repo https://mirrors.aliyun.com/docker-ce/linux/centos/docker-ce.repo
sudo yum makecache  || true
sudo yum install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

echo "==> 启动 Docker 服务..."
sudo systemctl enable docker
sudo systemctl start docker

#=========================================================
# 生成 docker-compose.yml
#=========================================================
echo "==> 生成 WireGuard 容器配置..."
cat > "$CONFIG_DIR/docker-compose.yml" <<EOF
version: "3.8"
services:
  wireguard:
    image: ghcr.io/linuxserver/wireguard:latest
    container_name: wireguard
    cap_add:
      - NET_ADMIN
      - SYS_MODULE
    environment:
      - PUID=0
      - PGID=0
      - TZ=Asia/Shanghai
      - SERVERURL=auto
      - SERVERPORT=51820
      - PEERS=1
      - PEERDNS=223.5.5.5
      - INTERNAL_SUBNET=10.200.200.0
    volumes:
      - $CONFIG_DIR/config:/config
      - /lib/modules:/lib/modules
    ports:
      - "51820:51820/udp"
    restart: unless-stopped
EOF
    
#=========================================================

# 启动 WireGuard Docker 
#=========================================================
echo "==> 启动 WireGuard Docker 容器..."
docker compose -f "$CONFIG_DIR/docker-compose.yml" up -d
                                                                                          
echo "==> 等待 10 秒生成客户端配置..."
sleep 10

PEER_CONF="$CONFIG_DIR/config/peer1/peer1.conf"
echo "==> 检查客户端配置文件..."
for i in {1..15}; do
    if [ -f "$PEER_CONF" ]; then
        echo "==> 客户端配置文件路径: $PEER_CONF"

        if ! command -v qrencode &> /dev/null; then
            echo "==> 安装 qrencode 用于生成二维码..."
            sudo yum install -y qrencode
        fi

        echo "==> 打印客户端二维码 (手机扫描导入)..."
        qrencode -t ansiutf8 < "$PEER_CONF"
        break
    else
        sleep 2

    fi
        
done

if [ ! -f "$PEER_CONF" ]; then
    echo "客户端配置文件尚未生成，请稍等 10-15 秒后使用:"
    echo "  cat $PEER_CONF"

fi
