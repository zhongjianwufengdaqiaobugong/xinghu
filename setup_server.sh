#!/bin/bash
# 星护(Xinghu) 服务器初始化脚本
# 用法: ssh root@112.126.81.240 'bash -s' < setup_server.sh
# 注意: 此脚本只需运行一次，用于搭建新环境

set -e

echo "=============================="
echo "  星护 - 服务器环境初始化"
echo "=============================="

APP_DIR="/opt/xinghu"
APP_USER="xinghu"
DB_NAME="xh_master"
DB_USER="xh_app"
DB_PASS="$(openssl rand -base64 16)"
JWT_SECRET="$(openssl rand -base64 32)"
INIT_SECRET="$(openssl rand -base64 16)"
APP_PORT=8001

# ---- 1. 创建专用系统用户 ----
echo ""
echo "[1/6] 创建系统用户 $APP_USER ..."
if id "$APP_USER" &>/dev/null; then
    echo "  用户 $APP_USER 已存在，跳过"
else
    useradd -r -s /usr/sbin/nologin "$APP_USER"
    echo "  用户 $APP_USER 已创建"
fi

# ---- 2. 创建目录结构 ----
echo ""
echo "[2/6] 创建目录结构 $APP_DIR ..."
mkdir -p "$APP_DIR"/{backend/app/{models,routers,schemas,utils},frontend-admin/dist,frontend-mobile/dist,uploads,logs}
chown -R "$APP_USER":"$APP_USER" "$APP_DIR"
echo "  目录结构已创建"

# ---- 3. 创建 Python 虚拟环境 ----
echo ""
echo "[3/6] 创建 Python 虚拟环境 ..."
if [ ! -d "$APP_DIR/backend/venv" ]; then
    python3 -m venv "$APP_DIR/backend/venv"
    echo "  虚拟环境已创建"
else
    echo "  虚拟环境已存在，跳过"
fi
chown -R "$APP_USER":"$APP_USER" "$APP_DIR/backend/venv"

# ---- 4. 创建 MySQL 数据库和用户 ----
echo ""
echo "[4/6] 创建 MySQL 数据库 $DB_NAME 和用户 $DB_USER ..."
mysql -u root <<EOF
CREATE DATABASE IF NOT EXISTS \`$DB_NAME\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS '$DB_USER'@'localhost' IDENTIFIED BY '$DB_PASS';
GRANT ALL PRIVILEGES ON \`xh_%\`.* TO '$DB_USER'@'localhost';
FLUSH PRIVILEGES;
EOF
echo "  数据库和用户已创建"

# ---- 5. 生成 .env 文件 ----
echo ""
echo "[5/6] 生成 .env 配置文件 ..."
cat > "$APP_DIR/backend/.env" <<EOF
MASTER_DB_PASSWORD=$DB_PASS
SECRET_KEY=$JWT_SECRET
INIT_SECRET=$INIT_SECRET
DEBUG=false
EOF
chown "$APP_USER":"$APP_USER" "$APP_DIR/backend/.env"
chmod 600 "$APP_DIR/backend/.env"
echo "  .env 已生成（权限 600）"

# ---- 6. 创建 systemd 服务 ----
echo ""
echo "[6/6] 创建 systemd 服务 ..."
cat > /etc/systemd/system/xinghu.service <<EOF
[Unit]
Description=Xinghu Backend API
After=network.target mysql.service

[Service]
Type=simple
User=$APP_USER
Group=$APP_USER
WorkingDirectory=$APP_DIR/backend
ExecStart=$APP_DIR/backend/venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port $APP_PORT
Restart=always
RestartSec=5
StandardOutput=append:$APP_DIR/logs/xinghu.log
StandardError=append:$APP_DIR/logs/xinghu.log

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable xinghu
echo "  systemd 服务已创建并启用（端口 $APP_PORT）"

# ---- 输出关键信息 ----
echo ""
echo "=============================="
echo "  初始化完成！请记录以下信息："
echo "=============================="
echo "  应用目录:    $APP_DIR"
echo "  应用端口:    $APP_PORT"
echo "  数据库名:    $DB_NAME"
echo "  数据库用户:  $DB_USER"
echo "  数据库密码:  $DB_PASS"
echo "  JWT密钥:     (已写入 .env)"
echo "  初始化密钥:  $INIT_SECRET"
echo "  系统用户:    $APP_USER"
echo ""
echo "下一步操作："
echo "  1. 配置 nginx 反向代理 (starguard.upnow.ltd → localhost:$APP_PORT)"
echo "  2. 在本地执行 deploy.sh 上传代码"
echo "  3. 安装 Python 依赖: sudo -u $APP_USER $APP_DIR/backend/venv/bin/pip install -r $APP_DIR/backend/requirements.txt"
echo "  4. 启动服务: systemctl start xinghu"
echo "  5. 访问 https://starguard.upnow.ltd/api/health 验证"
echo ""
echo "========== nginx 配置参考 =========="
cat <<'NGINX'
server {
    listen 80;
    server_name starguard.upnow.ltd;

    # API 反向代理
    location /api/ {
        proxy_pass http://127.0.0.1:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        client_max_body_size 10m;
    }

    # 管理后台
    location /admin/ {
        alias /opt/xinghu/frontend-admin/dist/;
        try_files $uri $uri/ /admin/index.html;
    }

    # 移动端
    location /m/ {
        alias /opt/xinghu/frontend-mobile/dist/;
        try_files $uri $uri/ /m/index.html;
    }

    # 上传文件
    location /uploads/ {
        alias /opt/xinghu/uploads/;
    }

    location / {
        return 301 /admin/;
    }
}
NGINX
echo "======================================"
