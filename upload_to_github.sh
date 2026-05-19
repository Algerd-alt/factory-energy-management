#!/bin/bash

# 进入项目目录
cd /d/TRAEproject/my-ace-project

echo "=== 开始上传代码到 GitHub ==="

# 验证 Git 安装
echo "1. 验证 Git 安装..."
git --version
if [ $? -ne 0 ]; then
    echo "错误: Git 未找到"
    exit 1
fi

# 检查是否已初始化
if [ ! -d ".git" ]; then
    echo "2. 初始化 Git 仓库..."
    git init
else
    echo "2. Git 仓库已存在"
fi

# 配置 Git
echo "3. 配置 Git..."
git config user.name "Algerd-alt"
git config user.email "algerd@example.com"

# 添加所有文件
echo "4. 添加文件..."
git add .

# 提交更改
echo "5. 提交更改..."
git commit -m "Initial commit: Factory Energy Management System"

# 添加远程仓库
echo "6. 配置远程仓库..."
git remote add origin https://github.com/Algerd-alt/factory-energy-management.git 2>/dev/null || git remote set-url origin https://github.com/Algerd-alt/factory-energy-management.git

# 推送到 GitHub
echo "7. 推送到 GitHub..."
git branch -M main
echo "请在浏览器中完成 GitHub 认证，然后按回车继续..."
read
git push -u origin main

echo "=== 上传完成 ==="
