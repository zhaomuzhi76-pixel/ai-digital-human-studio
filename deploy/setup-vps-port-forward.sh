#!/bin/bash
# setup-vps-port-forward.sh
# =====================================
# 一键设置本地端口通过 VPS 公网端口转发
# 支持多个模块：AI 图像、视频、数字人
# =====================================

# VPS 公网 IP 或域名
VPS_HOST="39.106.223.120"
VPS_USER="root"  # VPS 登录用户名
VPS_SSH_PORT=22  # 如果 VPS SSH 不是 22，请改成实际端口

# 本地端口配置 (key = 模块, value = 本地端口)
declare -A LOCAL_PORTS=(
    ["ai_image"]=8000
    ["video"]=8001
    ["digital_human"]=8002
)

# VPS 映射端口 (key = 模块, value = VPS 公网端口)
declare -A VPS_PORTS=(
    ["ai_image"]=8000
    ["video"]=8001
    ["digital_human"]=8002
)

# SSH 隧道持久化设置
SSH_OPTIONS="-N -f -o ExitOnForwardFailure=yes -o ServerAliveInterval=60 -o ServerAliveCountMax=3"

echo "=============================="
echo "开始配置 VPS 端口转发..."
echo "VPS 公网 IP: $VPS_HOST"
echo "=============================="

for module in "${!LOCAL_PORTS[@]}"; do
    LOCAL_PORT=${LOCAL_PORTS[$module]}
    VPS_PORT=${VPS_PORTS[$module]}
    
    echo "配置模块: $module"
    echo "  本地端口: $LOCAL_PORT -> VPS 公网端口: $VPS_PORT"
    
    # 检查本地端口是否已被监听
    if lsof -i:"$LOCAL_PORT" &>/dev/null; then
        echo "  ⚠️ 本地端口 $LOCAL_PORT 已被占用，请先释放"
        continue
    fi

    # 检查 VPS 是否已开通端口 (可选)
    # 可以用 nc -zv $VPS_HOST $VPS_PORT 检查
    
    # 启动 SSH 隧道
    ssh -p $VPS_SSH_PORT $SSH_OPTIONS -R ${VPS_PORT}:localhost:${LOCAL_PORT} ${VPS_USER}@${VPS_HOST}

    if [ $? -eq 0 ]; then
        echo "  ✅ 隧道启动成功"
        echo "    本地 $LOCAL_PORT -> VPS $VPS_HOST:$VPS_PORT"
    else
        echo "  ❌ 隧道启动失败"
    fi
done

echo "=============================="
echo "所有端口转发配置完成"
echo "你现在可以通过 VPS 公网访问本地服务"
echo "=============================="
