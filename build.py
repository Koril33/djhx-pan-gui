#!/usr/bin/env python3
"""
Nuitka 跨平台打包脚本（支持 Windows 和 Linux）
用法：
    python build.py        # 打包所有目标
    python build.py update # 仅打包 update.exe
    python build.py gui    # 仅打包 djhx-pan-gui.exe
"""

import sys
import os
import platform
import subprocess

# 项目配置
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.join(PROJECT_DIR, "src", "djhx_pan_gui")
RESOURCES_DIR = os.path.join(PROJECT_DIR, "src", "resources")
OUTPUT_DIR = os.path.join(PROJECT_DIR, "out")

# python 路径
PYTHON_PATH = os.path.join(PROJECT_DIR, ".venv", "Scripts", "python.exe")

# 打包目标配置
TARGETS = {
    "update": {
        "script": os.path.join(SRC_DIR, "update.py"),
        "output": "update.exe" if platform.system() == "Windows" else "update",
        "icon": os.path.join(RESOURCES_DIR, "update.png"),
        "extra_args": [],
    },
    "gui": {
        "script": SRC_DIR,  # 注意：这里是目录，因为主程序用了 -m 方式运行
        "output": "djhx-pan-gui.exe" if platform.system() == "Windows" else "djhx-pan-gui",
        "icon": os.path.join(RESOURCES_DIR, "favicon.png"),
        "extra_args": [
            "--python-flag=-m",
            "--include-data-dir={}={}".format(RESOURCES_DIR, "resources"),
        ],
    },
}

def build_target(target_name):
    """打包单个目标"""
    print(f"\n=== 正在打包 {target_name} ===")
    target = TARGETS[target_name]

    # 构造 Nuitka 命令
    cmd = [
        PYTHON_PATH,
        "-m",
        "nuitka",
        "--onefile",
        "--windows-console-mode=disable",
        "--plugin-enable=pyside6",
        "--output-dir=" + OUTPUT_DIR,
        "--output-filename=" + target["output"],
    ]

    # 添加图标（仅 Windows）
    if platform.system() == "Windows" and target["icon"]:
        cmd.append("--windows-icon-from-ico=" + target["icon"])

    # 添加额外参数
    cmd.extend(target["extra_args"])

    # 添加主脚本
    cmd.append(target["script"])

    # 打印命令（调试用）
    print("执行命令:", " ".join(cmd))

    # 运行打包命令
    subprocess.run(cmd, check=True)

def main():
    # 创建输出目录
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # 解析命令行参数
    if len(sys.argv) > 1:
        targets = sys.argv[1:]
    else:
        targets = ["update", "gui"]

    # 打包所有指定目标
    for target in targets:
        if target in TARGETS:
            build_target(target)
        else:
            print(f"错误: 未知目标 '{target}'")

    print("\n=== 打包完成 ===")
    print(f"输出目录: {OUTPUT_DIR}")

if __name__ == "__main__":
    main()