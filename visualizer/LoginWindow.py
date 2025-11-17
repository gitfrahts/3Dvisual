import sys
from PyQt5 import QtWidgets
from PyQt5.QtWidgets import QMessageBox
import PyQt5.QtCore as Qt
# ----------------------------------------------------------------------
# 新增的 LoginWindow 类 (用于登录和注册)
# ----------------------------------------------------------------------
class LoginWindow(QtWidgets.QDialog):
    # 定义一个信号，用于在登录成功时通知主窗口
    login_successful = Qt.pyqtSignal()

    def __init__(self, parent=None):
        super(LoginWindow, self).__init__(parent)
        self.setWindowTitle("登录/注册")
        self.setFixedSize(1100, 600)

        # 布局
        layout = QtWidgets.QVBoxLayout(self)

        # 标题
        title_label = QtWidgets.QLabel("医学影像分析平台")
        title_label.setAlignment(Qt.Qt.AlignCenter)
        title_label.setStyleSheet("font-size: 24px; font-weight: bold; margin-bottom: 20px; color: #2196F3;")
        layout.addWidget(title_label)

        # 输入框容器
        input_group = QtWidgets.QGroupBox("用户身份验证")
        input_group.setFixedWidth(300)
        input_layout = QtWidgets.QFormLayout(input_group)

        # 用户名输入
        self.username_input = QtWidgets.QLineEdit()
        self.username_input.setPlaceholderText("请输入用户名")
        input_layout.addRow("用户名:", self.username_input)

        # 密码输入
        self.password_input = QtWidgets.QLineEdit()
        self.password_input.setPlaceholderText("请输入密码")
        self.password_input.setEchoMode(QtWidgets.QLineEdit.Password)  # 密码模式
        input_layout.addRow("密 码:", self.password_input)

        center_layout = QtWidgets.QHBoxLayout()
        center_layout.addStretch(1)
        center_layout.addWidget(input_group)
        center_layout.addStretch(1)
        layout.addLayout(center_layout)
        # layout.addWidget(input_group)

        # 按钮容器
        # button_layout = QtWidgets.QHBoxLayout()
        # button_group = QtWidgets.QGroupBox("")  # 可选：也可以不要边框
        # button_group.setFixedWidth(300)
        # button_layout = QtWidgets.QVBoxLayout(button_group)

        # 登录按钮
        self.login_button = QtWidgets.QPushButton("登录")
        self.login_button.clicked.connect(self.handle_login)
        self.login_button.setStyleSheet("background-color: #4CAF50; color: white; padding: 10px;")
        self.login_button.setFixedHeight(40)


        # 注册按钮
        self.register_button = QtWidgets.QPushButton("注册")
        self.register_button.clicked.connect(self.handle_register)
        self.register_button.setStyleSheet("background-color: #FF9800; color: white; padding: 10px;")
        self.register_button.setFixedHeight(40)

        form_layout = QtWidgets.QVBoxLayout()
        form_layout.addWidget(input_group)
        form_layout.addWidget(self.login_button)
        form_layout.addWidget(self.register_button)


        # 水平居中整个表单
        center_layout = QtWidgets.QHBoxLayout()
        center_layout.addStretch(1)
        center_layout.addLayout(form_layout)
        center_layout.addStretch(1)

        # 把居中布局加入主布局
        layout.addLayout(center_layout)



        # 提示信息标签
        self.info_label = QtWidgets.QLabel("")
        self.info_label.setStyleSheet("color: red; margin-top: 10px;")
        layout.addWidget(self.info_label)

        # 演示账号提示
        demo_label = QtWidgets.QLabel("演示账号：admin / 123")
        demo_label.setStyleSheet("color: gray; font-size: 10px; margin-top: 5px;")
        layout.addWidget(demo_label, alignment=Qt.Qt.AlignRight)

    def handle_login(self):
        """模拟登录验证"""
        username = self.username_input.text()
        password = self.password_input.text()

        # ⚠️ 实际项目中，在这里进行数据库或 API 验证
        if username == "admin" and password == "123":
            self.info_label.setStyleSheet("color: green;")  # 绿色提示
            self.info_label.setText("登录成功！正在进入系统...")
            # QMessageBox.information(self, "成功", "登录成功！欢迎使用。")
            self.login_successful.emit()  # 发射信号，通知主窗口启动
            self.accept()  # 关闭登录窗口，返回 Accepted 结果
        else:
            self.info_label.setText("用户名或密码错误，请重试！")
            self.password_input.clear()

    def handle_register(self):
        """模拟注册功能"""
        username = self.username_input.text()
        password = self.password_input.text()

        if len(username) < 3 or len(password) < 3:
            self.info_label.setText("用户名和密码至少需要3个字符！")
            return

        # ⚠️ 实际项目中，在这里进行注册操作
        self.info_label.setText("")
        QMessageBox.information(self, "成功", f"注册成功，用户：{username}！请使用该账号登录。")
        self.username_input.clear()
        self.password_input.clear()