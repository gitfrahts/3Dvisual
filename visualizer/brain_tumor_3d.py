import argparse
import sys
import os

from MainWindow import *


from LoginWindow import LoginWindow

def redirect_vtk_messages():
    """ Redirect VTK related error messages to a file."""
    import tempfile
    tempfile.template = 'vtk-err'
    f = tempfile.mktemp('.log')
    log = vtk.vtkFileOutputWindow()
    log.SetFlush(1)
    log.SetFileName(f)
    log.SetInstance(log)

# def verify_type(file):
#     ext = os.path.basename(file).split(os.extsep, 1)
#     if ext[1] != 'nii.gz':
#         parser.error("File doesn't end with 'nii.gz'. Found: {}".format(ext[1]))
#     return file

# if __name__ == "__main__":
#     # parser = argparse.ArgumentParser(description='Reads Nii.gz Files and renders them in 3D.')
#     # parser.add_argument('-i', type=lambda fn: verify_type(fn), help='an mri scan (nii.gz)')
#     # parser.add_argument('-m', type=lambda fn: verify_type(fn), help='the segmentation mask (nii.gz)')
#     # args = parser.parse_args()
#
#     redirect_vtk_messages()
#
#     # 1. 初始化 QApplication
#     app = QtWidgets.QApplication(sys.argv)
#     login_window = LoginWindow()
#     main_window_ref = [None]
#
#     # app.BRAIN_FILE = args.i
#     # app.MASK_FILE = args.m
#     window = MainWindow(app)
#     sys.exit(app.exec_())

if __name__ == "__main__":

    redirect_vtk_messages()

    # 1. 初始化 QApplication
    app = QtWidgets.QApplication(sys.argv)

    # --------------------------------------------------
    # 2. 启动登录/注册流程
    # --------------------------------------------------

    login_window = LoginWindow()
    main_window_ref = [None]


    def launch_main_window():
        """登录成功时调用，用于启动 MainWindow"""
        main_window_ref[0] = MainWindow(app)


    # 关联信号：登录成功 -> 启动主窗口
    login_window.login_successful.connect(launch_main_window)

    # 3. 显示登录窗口并阻塞事件循环
    if login_window.exec_() == QtWidgets.QDialog.Accepted:

        # 4. 进入主应用事件循环
        sys.exit(app.exec_())
    else:
        # 如果用户直接关闭了登录窗口（未登录）
        sys.exit(0)
