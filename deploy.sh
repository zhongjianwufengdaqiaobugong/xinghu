#!/bin/bash
# 星护(Xinghu) 部署脚本
# 用法: 在项目根目录执行 bash deploy.sh
# 前提: 已运行 setup_server.sh 完成服务器初始化
# 环境: Windows Git Bash / WSL, 需要 ssh/scp 可用

set -e  # 任何命令失败立即停止

SERVER="root@112.126.81.240"
REMOTE_DIR="/opt/xinghu"
APP_USER="xinghu"
LOCAL_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "=============================="
echo "  星护 部署脚本"
echo "=============================="

# ---- 1. 构建前端 ----
echo ""
echo "[1/5] 构建 admin 前端..."
cd "$LOCAL_DIR/frontend-admin" && npx vite build
echo "  admin 构建完成"

echo ""
echo "[2/5] 构建 mobile 前端..."
cd "$LOCAL_DIR/frontend-mobile" && npx vite build
echo "  mobile 构建完成"

# ---- 2. 上传后端 ----
echo ""
echo "[3/5] 上传后端文件..."

# 确保远程目录结构存在，清理已删除的文件
ssh $SERVER "mkdir -p $REMOTE_DIR/backend/app/{models,routers,schemas,utils} && rm -f $REMOTE_DIR/backend/app/routers/super_admin.py"

# 核心文件
scp "$LOCAL_DIR/backend/app/__init__.py"           $SERVER:$REMOTE_DIR/backend/app/__init__.py
scp "$LOCAL_DIR/backend/app/config.py"             $SERVER:$REMOTE_DIR/backend/app/config.py
scp "$LOCAL_DIR/backend/app/main.py"               $SERVER:$REMOTE_DIR/backend/app/main.py
scp "$LOCAL_DIR/backend/app/database.py"           $SERVER:$REMOTE_DIR/backend/app/database.py
scp "$LOCAL_DIR/backend/app/rate_limit.py"         $SERVER:$REMOTE_DIR/backend/app/rate_limit.py

# 模型
scp "$LOCAL_DIR/backend/app/models/__init__.py"    $SERVER:$REMOTE_DIR/backend/app/models/__init__.py
scp "$LOCAL_DIR/backend/app/models/master.py"      $SERVER:$REMOTE_DIR/backend/app/models/master.py
scp "$LOCAL_DIR/backend/app/models/tenant.py"      $SERVER:$REMOTE_DIR/backend/app/models/tenant.py

# 路由
scp "$LOCAL_DIR/backend/app/routers/__init__.py"   $SERVER:$REMOTE_DIR/backend/app/routers/__init__.py
scp "$LOCAL_DIR/backend/app/routers/admin.py"      $SERVER:$REMOTE_DIR/backend/app/routers/admin.py
scp "$LOCAL_DIR/backend/app/routers/mobile.py"     $SERVER:$REMOTE_DIR/backend/app/routers/mobile.py
scp "$LOCAL_DIR/backend/app/routers/assessment.py" $SERVER:$REMOTE_DIR/backend/app/routers/assessment.py
scp "$LOCAL_DIR/backend/app/routers/profile.py"    $SERVER:$REMOTE_DIR/backend/app/routers/profile.py

# Schema
scp "$LOCAL_DIR/backend/app/schemas/__init__.py"   $SERVER:$REMOTE_DIR/backend/app/schemas/__init__.py
scp "$LOCAL_DIR/backend/app/schemas/schemas.py"    $SERVER:$REMOTE_DIR/backend/app/schemas/schemas.py

# 工具
scp "$LOCAL_DIR/backend/app/utils/__init__.py"     $SERVER:$REMOTE_DIR/backend/app/utils/__init__.py
scp "$LOCAL_DIR/backend/app/utils/auth.py"         $SERVER:$REMOTE_DIR/backend/app/utils/auth.py
scp "$LOCAL_DIR/backend/app/utils/audit_log.py"    $SERVER:$REMOTE_DIR/backend/app/utils/audit_log.py
scp "$LOCAL_DIR/backend/app/utils/file_handler.py" $SERVER:$REMOTE_DIR/backend/app/utils/file_handler.py
scp "$LOCAL_DIR/backend/app/utils/qrcode_gen.py"   $SERVER:$REMOTE_DIR/backend/app/utils/qrcode_gen.py
scp "$LOCAL_DIR/backend/app/utils/assessment_presets.py" $SERVER:$REMOTE_DIR/backend/app/utils/assessment_presets.py
scp "$LOCAL_DIR/backend/app/utils/ai_helper.py" $SERVER:$REMOTE_DIR/backend/app/utils/ai_helper.py

# requirements.txt
scp "$LOCAL_DIR/backend/requirements.txt"          $SERVER:$REMOTE_DIR/backend/requirements.txt

echo "  后端文件已上传"

# ---- 3. 上传前端 ----
echo ""
echo "[4/5] 上传前端文件..."

# 清空旧文件, 重建 dist 目录
ssh $SERVER "rm -rf $REMOTE_DIR/frontend-admin/dist $REMOTE_DIR/frontend-mobile/dist && mkdir -p $REMOTE_DIR/frontend-admin/dist $REMOTE_DIR/frontend-mobile/dist"

# admin 前端
scp    "$LOCAL_DIR/frontend-admin/dist/index.html"  $SERVER:$REMOTE_DIR/frontend-admin/dist/index.html
scp -r "$LOCAL_DIR/frontend-admin/dist/assets"      $SERVER:$REMOTE_DIR/frontend-admin/dist/assets

# mobile 前端
scp    "$LOCAL_DIR/frontend-mobile/dist/index.html" $SERVER:$REMOTE_DIR/frontend-mobile/dist/index.html
scp -r "$LOCAL_DIR/frontend-mobile/dist/assets"     $SERVER:$REMOTE_DIR/frontend-mobile/dist/assets

echo "  前端文件已上传"

# ---- 4. 修复权限 & 安装依赖 & 重启服务 ----
echo ""
echo "[5/5] 安装依赖、修复权限、重启服务..."

ssh $SERVER <<REMOTE
set -e
# 修复文件属主
chown -R $APP_USER:$APP_USER $REMOTE_DIR

# 安装/更新 Python 依赖
sudo -u $APP_USER $REMOTE_DIR/backend/venv/bin/pip install -q -r $REMOTE_DIR/backend/requirements.txt

# 重启服务
systemctl restart xinghu
sleep 3
REMOTE

echo "  服务已重启"

# ---- 5. 验证 ----
echo ""
echo "=============================="
echo "  部署验证"
echo "=============================="
HTTP_CODE=$(ssh $SERVER "curl -s -o /dev/null -w '%{http_code}' http://localhost:8002/api/health")
if [ "$HTTP_CODE" = "200" ]; then
    echo "  API 服务: OK ($HTTP_CODE)"
else
    echo "  API 服务: FAIL ($HTTP_CODE)"
    echo "  查看日志: ssh $SERVER 'tail -30 $REMOTE_DIR/logs/xinghu.log'"
    exit 1
fi

echo ""
echo "部署完成!"
echo "  管理后台: https://starguard.upnow.ltd/admin/"
echo "  移动端:   https://starguard.upnow.ltd/m/"
echo "  API文档:  https://starguard.upnow.ltd/api/docs"
