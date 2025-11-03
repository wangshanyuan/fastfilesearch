# 极速文件搜索工具（macOS）

A fast file search tool for macOS with global hotkey wake-up, stepwise search, and multi-dimensional filtering.

![Python Version](https://img.shields.io/badge/python-3.8%2B-blue)
![Platform](https://img.shields.io/badge/platform-macOS-green)
![License](https://img.shields.io/badge/license-MIT-yellow)

## 🌟 核心功能

1. **全局快捷键唤醒**：`Control + 空格` 随时随地唤醒应用，无需寻找窗口
2. **阶梯式深度搜索**：按 3→5→10→20 层逐步加深搜索，兼顾速度与全面性
3. **多维度筛选**：支持按文件类型（文档/图片/代码等）和修改日期（最近7天/今年以内等）筛选
4. **高效搜索体验**：结合系统原生工具（mdfind）和遍历搜索，快速定位文件名/内容匹配文件
5. **原生应用体验**：支持双击打开文件、自定义搜索路径、Dock栏固定，完全脱离命令行

## 📋 环境要求

- 操作系统：macOS 10.13+
- Python 版本：3.8 及以上（推荐 3.9-3.12）

## 🚀 安装与使用

### 方式1：直接运行源码（适合开发者）

1. 克隆仓库

    ```bash
    git clone https://github.com/你的用户名/极速文件搜索.git
    cd 极速文件搜索
    ```
2. 安装依赖

    ```bash
    pip install -r requirements.txt
    ```
3. 运行应用

    ```bash
    python everything4.3.py
    ```

### 方式2：使用打包好的.app应用（适合普通用户）

1. 从 Releases 页面下载最新版 `极速文件搜索.dmg`
2. 双击 `.dmg` 文件挂载镜像
3. 将 `极速文件搜索.app` 拖到「应用程序」文件夹
4. 从「应用程序」文件夹启动应用（首次运行需允许控制权限）

## 📖 使用说明

### 基础操作

1. **搜索文件**：输入关键词后按回车，应用会按阶梯深度逐步返回结果
2. **筛选结果**：

    - 文件类型：从下拉框选择「文档文件」「图片文件」等
    - 修改日期：选择「最近7天」「今年以内」等缩小范围
3. **打开文件**：双击搜索结果中的条目，用系统默认程序打开

### 高级功能

1. **全局唤醒**：无论应用是否最小化/后台，按下 `Control + 空格` 即可唤醒并前置窗口
2. **自定义搜索路径**：

    - 点击「添加路径」选择需要搜索的目录
    - 从搜索范围下拉框切换到「自定义路径」

## 📦 本地打包教程（生成.app/.dmg）

如果修改了源码，可重新打包成应用：

1. 安装打包工具

    ```bash
    pip install pyinstaller
    ```
2. 准备图标（.icns格式）

    - 用 [icns转换器](https://iconverticons.com/online/) 将PNG图片转为.icns格式
    - 命名为 `app_icon.icns` 放在源码目录
3. 打包成.app应用

    ```bash
    python -m PyInstaller -w -i app_icon.icns --name "极速文件搜索" --clean --noconfirm everything4.3.py
    ```
4. （可选）生成.dmg安装包

    ```bash
    hdiutil create -srcfolder dist/极速文件搜索.app -volname "极速文件搜索" -format UDZO -o 极速文件搜索.dmg
    ```

## ⚠️ 注意事项

1. 权限要求：首次运行需允许「控制电脑」权限（系统设置 → 隐私与安全性 → 辅助功能）
2. 快捷键冲突：若 `Control + 空格` 与输入法快捷键冲突，可修改源码中 `GlobalHotkeyWorker` 类的 `hotkey_map`（例如改为 `<cmd>+<space>`）
3. 兼容性：仅支持macOS，Windows/Linux用户可移除全局快捷键相关代码后运行

## 📢 免责声明

- 本程序核心代码由 **豆包AI** 生成，仅用于个人学习和日常使用。
- 本人不提供任何技术支持，若遇到闪退、功能异常等问题，建议参考 Issues 或借助AI工具辅助排查。
- 请勿用于商业用途，使用前请遵守相关法律法规和系统权限要求。

## 🛠️ 依赖列表（requirements.txt）

```txt
pyqt5>=5.15.0
pynput>=1.7.6
```

## 🐛 问题反馈

如果遇到明显的功能缺陷，可在 Issues 提交反馈（不保证回复），反馈时建议附上：

- macOS 系统版本
- Python 版本
- 具体报错信息（终端运行 `python everything4.3.py` 查看）

## 📄 许可证

本项目基于 MIT 许可证开源，可自由使用、修改和分发。
