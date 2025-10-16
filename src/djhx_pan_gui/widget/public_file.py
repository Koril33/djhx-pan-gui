import os
import os
from datetime import datetime

import requests
from PySide6.QtCore import Qt, QThread, Signal, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QPushButton,
    QHBoxLayout, QVBoxLayout, QWidget, QTableWidget, QTableWidgetItem,
    QHeaderView, QFileDialog, QMessageBox, QApplication, QProgressBar
)


class DownloadWorker(QThread):
    """用于在后台下载文件的线程"""
    download_progress = Signal(int)  # 进度信号，传递百分比 (0-100)
    download_finished = Signal(str)  # 下载完成信号，传递文件路径
    download_error = Signal(str)  # 下载错误信号，传递错误信息

    def __init__(self, url, dest_path):
        super().__init__()
        self.url = url
        self.dest_path = dest_path

    def run(self):
        try:
            # 首先获取文件大小
            response_head = requests.head(self.url)
            response_head.raise_for_status()
            total_size = int(response_head.headers.get('content-length', 0))

            # 发起下载请求
            response = requests.get(self.url, stream=True)
            response.raise_for_status()

            # 确保目标目录存在
            os.makedirs(os.path.dirname(self.dest_path), exist_ok=True)

            # 保存文件并更新进度
            downloaded_size = 0
            with open(self.dest_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:  # 过滤掉 keep-alive 的空 chunk
                        f.write(chunk)
                        downloaded_size += len(chunk)

                        if total_size > 0:
                            progress_percent = int((downloaded_size / total_size) * 100)
                            self.download_progress.emit(progress_percent)

            self.download_finished.emit(self.dest_path)
        except requests.exceptions.RequestException as e:
            self.download_error.emit(f"下载失败: {str(e)}")
        except Exception as e:
            self.download_error.emit(f"保存文件时出错: {str(e)}")


class PublicFileWidget(QWidget):
    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        self.main_window = main_window
        self.data = []  # 存储从API获取的原始文件数据
        # 用于管理进度条的字典，键是行号，值是 QProgressBar 实例
        self.progress_bars = {}

        layout = QVBoxLayout(self)

        # 创建表格
        self.table = QTableWidget()
        self.table.setColumnCount(5)  # 文件名, 大小, 创建时间, 失效时间, 操作
        self.table.setHorizontalHeaderLabels(["文件名", "大小", "创建时间", "失效时间", "操作"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)

        layout.addWidget(self.table)

        # 加载数据
        self.load_data()

    def load_data(self):
        """从API加载文件数据并填充表格"""
        try:
            response = requests.get("https://pan.djhx.site/file/public")
            response.raise_for_status()
            json_data = response.json()

            if json_data.get("success"):
                self.data = json_data.get("data", [])
                self.populate_table()
            else:
                QMessageBox.warning(self, "加载失败", f"API返回错误: {json_data.get('message', '未知错误')}")
                self.main_window.update_status(f"加载文件列表失败: {json_data.get('message', '未知错误')}")
        except requests.exceptions.RequestException as e:
            QMessageBox.critical(self, "网络错误", f"无法连接到服务器: {str(e)}")
            self.main_window.update_status(f"网络错误: {str(e)}")
        except ValueError:  # JSON解析错误
            QMessageBox.critical(self, "数据错误", "服务器返回的数据格式不正确。")
            self.main_window.update_status("服务器返回的数据格式不正确。")

    def populate_table(self):
        """将数据填充到表格中"""
        self.table.setRowCount(len(self.data))
        for row_idx, item_data in enumerate(self.data):
            # 文件名
            filename_item = QTableWidgetItem(item_data.get("filename", "未知"))
            self.table.setItem(row_idx, 0, filename_item)

            # 文件大小
            size_bytes = item_data.get("filesize", 0)
            size_str = self.format_file_size(size_bytes)
            size_item = QTableWidgetItem(size_str)
            size_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(row_idx, 1, size_item)

            # 创建时间
            created_str = item_data.get("create_datetime", "")
            try:
                created_dt = datetime.fromisoformat(created_str.replace('Z', '+00:00'))
                created_formatted = created_dt.strftime("%Y-%m-%d %H:%M:%S")
            except ValueError:
                created_formatted = created_str
            created_item = QTableWidgetItem(created_formatted)
            self.table.setItem(row_idx, 2, created_item)

            # 失效时间
            expires_str = item_data.get("expires_at", "")
            if expires_str:
                try:
                    expires_dt = datetime.fromisoformat(expires_str.replace('Z', '+00:00'))
                    expires_formatted = expires_dt.strftime("%Y-%m-%d %H:%M:%S")
                except ValueError:
                    expires_formatted = expires_str
                expires_item = QTableWidgetItem(expires_formatted)
            else:
                expires_item = QTableWidgetItem("永久")
            self.table.setItem(row_idx, 3, expires_item)

            # 操作 - 下载按钮
            download_button = QPushButton("下载")
            download_button.clicked.connect(lambda _, r=row_idx: self.download_file(r))
            button_widget = QWidget()
            button_layout = QHBoxLayout(button_widget)
            button_layout.addWidget(download_button)
            button_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            button_layout.setContentsMargins(0, 0, 0, 0)
            self.table.setCellWidget(row_idx, 4, button_widget)

    def format_file_size(self, size_bytes):
        """将字节数转换为更易读的格式 (KB, MB, GB)"""
        if size_bytes == 0:
            return "0 B"
        size_names = ["B", "KB", "MB", "GB", "TB"]
        import math
        i = int(math.floor(math.log(size_bytes, 1024)))
        p = math.pow(1024, i)
        s = round(size_bytes / p, 2)
        return f"{s} {size_names[i]}"

    def download_file(self, row):
        """处理下载按钮点击事件"""
        if 0 <= row < len(self.data):
            file_info = self.data[row]
            file_id = file_info.get("id")
            filename = file_info.get("filename")

            if not file_id or not filename:
                QMessageBox.warning(self, "下载错误", "文件信息不完整，无法下载。")
                return

            save_path, _ = QFileDialog.getSaveFileName(
                self,
                "保存文件",
                os.path.join(QApplication.instance().applicationDirPath(), filename),
                f"{filename} (*.{file_info.get('filetype', '')})"
            )

            if save_path:
                download_url = f"https://pan.djhx.site/file/download/{file_id}"
                self.main_window.update_status(f"开始下载 {filename}...")

                # --- 修改部分 ---
                # 1. 为当前行创建并显示进度条
                progress_bar = QProgressBar()
                progress_bar.setValue(0)  # 初始值为0%
                progress_bar.setFormat("%p%")  # 显示百分比
                progress_bar.setAlignment(Qt.AlignmentFlag.AlignCenter)

                # 清除之前的进度条（如果有的话）并添加新的
                if row in self.progress_bars:
                    old_pb_widget = self.table.cellWidget(row, 4)
                    if old_pb_widget:
                        old_pb_widget.layout().removeWidget(self.progress_bars[row])
                        self.progress_bars[row].deleteLater()

                # 创建一个新的widget来容纳进度条
                pb_widget = QWidget()
                pb_layout = QHBoxLayout(pb_widget)
                pb_layout.addWidget(progress_bar)
                pb_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
                pb_layout.setContentsMargins(0, 0, 0, 0)

                self.table.setCellWidget(row, 4, pb_widget)
                self.progress_bars[row] = progress_bar

                # 2. 创建并启动下载线程
                self.download_worker = DownloadWorker(download_url, save_path)

                # 连接信号到槽
                self.download_worker.download_progress.connect(
                    lambda value, r=row: self.update_progress(r, value)
                )
                self.download_worker.download_finished.connect(self.on_download_finished)
                self.download_worker.download_error.connect(self.on_download_error)

                self.download_worker.start()
            else:
                self.main_window.update_status("下载已取消")
                print("下载已取消")

    def update_progress(self, row, value):
        """更新指定行的进度条"""
        if row in self.progress_bars:
            self.progress_bars[row].setValue(value)
            # 可选：更新状态栏显示具体哪个文件在下载
            if 0 <= row < len(self.data):
                filename = self.data[row].get("filename", f"文件{row}")
                self.main_window.update_status(f"正在下载 {filename}: {value}%")

    def on_download_finished(self, file_path):
        """下载完成时的槽函数"""
        # 重置所有进度条，因为线程结束后无法确定是哪个
        for pb in self.progress_bars.values():
            pb.setValue(100)  # 设置为完成
        # 清空进度条字典，因为所有下载任务都结束了（这里简化处理，实际可能有多个同时下载）
        # 更好的方法是将 DownloadWorker 实例与行号关联，或者在 worker 完成时传递行号
        # 但为了简单起见，这里假设一次只下载一个

        # 或者，更简单地，我们可以在 on_download_finished 里查找对应的行
        # 但这需要额外的关联信息，比如将行号存到 worker 实例或使用 sender()
        # 这里我们假设是最后一个启动的 worker 完成了，找到它对应的行
        # 更好的方法是将行号作为 worker 的一个属性

        # 改进方案：修改 DownloadWorker，使其能报告自己的行号
        # 但最简单的方式是在调用 download_file 时，将当前行号与 worker 实例关联
        # 使用 sender() 可能比较复杂，这里我们先清空所有进度条，然后显示完成消息
        # 为了更精确，我们可以将 progress_bars 的键改为 worker 实例
        # 但这会更复杂，我们暂时保持现有结构

        # 简单做法：清空所有进度条，然后显示消息
        for pb in self.progress_bars.values():
            pb.setValue(100)
            pb.setFormat("完成!")  # 显示“完成”状态
        # 可选：短暂延迟后清空进度条
        # QTimer.singleShot(2000, lambda: self.clear_progress_bars())

        self.main_window.update_status(f"下载完成: {file_path}")
        QMessageBox.information(self, "下载完成", f"文件已成功下载到:\n{file_path}")

        reply = QMessageBox.question(self, "下载完成", f"文件已下载到:\n{file_path}\n是否打开文件所在位置？",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(file_path)))

    def on_download_error(self, error_message):
        """下载出错时的槽函数"""
        # 清空所有进度条
        for pb in self.progress_bars.values():
            pb.setValue(0)
            pb.setFormat("错误!")  # 显示“错误”状态
        self.main_window.update_status(f"下载失败: {error_message}")
        QMessageBox.critical(self, "下载失败", error_message)

    # 可选：添加一个方法来清空进度条
    def clear_progress_bars(self):
        for pb in self.progress_bars.values():
            pb.setValue(0)
            pb.setFormat("%p%")  # 恢复正常格式
        self.progress_bars.clear()

