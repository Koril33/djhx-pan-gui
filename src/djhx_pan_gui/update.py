import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

from PySide6.QtCore import Qt, Signal, QObject
from PySide6.QtWidgets import (
    QApplication, QDialog, QVBoxLayout, QLabel,
    QProgressBar, QPushButton, QMessageBox
)

APP_UPDATE_REPO_URL = 'https://app.djhx.site/djhx-pan-gui'
app_update_repo_url = f'{APP_UPDATE_REPO_URL}/version.json'


def check_version(current_version):
    try:
        with urllib.request.urlopen(app_update_repo_url, timeout=10) as response:
            data = response.read()
            text = data.decode('utf-8')
            new_version_info = json.loads(text)
            new_version = new_version_info['version']
            if is_newer_version(current_version, new_version):
                return new_version_info
        return None
    except Exception as e:
        raise e


def version_tuple(v):
    # 处理版本号格式: "v1.2.3" -> (1, 2, 3)
    return tuple(map(int, v.strip("v").split(".")))


def is_newer_version(current, latest):
    return version_tuple(latest) > version_tuple(current)


class DownloadProgressSignal(QObject):
    # 进度条信号 percent, downloaded, total
    progress_updated = Signal(int, int, int)
    # 状态栏信号 message
    status_updated = Signal(str)
    # 下载是否完成信号 success, message
    finished = Signal(bool, str)


class UpdateDialog(QDialog):
    def __init__(self, parent=None, version_info=None, save_path=None, app_path=None):
        super().__init__(parent)
        self.abort_flag = None
        self.cancel_btn = None
        self.status_lbl = None
        self.progress_bar = None
        self.description_info_lbl = None
        self.version_info_lbl = None
        self.version_info = version_info
        self.save_path = save_path
        self.app_path = app_path
        self.download_thread = None
        self.download_signals = DownloadProgressSignal()
        self.init_ui()

        # 连接信号
        self.download_signals.progress_updated.connect(self.update_progress)
        self.download_signals.status_updated.connect(self.update_status)
        self.download_signals.finished.connect(self.on_download_finished)

        # 开始更新
        self.start_update()

    def init_ui(self):
        self.setWindowTitle("应用更新")
        self.setFixedSize(400, 250)
        # 去掉右上角的关闭按钮
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowCloseButtonHint)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(20, 20, 20, 20)

        # 版本信息
        version_info_msg = f"旧版本: {self.version_info['old_version']} -> 新版本: {self.version_info['new_version']} 发布时间: {self.version_info.get('update_date', '未知')}"
        description_msg = f"更新内容: {self.version_info['description']}"
        self.version_info_lbl = QLabel(version_info_msg)
        self.version_info_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.version_info_lbl)

        # 描述信息
        self.description_info_lbl = QLabel(description_msg)
        self.description_info_lbl.setWordWrap(True)
        layout.addWidget(self.description_info_lbl)

        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        # 状态信息
        self.status_lbl = QLabel("准备下载更新...")
        self.status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status_lbl)

        # 控制按钮
        self.cancel_btn = QPushButton("取消更新")
        self.cancel_btn.clicked.connect(self.cancel_update)
        layout.addWidget(self.cancel_btn)

    def start_update(self):
        """启动下载线程"""
        self.cancel_btn.setEnabled(True)
        self.status_lbl.setText("正在下载更新...")

        # 创建下载线程
        self.download_thread = threading.Thread(
            target=self.download_latest_exe,
            args=(self.version_info['exe_url'], self.save_path),
            daemon=True
        )
        self.download_thread.start()

    def download_latest_exe(self, download_url, save_path):
        """下载新版本的可执行文件（在后台线程中运行）"""
        try:
            self.download_signals.status_updated.emit("正在连接服务器...")

            with urllib.request.urlopen(download_url, timeout=30) as response:
                total_size = int(response.headers.get('Content-Length', 0))
                downloaded = 0
                chunk_size = 8192

                self.download_signals.status_updated.emit(f"开始下载 ({total_size // 1024} KB)...")
                self.download_signals.progress_updated.emit(0, 0, total_size)

                with open(save_path, 'wb') as f:
                    while True:
                        if hasattr(self, 'abort_flag') and self.abort_flag:
                            self.download_signals.status_updated.emit("下载已取消")
                            self.download_signals.finished.emit(False, "下载被取消")
                            return

                        chunk = response.read(chunk_size)
                        if not chunk:
                            break
                        f.write(chunk)
                        downloaded += len(chunk)

                        # 更新进度
                        if total_size > 0:
                            percent = int((downloaded / total_size) * 100)
                            self.download_signals.progress_updated.emit(percent, downloaded, total_size)

                # 下载完成
                self.download_signals.status_updated.emit("下载完成，正在应用更新...")
                self.download_signals.finished.emit(True, "")

        except Exception as e:
            error_msg = f"下载失败: {str(e)}"
            self.download_signals.status_updated.emit(error_msg)
            self.download_signals.finished.emit(False, error_msg)

    def update_progress(self, percent, downloaded, total):
        """更新进度条显示"""
        self.progress_bar.setValue(percent)
        if total > 0:
            self.status_lbl.setText(
                f"下载中: {percent}% ({downloaded // 1024} KB / {total // 1024} KB)"
            )

    def update_status(self, message):
        """更新状态文本"""
        self.status_lbl.setText(message)

    def on_download_finished(self, success, message):
        """下载完成后的处理"""
        if success:
            # 执行文件替换
            if self.replace_file():
                # 启动新版本应用
                self.status_lbl.setText("更新完成，正在启动新版本...")
                QApplication.processEvents()  # 确保UI更新
                time.sleep(1)  # 让用户看到完成消息

                try:
                    subprocess.Popen([self.app_path])
                except Exception as e:
                    QMessageBox.critical(
                        self,
                        "启动失败",
                        f"无法启动新版本: {str(e)}\n请手动启动程序。"
                    )

                # 关闭更新对话框
                self.accept()
            else:
                QMessageBox.critical(self, "更新失败", "文件替换失败，请手动更新。")
                self.reject()
        else:
            QMessageBox.critical(self, "更新失败", message)
            self.reject()

    def replace_file(self):
        """替换应用程序文件"""
        try:
            # 删除旧文件
            if os.path.exists(self.app_path):
                # 尝试最多5次删除操作，每次间隔1秒
                for i in range(5):
                    try:
                        os.remove(self.app_path)
                        break
                    except PermissionError:
                        self.status_lbl.setText(f"无法删除旧文件 (尝试 {i + 1}/5), 等待重试...")
                        time.sleep(1)
                else:
                    self.status_lbl.setText("删除旧文件失败，请手动删除")
                    return False

            # 移动新文件到目标位置
            shutil.move(self.save_path, self.app_path)
            return True
        except Exception as e:
            self.status_lbl.setText(f"替换文件失败: {str(e)}")
            return False

    def cancel_update(self):
        """取消更新操作"""
        reply = QMessageBox.question(
            self,
            "确认取消",
            "确定要取消更新吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            # 设置取消标志
            self.abort_flag = True
            self.status_lbl.setText("正在取消更新...")
            self.cancel_btn.setEnabled(False)


def run_updater_gui():
    """带GUI的更新程序入口"""
    if len(sys.argv) < 5:
        print("用法: updater.exe <app_path> <current_version> <exe_url> <new_version>")
        return

    app = QApplication(sys.argv)

    _, app_path, current_version, exe_url, new_version, description, update_date = sys.argv

    # 创建临时目录存放下载的新exe
    temp_dir = tempfile.mkdtemp()
    temp_exe_path = os.path.join(temp_dir, os.path.basename(app_path) + ".tmp")

    version_info = {
        'old_version': current_version,
        'new_version': new_version,
        'description': description,
        'update_date': update_date,
        'exe_url': exe_url,
    }

    # 显示更新对话框
    dialog = UpdateDialog(version_info=version_info, save_path=temp_exe_path, app_path=app_path)
    dialog.exec()

    # 清理临时目录
    try:
        shutil.rmtree(temp_dir)
    except Exception as e:
        pass

    # 退出更新程序
    sys.exit(0)


if __name__ == '__main__':
    run_updater_gui()
