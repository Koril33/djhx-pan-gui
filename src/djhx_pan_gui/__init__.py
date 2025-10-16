import logging
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QMainWindow, QFrame, QLabel, QPushButton,
    QHBoxLayout, QVBoxLayout, QListWidget, QListWidgetItem,
    QStackedWidget, QSplitter, QWidget, QMessageBox, QApplication
)

from . import update
from .app_config import APP_VERSION, PROJECT_NAME
from .widget.public_file import PublicFileWidget

app_logger = logging.getLogger(PROJECT_NAME + '.' + __name__)

current_file_path = Path(__file__)
dark_qss_path = current_file_path.parent.parent / 'resources' / 'style' / 'dark.qss'
light_qss_path = current_file_path.parent.parent / 'resources' / 'style' / 'light.qss'

# 你的子控件
class FooWidget(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.label = QLabel('foo widget')
        layout = QVBoxLayout()
        layout.addWidget(self.label)
        self.setLayout(layout)


class BarWidget(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.label = QLabel('bar widget')
        layout = QVBoxLayout()
        layout.addWidget(self.label)
        self.setLayout(layout)


def load_qss(file_path: Path) -> str:
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"DJHX-Pan - {APP_VERSION}")

        app_logger.info(f'当前运行 __file__: {__file__}')

        # 菜单
        menubar = self.menuBar()
        update_menu = menubar.addMenu("帮助")
        check_action = update_menu.addAction("检查软件更新")
        check_action.triggered.connect(self.check_update)

        # ===================== Top Bar =====================
        self.top_bar = QFrame()
        self.top_bar.setObjectName("topBar")
        self.top_bar.setFixedHeight(50)
        top_layout = QHBoxLayout()
        top_layout.setContentsMargins(10, 0, 10, 0)

        # 左侧应用名称
        self.app_label = QLabel("DJHX-Pan")
        self.app_label.setObjectName("logoLabel")
        top_layout.addWidget(self.app_label, alignment=Qt.AlignmentFlag.AlignLeft)

        # 切换按钮
        self.switch_theme_btn = QPushButton("切换主题")
        self.switch_theme_btn.clicked.connect(self.switch_theme)
        top_layout.addWidget(self.switch_theme_btn)

        # 右侧用户信息
        self.user_label = QLabel("DJH")  # 暂时写死
        self.user_avatar = QLabel("👤")  # 简单用emoji表示头像
        user_layout = QHBoxLayout()
        user_layout.addWidget(self.user_avatar)
        user_layout.addWidget(self.user_label)
        user_layout.setSpacing(5)
        top_layout.addLayout(user_layout)
        top_layout.addStretch()

        self.top_bar.setLayout(top_layout)

        # ===================== 左右分割区域 =====================
        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.list_widget = QListWidget()
        self.list_widget.setMaximumWidth(200)
        self.list_widget.addItem(QListWidgetItem("foo widget"))
        self.list_widget.addItem(QListWidgetItem("bar widget"))
        self.list_widget.addItem(QListWidgetItem("公开文件"))

        # 可折叠左侧菜单
        self.list_widget_frame = QFrame()
        self.list_widget_frame.setMinimumWidth(0)
        self.list_widget_frame.setMaximumWidth(200)
        list_layout = QVBoxLayout()
        list_layout.setContentsMargins(0, 0, 0, 0)
        list_layout.addWidget(self.list_widget)
        self.list_widget_frame.setLayout(list_layout)

        # 右侧stack
        self.stack = QStackedWidget()
        self.foo_widget = FooWidget(main_window=self)
        self.bar_widget = BarWidget(main_window=self)
        self.public_file_widget = PublicFileWidget(main_window=self)
        self.stack.addWidget(self.foo_widget)
        self.stack.addWidget(self.bar_widget)
        self.stack.addWidget(self.public_file_widget)
        self.stack.setMinimumWidth(400)

        splitter.addWidget(self.list_widget_frame)
        splitter.addWidget(self.stack)
        splitter.setCollapsible(0, True)
        splitter.setSizes([200, 600])

        self.list_widget.currentRowChanged.connect(self.stack.setCurrentIndex)

        # ===================== 主布局 =====================
        central = QWidget()
        central_layout = QVBoxLayout()
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.addWidget(self.top_bar)
        central_layout.addWidget(splitter)
        central.setLayout(central_layout)
        self.setCentralWidget(central)

        # 默认主题
        self.current_theme = "light"
        self.apply_theme(light_qss_path)

    def check_update(self):
        try:
            version_info = update.check_version(APP_VERSION)
            if version_info:
                reply = QMessageBox.question(
                    self,
                    "发现新版本",
                    f"检测到新版本 {version_info['version']}，是否更新？",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                if reply == QMessageBox.StandardButton.Yes:
                    self.run_update(version_info)
            else:
                QMessageBox.information(self, "已是最新版", f"当前已是最新版本：{APP_VERSION}")
        except Exception as e:
            QMessageBox.critical(self, "更新错误", f"检查更新时出错: {str(e)}")

    def run_update(self, version_info):
        try:
            app_path = Path(sys.argv[0])
            app_dir = app_path.parent

            # 构建 update.exe 路径并检查存在性
            update_path = app_dir / "update.exe"
            if not update_path.exists():
                raise FileNotFoundError(f"找不到更新程序: {update_path}")

            # 启动更新程序
            subprocess.Popen([
                update_path,
                app_path,
                APP_VERSION,
                version_info['exe_url'],
                version_info['version'],
                version_info['description'],
                version_info['update_date']
            ])

            # 退出当前应用
            QApplication.quit()
        except Exception as e:
            QMessageBox.critical(self, "更新错误", f"启动更新程序时出错: {str(e)}")

    def update_status(self, message: str) -> None:
        self.statusBar().showMessage(message)

    def apply_theme(self, qss_file: Path):
        app_logger.info(f"Applying theme... qss file: {qss_file}")
        try:
            qss = load_qss(qss_file)
            self.setStyleSheet(qss)
        except Exception as e:
            app_logger.exception(f'apply theme error: {e}, __file__ : {__file__}')

    def switch_theme(self):
        if self.current_theme == "light":
            self.current_theme = "dark"
            self.apply_theme(dark_qss_path)
        else:
            self.current_theme = "light"
            self.apply_theme(light_qss_path)

