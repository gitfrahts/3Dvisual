import math
import time
from collections import defaultdict

import PyQt5.QtCore as Qt

from vtk.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
from vtkUtils import *
from config import *

import pydicom
import numpy as np
from glob import glob
from PyQt5.QtWidgets import QPushButton
import nibabel as nib

import os
import shutil

from PyQt5 import QtWidgets
from vtkUtils import setup_brain, setup_mask
import matplotlib
import zipfile
import dicom2nifti

from PyQt5.QtWidgets import QFileDialog, QMessageBox
import os
matplotlib.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
matplotlib.rcParams['axes.unicode_minus'] = False

# class MainWindow(QtWidgets.QMainWindow, QtWidgets.QApplication):
class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, app):
        self.app = app
        QtWidgets.QMainWindow.__init__(self, None)

        # base setup
        self.renderer, self.frame, self.vtk_widget, self.interactor, self.render_window = self.setup()
        # self.brain, self.mask = setup_brain(self.renderer, self.app.BRAIN_FILE), setup_mask(self.renderer,
        #                                                                                     self.app.MASK_FILE)
        self.brain = None
        self.mask = None
        self.brain_image_prop = None
        self.brain_slicer_props = []
        self.slicer_widgets = []


        self.brain_threshold_sp = None
        self.brain_opacity_sp = None
        self.brain_smoothness_sp = None
        self.brain_lut_sp = None
        self.brain_projection_cb = self.add_brain_projection()
        self.brain_projection_cb.setChecked(False)
        self.brain_slicer_cb = self.add_brain_slicer()

        # mask pickers
        self.mask_opacity_sp = self.create_new_picker(1.0, 0.0, 0.1, MASK_OPACITY, self.mask_opacity_vc)
        self.mask_smoothness_sp = self.create_new_picker(1000, 100, 100, MASK_SMOOTHNESS, self.mask_smoothness_vc)
        self.mask_label_cbs = []

        #创建了一个网格布局
        self.grid = QtWidgets.QGridLayout()

        self.ct_label = QtWidgets.QLabel()
        self.ct_label.setAlignment(Qt.Qt.AlignCenter)
        # self.ct_label.setScaledContents(True)
        self.ct_label.setVisible(False)
        # ✅ 关键：限制最大尺寸
        # self.ct_label.setMaximumSize(400, 400)

        # self.slice_slider = QtWidgets.QSlider(Qt.Qt.Horizontal, self.ct_container)
        # self.slice_slider.setEnabled(False)
        # self.slice_slider.setGeometry(10, 10, 380, 30)  # x, y, width, height
        # self.slice_slider.raise_()
        self.slice_slider = QtWidgets.QSlider(Qt.Qt.Horizontal)
        self.slice_slider.setEnabled(False)

        # add each widget
        self.add_vtk_window_widget()
        self.file_label = QtWidgets.QLabel("当前未选择文件")
        self.add_upload_widget()
        self.add_views_widget()

        #添加任务选区
        self.add_task_selection_widget()

        self.ct_slices = None


        #  set layout and show
        self.render_window.Render()
        self.setWindowTitle(APPLICATION_TITLE)
        self.frame.setLayout(self.grid)
        self.setCentralWidget(self.frame)
        self.set_axial_view()
        self.interactor.Initialize()


        # self.vtk_widget.mouseDoubleClickEvent = lambda event: self.toggle_split_view()
        # Qt.QTimer.singleShot(0, lambda: self.vtk_splitter.setSizes([1, 0])
        self.setMinimumSize(1400, 720)

        self.show()


    @staticmethod
    def setup():
        """
        Create and setup the base vtk and Qt objects for the application
        """
        renderer = vtk.vtkRenderer()
        renderer.SetBackground(1, 1, 1)
        frame = QtWidgets.QFrame()
        vtk_widget = QVTKRenderWindowInteractor()
        interactor = vtk_widget.GetRenderWindow().GetInteractor()
        render_window = vtk_widget.GetRenderWindow()

        frame.setAutoFillBackground(True)
        vtk_widget.GetRenderWindow().AddRenderer(renderer)
        render_window.AddRenderer(renderer)
        interactor.SetRenderWindow(render_window)
        interactor.SetInteractorStyle(vtk.vtkInteractorStyleTrackballCamera())

        # required to enable overlapping actors with opacity < 1.0
        # this is causing some issues with flashing objects
        # render_window.SetAlphaBitPlanes(1)
        # render_window.SetMultiSamples(0)
        # renderer.UseDepthPeelingOn()
        # renderer.SetMaximumNumberOfPeels(2)

        return renderer, frame, vtk_widget, interactor, render_window

    def lut_value_changed(self):
        lut = self.brain.image_mapper.GetLookupTable()
        new_lut_value = self.brain_lut_sp.value()
        lut.SetValueRange(0.0, new_lut_value)
        lut.Build()
        self.brain.image_mapper.SetLookupTable(lut)
        self.brain.image_mapper.Update()
        self.render_window.Render()

    def add_brain_slicer(self):
        slicer_cb = QtWidgets.QCheckBox("Slicer")
        slicer_cb.clicked.connect(self.brain_slicer_vc)
        return slicer_cb

    def add_vtk_window_widget(self):
        base_brain_file = ""
        base_mask_file = ""
        if self.brain:
            base_brain_file = os.path.basename(self.brain.file)
        if self.mask:
            base_mask_file = os.path.basename(self.mask.file)

        object_title = f"{base_brain_file}  {base_mask_file}"
        object_group_box = QtWidgets.QGroupBox(object_title)

        # ✅ 使用水平分割器（左：VTK，右：CT）
        self.vtk_splitter = QtWidgets.QSplitter(Qt.Qt.Horizontal)
        self.vtk_splitter.setStretchFactor(0, 1)
        self.vtk_splitter.setStretchFactor(1, 1)
        # self.vtk_splitter.setSizes([500, 500])

        # ✅ 左边：VTK容器
        self.vtk_container = QtWidgets.QWidget()
        #布局
        vtk_layout = QtWidgets.QVBoxLayout(self.vtk_container)
        #边缘
        vtk_layout.setContentsMargins(0, 0, 0, 0)
        #把vtk_widget放到vtk_layout布局里
        vtk_layout.addWidget(self.vtk_widget)
        self.vtk_splitter.addWidget(self.vtk_container)

        # ✅ 右边：预留 CT 区域，一开始隐藏
        self.ct_container = QtWidgets.QWidget()
        ct_layout = QtWidgets.QVBoxLayout(self.ct_container)
        ct_layout.setContentsMargins(0, 0, 0, 0)
        ct_layout.addWidget(self.ct_label)  #
        spacer = QtWidgets.QSpacerItem(20, 40, QtWidgets.QSizePolicy.Minimum, QtWidgets.QSizePolicy.Expanding)
        ct_layout.addItem(spacer)

        self.slice_slider = QtWidgets.QSlider(Qt.Qt.Horizontal, self.ct_container)
        self.slice_slider.setEnabled(False)
        self.slice_slider.setGeometry(10, 10, 380, 30)  # x, y, width, height
        self.slice_slider.raise_()

        ct_layout.addWidget(self.slice_slider)  # 滑块固定在底部
        self.ct_container.setVisible(False)
        self.vtk_splitter.addWidget(self.ct_container)

        self.vtk_splitter.setSizes([1, 0])  # 只显示左边VTK
        self.split_mode = False

        # 把分割器设置为 vtk_box 的布局
        #vtk_box_layout 是一个 QVBoxLayout 对象，也就是 垂直布局管理器，它负责管理 self.vtk_box 这个容器里控件的排列
        vtk_box_layout = QtWidgets.QVBoxLayout(object_group_box)
        vtk_box_layout.setContentsMargins(0, 0, 0, 0)
        vtk_box_layout.addWidget(self.vtk_splitter)

        self.grid.addWidget(object_group_box, 0, 1, 6, 13)

        Qt.QTimer.singleShot(200, lambda: self.vtk_splitter.setSizes([1, 0]))

        #列
        self.grid.setColumnMinimumWidth(1, 1200)
        #行
        self.grid.setRowMinimumHeight(0, 400)

    # def eventFilter(self, obj, event):
    #     # 判断事件是否来自 VTK splitter
    #     if obj == self.vtk_splitter and event.type() == Qt.QEvent.MouseButtonDblClick:
    #         self.toggle_split_view()
    #         return True  # 拦截事件，不再传递
    #     return super().eventFilter(obj, event)

    #点击事件显示ct影像
    def toggle_ct_visibility(self, checked):
        """点击按钮时切换 CT 显示（左右分屏）"""
        total_width = self.vtk_splitter.width()

        if checked:
            # ✅ 显示CT（分屏模式）
            self.show_ct_viewer_in_vtk()
            self.ct_container.setVisible(True)
            self.vtk_splitter.setSizes([total_width // 2, total_width // 2])
            self.show_ct_button.setText("隐藏影像")
            if self.ct_slices is not None:
                self.update_ct_slice(self.slice_slider.value())
        else:
            # ❌ 隐藏CT（仅显示VTK）
            self.ct_container.setVisible(False)
            self.vtk_splitter.setSizes([total_width, 0])
            self.show_ct_button.setText("显示影像")

        self.split_mode = checked

    #双击动态显示/隐藏ct影像
    # def toggle_split_view(self):
    #     total_width = self.vtk_splitter.width()
    #
    #     if self.split_mode:  # 当前是左右分屏 -> 切换为仅显示 VTK
    #         self.ct_container.setVisible(False)
    #         # 将右侧宽度设为 0
    #         self.vtk_splitter.setSizes([total_width, 0])
    #         self.split_mode = False
    #     else:  # 当前仅显示 VTK -> 切换为左右平分
    #         self.ct_container.setVisible(True)
    #         self.vtk_splitter.setSizes([total_width // 2, total_width - total_width // 2])
    #         self.split_mode = True

    def show_ct_viewer_in_vtk(self):
        """在 VTK 窗口右侧展示 CT 视图区域"""
        self.ct_container.setVisible(True)
        self.ct_label.setVisible(True)
        self.slice_slider.setEnabled(True)
        total_width = self.vtk_splitter.width()
        self.vtk_splitter.setSizes([total_width // 2, total_width // 2])

    def add_brain_settings_widget(self):
        brain_group_box = QtWidgets.QGroupBox("Brain Settings")
        brain_group_layout = QtWidgets.QGridLayout()
        brain_group_layout.addWidget(QtWidgets.QLabel("Brain Threshold"), 0, 0)
        brain_group_layout.addWidget(QtWidgets.QLabel("Brain Opacity"), 1, 0)
        brain_group_layout.addWidget(QtWidgets.QLabel("Brain Smoothness"), 2, 0)
        brain_group_layout.addWidget(QtWidgets.QLabel("Image Intensity"), 3, 0)
        brain_group_layout.addWidget(self.brain_threshold_sp, 0, 1, 1, 2)
        brain_group_layout.addWidget(self.brain_opacity_sp, 1, 1, 1, 2)
        brain_group_layout.addWidget(self.brain_smoothness_sp, 2, 1, 1, 2)
        brain_group_layout.addWidget(self.brain_lut_sp, 3, 1, 1, 2)
        brain_group_layout.addWidget(self.brain_projection_cb, 4, 0)
        brain_group_layout.addWidget(self.brain_slicer_cb, 4, 1)
        brain_group_layout.addWidget(self.create_new_separator(), 5, 0, 1, 3)
        brain_group_layout.addWidget(QtWidgets.QLabel("Axial Slice"), 6, 0)
        brain_group_layout.addWidget(QtWidgets.QLabel("Coronal Slice"), 7, 0)
        brain_group_layout.addWidget(QtWidgets.QLabel("Sagittal Slice"), 8, 0)

        # order is important
        slicer_funcs = [self.axial_slice_changed, self.coronal_slice_changed, self.sagittal_slice_changed]
        current_label_row = 6
        extent_index = 5
        for func in slicer_funcs:
            slice_widget = QtWidgets.QSlider(Qt.Qt.Horizontal)
            slice_widget.setDisabled(True)
            self.slicer_widgets.append(slice_widget)
            brain_group_layout.addWidget(slice_widget, current_label_row, 1, 1, 2)
            slice_widget.valueChanged.connect(func)
            slice_widget.setRange(self.brain.extent[extent_index - 1], self.brain.extent[extent_index])
            # ⚡ 改成整数类型，避免 TypeError
            slice_widget.setValue(int(round(self.brain.extent[extent_index] / 2)))
            current_label_row += 1
            extent_index -= 2

        brain_group_box.setLayout(brain_group_layout)
        self.grid.addWidget(brain_group_box, 0, 0, 1, 2)

    def add_task_selection_widget(self):
        """左侧任务选择区"""
        task_box = QtWidgets.QGroupBox("分割任务选择")
        layout = QtWidgets.QVBoxLayout()

        self.task_buttons = {}

        # 中英文任务映射
        task_map = {
            "全身器官": "total",
            "肝叶": "liver_segments",
            "肝脏血管": "liver_vessels",
            "肺部血管": "lung_vessels",
            "肺结节": "lung_nodules",
            "肾囊肿": "kidney_cysts"
        }

        # === 先添加第一个按钮 ===
        first_btn = QtWidgets.QPushButton("全身器官")
        first_btn.setStyleSheet("QPushButton { font-weight: bold; }")
        first_btn.clicked.connect(lambda _, t="total": self.load_task_result(t))
        layout.addWidget(first_btn)
        self.task_buttons["total"] = first_btn

        # === 在第一个按钮后面加两个按钮（同一列）===
        extra_btn1 = QtWidgets.QPushButton("肺")
        extra_btn2 = QtWidgets.QPushButton("肾")


        for b in [extra_btn1, extra_btn2]:
            b.setStyleSheet("QPushButton { font-weight: bold; }")
            layout.addWidget(b)

        # 肺按钮
        extra_btn1.clicked.connect(lambda: self.select_labels_by_task("lung"))
        # 肾按钮
        extra_btn2.clicked.connect(lambda: self.select_labels_by_task("kidney"))

        for cn_name, en_name in list(task_map.items())[1:]:
            btn = QtWidgets.QPushButton(cn_name)
            btn.setStyleSheet("QPushButton { font-weight: bold; }")
            btn.clicked.connect(lambda _, t=en_name: self.load_task_result(t))
            layout.addWidget(btn)
            self.task_buttons[en_name] = btn  # 用英文键保存，方便逻辑使用

        self.show_ct_button = QPushButton("显示影像")
        layout.addWidget(self.show_ct_button)
        self.show_ct_button.setCheckable(True)  # 让它能切换“开/关”状态
        self.show_ct_button.setStyleSheet("background-color: lightblue; font-weight: bold;")
        self.show_ct_button.toggled.connect(self.toggle_ct_visibility)

        task_box.setLayout(layout)

        task_box.setMinimumWidth(100)

        self.grid.addWidget(task_box, 0, 0, 3, 1)

    def select_labels_by_task(self, task_name):
        if task_name == "lung":
            keywords = ["肺", "lung", "结节", "nodule"]
        elif task_name == "kidney":
            keywords = ["肾", "kidney", "囊肿", "cyst"]
        else:
            keywords = []

        for cb, label in self.mask_label_cbs:
            if any(k in label.name for k in keywords):
                cb.setChecked(True)
            else:
                cb.setChecked(False)

        # 更新 VTK 显示
        self.mask_label_checked()

    def detect_modality_from_folder(self,folder_path):
        for root, _, files in os.walk(folder_path):
            for f in files:
                if f.lower().endswith('.dcm'):
                    dcm_path = os.path.join(root, f)
                    try:
                        dcm = pydicom.dcmread(dcm_path, stop_before_pixels=True)
                        modality = getattr(dcm, "Modality", None)
                        if modality:
                            return modality  # 通常是 'CT' 或 'MR'
                    except Exception:
                        continue
        return "Unknown"

    def upload_file(self):
        """上传文件或文件夹（一次选择即可）"""
        dialog = QFileDialog(self, "选择医学影像文件夹或压缩包")
        dialog.setFileMode(QFileDialog.AnyFile)  # 允许选文件或文件夹
        dialog.setOption(QFileDialog.DontUseNativeDialog, True)
        dialog.setNameFilter("压缩包 (*.zip *.rar *.7z);;所有文件 (*)")

        # 允许选择文件夹
        for view in dialog.findChildren((QFileDialog)):
            view.setFileMode(QFileDialog.Directory)

        if dialog.exec_():
            selected_paths = dialog.selectedFiles()
            if not selected_paths:
                return
            path = selected_paths[0]
        else:
            return

        self.uploaded_path = path
        name = os.path.basename(self.uploaded_path)
        self.file_label.setText(f"已选择文件：{name}")

        self.segment_button.setEnabled(True)



    def add_upload_widget(self):

        """添加文件上传按钮和状态标签到右下方"""
        self.upload_button = QtWidgets.QPushButton("上传影像")
        self.upload_button.clicked.connect(self.upload_file)
        self.upload_button.setMinimumHeight(40)
        self.upload_button.setStyleSheet(
            "QPushButton { font-weight: bold; background-color: #4CAF50; color: white; border-radius: 5px; padding: 10px; }")

        # 🆕 新增一个按钮
        self.segment_button = QtWidgets.QPushButton("3d模型显示")
        self.segment_button.setEnabled(False)  # 初始禁用
        self.segment_button.setMinimumHeight(40)
        self.segment_button.setStyleSheet(
            "QPushButton { font-weight: bold; background-color: #2196F3; color: white; border-radius: 5px; padding: 10px; }")
        self.segment_button.clicked.connect(self.run_segmentation_and_visualize)

        upload_group_box = QtWidgets.QGroupBox("文件上传与分割")
        upload_layout = QtWidgets.QVBoxLayout()
        upload_layout.addWidget(self.upload_button)
        upload_layout.addWidget(self.segment_button)
        upload_layout.addWidget(self.file_label)
        upload_group_box.setLayout(upload_layout)
        upload_group_box.setMaximumWidth(200)
        self.grid.addWidget(upload_group_box, 3, 0, 3, 1)

        # 🆕 新增一个按钮：直接加载已有的 .nii.gz 文件
        self.load_existing_button = QtWidgets.QPushButton("加载模型结果")
        self.load_existing_button.setMinimumHeight(40)
        self.load_existing_button.setStyleSheet(
            "QPushButton { font-weight: bold; background-color: #FF9800; color: white; border-radius: 5px; padding: 10px; }")
        self.load_existing_button.clicked.connect(self.load_existing_nii_pair)

        upload_layout.addWidget(self.load_existing_button)

        # # === 新增显示CT影像按钮 ===
        # self.show_ct_button = QPushButton("显示 CT 影像")
        # self.show_ct_button.setCheckable(True)  # 让它能切换“开/关”状态
        # self.show_ct_button.setStyleSheet("background-color: lightblue; font-weight: bold;")
        #
        # # 添加到网格布局第 6 行，第 1 列（索引从 0 开始，所以相当于第7行）
        # self.grid.addWidget(self.show_ct_button, 6, 0, 1, 1)
        #
        # # 绑定点击事件
        # self.show_ct_button.toggled.connect(self.toggle_ct_visibility)

    def load_dicom_series(self, dicom_dir):
        """读取 DICOM 文件夹并初始化 CT 滑块"""

        dcm_files = sorted(glob(os.path.join(dicom_dir, "**/*.dcm"), recursive=True))
        if not dcm_files:
            self.ct_label.setText("未找到 DICOM 文件")
            return
        try:
            slices = [pydicom.dcmread(f).pixel_array for f in dcm_files]
            self.ct_slices = np.stack(slices, axis=0).astype(np.float32)

            # 归一化到 0-255
            self.ct_slices -= np.min(self.ct_slices)
            self.ct_slices /= np.max(self.ct_slices)
            self.ct_slices *= 255
            self.ct_slices = self.ct_slices.astype(np.uint8)

            # 初始化滑块
            self.slice_slider.setMaximum(len(self.ct_slices) - 1)
            self.slice_slider.setValue(len(self.ct_slices) // 2)
            self.slice_slider.setEnabled(True)

            # 绑定滑块变化事件
            self.slice_slider.valueChanged.connect(self.update_ct_slice)

            # 显示中间层
            self.update_ct_slice(self.slice_slider.value())

            # self.show_ct_viewer_in_vtk()

        except Exception as e:
            self.ct_label.setText(f"加载 DICOM 失败: {e}")
            print("❌ 加载 DICOM 失败:", e)


    def load_dicom_series_auto(self, path):
        """自动加载 DICOM 文件夹或 ZIP（支持文件夹中包含 ZIP）"""
        import zipfile, glob, os

        if os.path.isdir(path):
            # 检查文件夹内是否有 ZIP 文件
            zip_files = glob.glob(os.path.join(path, "*.zip"))
            if zip_files:
                zip_path = zip_files[0]
                extract_dir = os.path.join(path, os.path.splitext(os.path.basename(zip_path))[0] + "_unzip")

                if not os.path.exists(extract_dir):
                    os.makedirs(extract_dir, exist_ok=True)
                    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                        zip_ref.extractall(extract_dir)
                    print(f"📦 检测到压缩包 {os.path.basename(zip_path)}，已自动解压到 {extract_dir}")
                else:
                    print(f"📦 发现已存在的解压目录: {extract_dir}")

                dicom_dir = extract_dir
            else:
                dicom_dir = path

        elif path.lower().endswith(".zip"):
            extract_dir = os.path.join(os.path.dirname(path), os.path.splitext(os.path.basename(path))[0] + "_unzip")

            if not os.path.exists(extract_dir):
                os.makedirs(extract_dir, exist_ok=True)
                with zipfile.ZipFile(path, 'r') as zip_ref:
                    zip_ref.extractall(extract_dir)
                print(f"📦 ZIP 文件已解压到: {extract_dir}")
            else:
                print(f"📦 使用已存在的解压目录: {extract_dir}")

            dicom_dir = extract_dir

        else:
            if hasattr(self, "ct_label"):
                self.ct_label.setText("❌ 只支持 DICOM 文件夹或 ZIP 压缩包")
            print("❌ 非法路径：", path)
            return

        print("📂 加载 DICOM 文件夹:", dicom_dir)
        self.load_dicom_series(dicom_dir)


        # self.ct_container.setVisible(True)

    def update_ct_slice(self, index):
        """根据滑块位置更新 CT 切片显示"""
        import numpy as np
        from PyQt5.QtGui import QImage, QPixmap

        if self.ct_slices is None:
            return

        img = self.ct_slices[index]
        h, w = img.shape
        qimg = QImage(img.data, w, h, w, QImage.Format_Grayscale8)
        pix = QPixmap.fromImage(qimg)
        container_width = self.ct_container.width()
        container_height = self.ct_container.height()
        # available_height = container_height - 80  # 减去滑块和边距
        # available_width = container_width - 20
        # target_size = min(available_width, available_height)  # 取较小边

        # ✅ 缩放图片，保持纵横比
        # scaled_pix = pix.scaled(
        #     target_size,
        #     target_size,
        #     Qt.Qt.KeepAspectRatio,
        #     Qt.Qt.SmoothTransformation
        # )
        scaled_pix = pix.scaled(
            container_width,
            container_height,
            Qt.Qt.KeepAspectRatio,
            Qt.Qt.SmoothTransformation
        )

        self.ct_label.setPixmap(scaled_pix)
        # self.ct_label.setPixmap(pix)


    def load_task_result(self, task_name):
        """加载对应任务的分割结果"""
        try:
            base_dir = os.path.join(os.path.dirname(self.uploaded_path))
            base_dir_task = os.path.join(base_dir, task_name)

            nii_path = os.path.join(base_dir, "converted.nii.gz")
            # seg_path = os.path.join(base_dir_task, "segmentation.nii.gz")
            if task_name =="total":
                seg_path = os.path.join(base_dir, "total_final.nii.gz")
            else:
                seg_path = os.path.join(base_dir_task, "segmentation.nii.gz")

            print(f"🧠 加载影像: {nii_path}")
            print(f"🎨 加载掩码: {seg_path}")

            if not os.path.exists(nii_path) or not os.path.exists(seg_path):
                QMessageBox.warning(self, "提示", f"未找到 {task_name} 任务的结果文件，请先执行分割。")
                return

            # 🧹 清理旧渲染器（避免内存冲突）
            if hasattr(self, "renderer"):
                try:
                    # 清空当前渲染内容
                    self.renderer.RemoveAllViewProps()
                    self.render_window.Render()
                except Exception as e:
                    print(f"⚠️ 清理旧渲染器出错: {e}")

            # 🧱 新建 renderer
            self.renderer = vtk.vtkRenderer()
            self.render_window.AddRenderer(self.renderer)

            # 🧩 重新加载影像和分割
            # self.brain = setup_brain(self.renderer, nii_path)
            self.brain=None
            # self.mask = setup_mask(self.renderer, seg_path)
            self.mask = setup_mask(self.renderer, seg_path, task_name)

            # 🔁 刷新
            self.renderer.ResetCamera()
            self.render_window.Render()

            # QMessageBox.information(self, "加载成功", f"{task_name} 可视化加载完成！")

            # 🧩 重新生成 mask 控件
            if hasattr(self, 'mask_settings_group_box'):
                self.grid.removeWidget(self.mask_settings_group_box)
                self.mask_settings_group_box.deleteLater()
                self.mask_label_cbs.clear()

            # 🔁 重新创建对应任务的控件
            self.add_mask_settings_widget(task_name)
            self.mask_label_checked()
            # self.show_ct_viewer_in_vtk()

        except Exception as e:
            print(f"❌ Error in load_nii_files: {e}")
            import traceback
            traceback.print_exc()

    def load_nii_files(self, brain_path, mask_path):
        """
        加载分割结果并在 VTK 中显示
        ✅ 去掉切片滑块，只保留旋转/缩放交互
        1️⃣ 清理旧对象并安全加载新数据
        2️⃣ 保留原始分割彩色可视化效果
        3️⃣ 自动刷新渲染器
        """
        try:
            # ---------------------
            # 1️⃣ 文件校验
            # ---------------------
            if not os.path.exists(brain_path):
                raise FileNotFoundError(f"影像文件不存在: {brain_path}")
            if not os.path.exists(mask_path):
                raise FileNotFoundError(f"掩码文件不存在: {mask_path}")

            print(f"🧠 加载影像: {brain_path}")
            print(f"🎨 加载掩码: {mask_path}")

            # ---------------------
            # 2️⃣ 清空旧渲染对象
            # ---------------------
            self.renderer.RemoveAllViewProps()  # 清除旧 actor
            self.brain = None
            self.mask = None
            self.brain_image_prop = None
            self.brain_slicer_props = []

            # ---------------------
            # 3️⃣ 加载影像与分割
            # ---------------------
            # self.brain = setup_brain(self.renderer, brain_path)
            self.brain = None
            print(f"🧠 Brain labels: {len(self.brain.labels) if self.brain else 0}")
            self.mask = setup_mask(self.renderer, mask_path)
            print(f"🎨 Mask labels: {len(self.mask.labels) if self.mask else 0}")

            # self.add_mask_settings_widget()  # 重新生成 mask 控件（checkbox）
            # self.mask_label_checked()  # 刷新 mask 显示

            # ---------------------
            # 4️⃣ 添加 brain + mask actor 到 renderer
            # ---------------------
            # brain.labels 是 volume 的基础结构
            if hasattr(self.brain, "labels") and self.brain.labels:
                for label in self.brain.labels:
                    if label.actor:
                        self.renderer.AddActor(label.actor)

            # mask.labels 是分割器官的彩色层
            if hasattr(self.mask, "labels") and self.mask.labels:
                for label in self.mask.labels:
                    if label.actor:
                        self.renderer.AddActor(label.actor)

            # ---------------------
            # 5️⃣ 设置 projection（切片可选，但不启用滑块）
            # ---------------------
            # self.brain_image_prop = setup_projection(self.brain, self.renderer)
            # self.brain_slicer_props = setup_slicer(self.renderer, self.brain)

            print(f"✅ 创建了 {len(self.brain_slicer_props)} 个 slicer props (仅用于渲染)")

            if hasattr(self, 'mask_settings_group_box'):
                self.grid.removeWidget(self.mask_settings_group_box)
                self.mask_settings_group_box.deleteLater()
                self.mask_label_cbs.clear()

            self.add_mask_settings_widget()
            self.mask_label_checked()

            # ---------------------
            # 6️⃣ 重置相机并刷新
            # ---------------------
            self.renderer.ResetCamera()
            self.render_window.Render()

            print("✅ 文件加载与分割可视化成功")
            path= os.path.dirname(brain_path)
            self.load_dicom_series_auto(path)

        except Exception as e:
            print("❌ Error in load_nii_files:", str(e))

    def run_segmentation_and_visualize(self):
        """调用 TotalSegmentator 分割并在 VTK 中显示结果"""
        try:
            QMessageBox.information(self, "提示", "开始执行 TotalSegmentator，请稍候...")

            folder_name = os.path.splitext(os.path.basename(self.uploaded_path.rstrip("/\\")))[0]

            output_dir = os.path.join(os.path.dirname(self.uploaded_path), f"{folder_name}_output")
            nii_gz_path, seg_gz_path = self.run_totalseg_from_zip(self.uploaded_path, output_dir)

            QMessageBox.information(self, "分割完成", f"结果已生成！\n影像: {nii_gz_path}\n分割: {seg_gz_path}")

            final_path = self.process_all_masks(output_dir, output_dir)

            # 🧠 加载结果
            # self.load_nii_files(nii_gz_path, seg_gz_path)
            self.load_nii_files(nii_gz_path, final_path)


            for task_btn in self.task_buttons.values():
                task_btn.setEnabled(True)

            self.uploaded_path=nii_gz_path
        except Exception as e:
            QMessageBox.critical(self, "错误", f"分割或加载失败:\n{e}")

    def merge_masks(self, mask_files, output_file):
        """
        合并策略：
        1. Total 提供基础结构（1-117）
        2. liver_segments 覆盖肝脏区域（精细分割）
        3. lung_nodules 的标签 1（肺部轮廓）跳过，肺叶保持不变
        4. 其他子任务直接叠加，通过 VTK 透明度实现视觉重叠
        """
        if output_file is None:
            output_file = "total_final.nii.gz"
        elif os.path.isdir(output_file):
            output_file = os.path.join(output_file, "total_final.nii.gz")

        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        print(f"\n🔷 开始合并：{output_file}")

        # 读取基准尺寸
        base_img = nib.load(mask_files[0])
        affine = base_img.affine
        shape = base_img.get_fdata().shape
        merged = np.zeros(shape, dtype=np.int32)

        # 定义任务偏移量
        task_offsets = {
            "total": 0,
            "lung_vessels": 117,
            "lung_nodules": 119,
            "liver_segments": 121,
            "liver_vessels": 129,
            "kidney_cysts": 131
        }

        # Step 1: 加载 total
        total_path = None
        for p in mask_files:
            parent_dir = os.path.basename(os.path.dirname(p))
            if parent_dir == "total":
                total_path = p
                break

        if total_path:
            print(f"✔️ 加载 total segmentation")
            total_data = nib.load(total_path).get_fdata().astype(np.int32)
            merged[total_data > 0] = total_data[total_data > 0]

        # Step 2: 处理子任务
        other_masks = [p for p in mask_files if p != total_path]

        for p in other_masks:
            task_name = os.path.basename(os.path.dirname(p))

            if task_name not in task_offsets:
                continue

            offset = task_offsets[task_name]
            print(f"\n🔹 处理: {task_name} (偏移 +{offset})")

            mask_data = nib.load(p).get_fdata().astype(np.int32)
            unique_values = np.unique(mask_data)[1:]

            print(f"   原始标签: {list(unique_values)}")

            for orig_val in sorted(unique_values):
                new_label = offset + int(orig_val)

                # 🔹 跳过肺部轮廓（与 total 的肺叶重复）
                if task_name == "lung_nodules" and orig_val == 1:
                    print(f"   跳过标签 {orig_val} -> {new_label}（肺部轮廓，保留 total 肺叶）")
                    continue
                mask_positions = (mask_data == orig_val)
                # 🔹 肝段覆盖肝脏
                if task_name == "liver_segments":
                    can_overwrite = (merged == 5) | (merged == 0)
                    valid_positions = mask_positions & can_overwrite
                    merged[valid_positions] = new_label
                    print(f"   {orig_val} -> {new_label} (覆盖肝脏)")

                # 🔹 其他任务直接叠加（通过 VTK 透明度实现视觉重叠）
                else:
                    merged[mask_positions] = new_label
                    print(f"   {orig_val} -> {new_label} (叠加显示)")

        # Step 3: 保存
        merged_img = nib.Nifti1Image(merged, affine)
        nib.save(merged_img, output_file)

        final_labels = np.unique(merged)[1:]
        print(f"\n🎉 完成！标签范围: {final_labels.min()} ~ {final_labels.max()}")
        print(f"📊 共 {len(final_labels)} 个标签")

        return output_file

    def process_all_masks(self, seg_output_dir, output_file):
        mask_files = []
        for mask_name in ["total", "lung_vessels", "lung_nodules",
                          "liver_segments", "liver_vessels"]:
            seg_path = os.path.join(seg_output_dir, mask_name, "segmentation.nii.gz")
            if os.path.exists(seg_path):
                mask_files.append(seg_path)
            else:
                print(f"⚠ 找不到 {seg_path}")

        # 调用 merge_masks 合并
        print("output_file",output_file)
        final_path=self.merge_masks(mask_files, output_file)

        return final_path

    def run_totalseg_from_zip(self,zip_or_dir_path, output_dir="output", device="gpu"):
        """
        处理医学影像：
        1️⃣ 支持文件夹 / zip / rar / 7z
        2️⃣ 自动递归找到最深层 DICOM 文件夹
        3️⃣ dcm2niix 转换 DICOM -> NIfTI (.nii)
        4️⃣ 调用 TotalSegmentator 生成分割文件
        5️⃣ 输出 .nii.gz 和分割 .nii.gz 路径
        """
        if not os.path.exists(zip_or_dir_path):
            raise FileNotFoundError(f"❌ 文件不存在: {zip_or_dir_path}")

        dicom = os.path.join(output_dir, "dicom")
        os.makedirs(dicom, exist_ok=True)
        print(f"目录是否存在？{os.path.exists(dicom)}")

        # 🔹 上传的是文件夹
        if zip_or_dir_path.lower().endswith(".zip"):
            print("📦 解压 ZIP 压缩包...")
            with zipfile.ZipFile(zip_or_dir_path, 'r') as zip_ref:
                zip_ref.extractall(dicom)
            dicom_dir = dicom
        elif os.path.isdir(zip_or_dir_path):
            print("📁 复制文件夹内容到目标目录...")
            # 将上传文件夹中的所有内容复制到 dicom 目录
            for item in os.listdir(zip_or_dir_path):
                src_path = os.path.join(zip_or_dir_path, item)
                dst_path = os.path.join(dicom, item)
                # 如果是文件夹 -> 递归复制
                if os.path.isdir(src_path):
                    shutil.copytree(src_path, dst_path, dirs_exist_ok=True)
                else:
                    shutil.copy2(src_path, dst_path)

            dicom_dir = dicom

        else:
            raise RuntimeError("❌ 仅支持 ZIP 压缩包或 DICOM 文件夹")

        print(f"解压后的基础目录: {dicom_dir}")

        isct=self.detect_modality_from_folder(dicom_dir)

        print(f"影像类型：{isct}")

        # 🔹 检查 dcm2niix 是否存在
        if shutil.which("dcm2niix") is None:
            raise EnvironmentError("❌ 未检测到 dcm2niix，请先安装： pip install dcm2niix")

        # 确保输出目录存在
        os.makedirs(output_dir, exist_ok=True)

        # 🔄 转换 DICOM → NIfTI
        dicom2nifti.convert_directory(dicom_dir, output_dir)

        nii_files = [f for f in os.listdir(output_dir) if f.endswith(".nii") or f.endswith(".nii.gz")]
        if not nii_files:
            raise RuntimeError("❌ 未找到转换后的 .nii 文件")
        nii_path = os.path.join(output_dir, nii_files[0])

        # ✅ 自动压缩为 .nii.gz（如果还没有）
        if nii_path.endswith(".nii") and not os.path.exists(nii_path + ".gz"):
            print("🗜️ 自动压缩 NIfTI 文件为 .nii.gz ...")
            try:
                img = nib.load(nii_path)
                nii_gz_path = nii_path + ".gz"
                nib.save(img, nii_gz_path)
                print(f"✅ 已生成压缩文件: {nii_gz_path}")
                nii_path = nii_gz_path  # 后续用压缩文件路径
            except Exception as e:
                print(f"⚠️ 压缩失败，继续使用 .nii 原文件: {e}")

        # 🔹 TotalSegmentator 分割
        seg_output_dir = os.path.join(output_dir)
        os.makedirs(seg_output_dir, exist_ok=True)
        if isct=="CT":
            tasks = ["total", "liver_vessels", "lung_vessels", "lung_nodules", "liver_segments","kidney_cysts"]
        else:
            tasks = ["total_mr", "liver_segments_mr"]

        # for task_name in tasks:
        #     print(f"🚀 开始执行任务：{task_name}")
        #     task_output_dir = os.path.join(seg_output_dir, task_name)
        #     os.makedirs(task_output_dir, exist_ok=True)
        #
        #     # total 任务 fast=True，其他任务 fast=False
        #     fast_mode = (task_name == "total")
        #
        #     cmd = [
        #         "TotalSegmentator",
        #         "-i", nii_path,
        #         "-o", os.path.join(task_output_dir, "segmentation"),
        #         "--ml",
        #         "--task", task_name,
        #         "--device", device
        #     ]
        #     if fast_mode:
        #         cmd.append("--fast")
        #
        #     subprocess.run(cmd, check=True)


        print("seg_output_dir 路径:", seg_output_dir)
        print("seg_output_dir 内容:", os.listdir(seg_output_dir))

        # ✅ 自动压缩 TotalSegmentator 输出的 NIfTI 文件
        for task_name in tasks:
            task_seg_dir = os.path.join(output_dir, task_name)
            if not os.path.exists(task_seg_dir):
                continue
            for file in os.listdir(task_seg_dir):
                if file.endswith(".nii") and not file.endswith(".nii.gz"):
                    seg_file = os.path.join(task_seg_dir, file)
                    seg_gz_file = seg_file + ".gz"
                    try:
                        img = nib.load(seg_file)
                        nib.save(img, seg_gz_file)
                        print(f"✅ 压缩成功: {seg_gz_file}")
                    except Exception as e:
                        print(f"⚠️ 压缩 {file} 失败: {e}")

        # shutil.rmtree(temp_dir, ignore_errors=True)

        # 返回两个路径
        nii_gz_path = nii_path if nii_path.endswith(".gz") else nii_path + ".gz"

        print(f"nii_path:{nii_path}")
        print(f"nii_gz_path:{nii_gz_path}")

        seg_gz_path = os.path.join(seg_output_dir, "total","segmentation.nii.gz")

        print("seg_output_dir:", seg_output_dir)


        return nii_gz_path, seg_gz_path


    def load_existing_nii_pair(self):
        """手动选择已经分割好的 .nii.gz 文件并可视化"""
        try:
            QMessageBox.information(self, "选择文件", "请选择原始影像（.nii.gz）文件")
            brain_path, _ = QFileDialog.getOpenFileName(
                self, "选择原始影像文件", "", "NIfTI Files (*.nii.gz *.nii);;All Files (*)"
            )
            if not brain_path:
                return

            QMessageBox.information(self, "选择文件", "请选择分割结果（.nii.gz）文件")
            mask_path, _ = QFileDialog.getOpenFileName(
                self, "选择分割结果文件", "", "NIfTI Files (*.nii.gz *.nii);;All Files (*)"
            )
            if not mask_path:
                return

            self.uploaded_path = brain_path
            self.output_dir = os.path.dirname(os.path.dirname(brain_path))

            print(f"🧠 手动加载 NIfTI:\n 影像: {brain_path}\n 分割: {mask_path}")
            self.load_nii_files(brain_path, mask_path)



        except Exception as e:
            QMessageBox.critical(self, "错误", f"加载 NIfTI 文件失败:\n{e}")

    def enable_control_widgets(self):
        """延迟加载交互控件，确保 VTK 渲染窗口已稳定"""
        try:
            if hasattr(self, 'brain') and self.brain:
                self.add_brain_settings_widget()
            if hasattr(self, 'mask') and self.mask:
                self.add_mask_settings_widget()
            self.add_views_widget()
            print("✅ 控件区加载完成（安全）")
        except Exception as e:
            print(f"⚠️ 启用控件区时出错: {e}")

    def axial_slice_changed(self):
        pos = self.slicer_widgets[0].value()
        self.brain_slicer_props[0].SetDisplayExtent(self.brain.extent[0], self.brain.extent[1], self.brain.extent[2],
                                                    self.brain.extent[3], pos, pos)
        self.render_window.Render()

    def coronal_slice_changed(self):
        pos = self.slicer_widgets[1].value()
        self.brain_slicer_props[1].SetDisplayExtent(self.brain.extent[0], self.brain.extent[1], pos, pos,
                                                    self.brain.extent[4], self.brain.extent[5])
        self.render_window.Render()

    def sagittal_slice_changed(self):
        pos = self.slicer_widgets[2].value()
        self.brain_slicer_props[2].SetDisplayExtent(pos, pos, self.brain.extent[2], self.brain.extent[3],
                                                    self.brain.extent[4], self.brain.extent[5])
        self.render_window.Render()

    def add_mask_settings_widget(self,task_name="total"):
        mask_settings_group_box = QtWidgets.QGroupBox("Mask Settings")
        mask_settings_layout = QtWidgets.QGridLayout()
        mask_settings_layout.addWidget(QtWidgets.QLabel("Mask Opacity"), 0, 0)
        mask_settings_layout.addWidget(QtWidgets.QLabel("Mask Smoothness"), 1, 0)
        mask_settings_layout.addWidget(self.mask_opacity_sp, 0, 1)
        mask_settings_layout.addWidget(self.mask_smoothness_sp, 1, 1)
        mask_multi_color_radio = QtWidgets.QRadioButton("Multi Color")
        mask_multi_color_radio.setChecked(True)
        mask_multi_color_radio.clicked.connect(self.mask_multi_color_radio_checked)
        mask_single_color_radio = QtWidgets.QRadioButton("Single Color")
        mask_single_color_radio.clicked.connect(self.mask_single_color_radio_checked)
        mask_settings_layout.addWidget(mask_multi_color_radio, 2, 0)
        mask_settings_layout.addWidget(mask_single_color_radio, 2, 1)
        mask_settings_layout.addWidget(self.create_new_separator(), 3, 0, 1, 2)

        from class_map import class_map

        label_map = class_map.get(task_name, class_map["total"])
        # self.mask_settings_group_box = QtWidgets.QGroupBox("器官显示控制")
        self.mask_settings_group_box = QtWidgets.QGroupBox("")
        layout = QtWidgets.QHBoxLayout()

        self.mask_label_cbs = []

        # total 任务只显示肝肾肺
        if task_name == "total":
            visible_organs = {"左肾", "右肾", "右肾上腺", "左肾上腺", "左肺上叶", "左肺下页", "右肺上叶",
                              "右肺中叶", "右肺下页",
                              "左肾囊肿", "右肾囊肿", "肺部血管", "气管与支气管", "肺结节", "肝段Ⅰ", "肝段Ⅱ",
                              "肝段Ⅲ", "肝段Ⅳ",
                              "肝段Ⅴ", "肝段Ⅵ", "肝段Ⅶ", "肝段Ⅷ", "肝脏血管", "肝脏肿瘤"}
        else:
            visible_organs = set(label_map.values())

        from class_map import class_map
        label_map = class_map.get(task_name, class_map["total"])

        # 定义显示器官和默认透明度
        organ_display_config = {
            # 父器官：半透明
            "肝脏": 0.3,
            "左肾": 0.4,
            "右肾": 0.4,
            "左肺上叶": 0.3,
            "左肺下页": 0.3,
            "右肺上叶": 0.3,
            "右肺中叶": 0.3,
            "右肺下页": 0.3,

            # 子结构：不透明
            "肺部血管": 0.8,
            "气管与支气管": 0.8,
            "肺结节": 0.9,
            "肝段Ⅰ": 0.7,
            "肝段Ⅱ": 0.7,
            "肝段Ⅲ": 0.7,
            "肝段Ⅳ": 0.7,
            "肝段Ⅴ": 0.7,
            "肝段Ⅵ": 0.7,
            "肝段Ⅶ": 0.7,
            "肝段Ⅷ": 0.7,
            "肝脏血管": 0.8,
            "肝脏肿瘤": 0.9,
            "左肾囊肿": 0.8,
            "右肾囊肿": 0.8
        }

        self.mask_label_cbs = []

        for label in self.mask.labels:
            if label.name in visible_organs:
                cb = QtWidgets.QCheckBox(label.name)
                cb.setChecked(label.property.GetOpacity() > 0.5)
                cb.clicked.connect(self.mask_label_checked)
                layout.addWidget(cb)
                self.mask_label_cbs.append((cb, label))
            else:
                # total 任务下非目标器官半透明
                if task_name == "total":
                    label.property.SetOpacity(0.1)

        self.mask_settings_group_box.setLayout(layout)
        self.grid.addWidget(self.mask_settings_group_box, 6, 1, 1, 13)

    def add_views_widget(self):
        axial_view = QtWidgets.QPushButton("轴状面")
        coronal_view = QtWidgets.QPushButton("冠状面")
        sagittal_view = QtWidgets.QPushButton("矢状面")
        views_box = QtWidgets.QGroupBox("视角")
        views_box.setMaximumWidth(200)
        views_box_layout = QtWidgets.QHBoxLayout()
        views_box_layout.addWidget(axial_view)
        views_box_layout.addWidget(coronal_view)
        views_box_layout.addWidget(sagittal_view)
        views_box.setLayout(views_box_layout)
        self.grid.addWidget(views_box, 6, 0, 1, 1)
        axial_view.clicked.connect(self.set_axial_view)
        coronal_view.clicked.connect(self.set_coronal_view)
        sagittal_view.clicked.connect(self.set_sagittal_view)

    @staticmethod
    def create_new_picker(max_value, min_value, step, picker_value, value_changed_func):
        if isinstance(max_value, int):
            picker = QtWidgets.QSpinBox()
        else:
            picker = QtWidgets.QDoubleSpinBox()

        picker.setMaximum(max_value)
        picker.setMinimum(min_value)
        picker.setSingleStep(step)
        picker.setValue(picker_value)
        picker.valueChanged.connect(value_changed_func)
        return picker

    def add_brain_projection(self):
        projection_cb = QtWidgets.QCheckBox("Projection")
        projection_cb.clicked.connect(self.brain_projection_vc)
        return projection_cb

    def mask_label_checked(self):
        for i, (cb, label) in enumerate(self.mask_label_cbs):
            if cb.isChecked():
                label.property.SetOpacity(self.mask_opacity_sp.value())
            elif cb.isEnabled():  # labels without data are disabled
                label.property.SetOpacity(0)
        self.render_window.Render()

    def mask_single_color_radio_checked(self):
        for label in self.mask.labels:
            if label.property:
                label.property.SetColor(MASK_COLORS[0])
        self.render_window.Render()

    def mask_multi_color_radio_checked(self):
        for label in self.mask.labels:
            if label.property:
                label.property.SetColor(label.color)
        self.render_window.Render()

    def brain_projection_vc(self):
        projection_checked = self.brain_projection_cb.isChecked()
        self.brain_slicer_cb.setDisabled(projection_checked)  # disable slicer checkbox, cant use both at same time
        self.brain_image_prop.SetOpacity(projection_checked)
        self.render_window.Render()

    def brain_slicer_vc(self):
        slicer_checked = self.brain_slicer_cb.isChecked()

        for widget in self.slicer_widgets:
            widget.setEnabled(slicer_checked)

        self.brain_projection_cb.setDisabled(slicer_checked)  # disable projection checkbox, cant use both at same time
        for prop in self.brain_slicer_props:
            prop.GetProperty().SetOpacity(slicer_checked)
        self.render_window.Render()

    def brain_opacity_vc(self):
        opacity = round(self.brain_opacity_sp.value(), 2)
        self.brain.labels[0].property.SetOpacity(opacity)
        self.render_window.Render()

    def brain_threshold_vc(self):
        self.process_changes()
        threshold = self.brain_threshold_sp.value()
        self.brain.labels[0].extractor.SetValue(0, threshold)
        self.render_window.Render()

    def brain_smoothness_vc(self):
        self.process_changes()
        smoothness = self.brain_smoothness_sp.value()
        self.brain.labels[0].smoother.SetNumberOfIterations(smoothness)
        self.render_window.Render()

    def mask_opacity_vc(self):
        opacity = round(self.mask_opacity_sp.value(), 2)
        for i, label in enumerate(self.mask.labels):
            if label.property and self.mask_label_cbs[i].isChecked():
                label.property.SetOpacity(opacity)
        self.render_window.Render()

    def mask_smoothness_vc(self):
        self.process_changes()
        smoothness = self.mask_smoothness_sp.value()
        for label in self.mask.labels:
            if label.smoother:
                label.smoother.SetNumberOfIterations(smoothness)
        self.render_window.Render()

    def set_axial_view(self):
        self.renderer.ResetCamera()
        fp = self.renderer.GetActiveCamera().GetFocalPoint()
        p = self.renderer.GetActiveCamera().GetPosition()
        dist = math.sqrt((p[0] - fp[0]) ** 2 + (p[1] - fp[1]) ** 2 + (p[2] - fp[2]) ** 2)
        self.renderer.GetActiveCamera().SetPosition(fp[0], fp[1], fp[2] + dist)
        self.renderer.GetActiveCamera().SetViewUp(0.0, 1.0, 0.0)
        self.renderer.GetActiveCamera().Zoom(1.8)
        self.render_window.Render()


    def set_coronal_view(self):
        self.renderer.ResetCamera()
        fp = self.renderer.GetActiveCamera().GetFocalPoint()
        p = self.renderer.GetActiveCamera().GetPosition()
        dist = math.sqrt((p[0] - fp[0]) ** 2 + (p[1] - fp[1]) ** 2 + (p[2] - fp[2]) ** 2)
        # 相机位置在焦点的 +Y 方向
        self.renderer.GetActiveCamera().SetPosition(fp[0], fp[1] + dist, fp[2])
        # 顺时针旋转180°，Z轴向下
        self.renderer.GetActiveCamera().SetViewUp(0.0, 0.0, -1.0)
        self.renderer.GetActiveCamera().Zoom(1.8)
        self.render_window.Render()

    def set_sagittal_view(self):
        self.renderer.ResetCamera()
        fp = self.renderer.GetActiveCamera().GetFocalPoint()
        p = self.renderer.GetActiveCamera().GetPosition()
        dist = math.sqrt((p[0] - fp[0]) ** 2 + (p[1] - fp[1]) ** 2 + (p[2] - fp[2]) ** 2)
        # 相机在 +X（右侧），看向 -X（左侧）
        self.renderer.GetActiveCamera().SetPosition(fp[0] + dist, fp[1], fp[2])
        # Z轴反转（头朝上）
        self.renderer.GetActiveCamera().SetViewUp(0.0, 0.0, -1.0)
        self.renderer.GetActiveCamera().Zoom(1.8)
        self.render_window.Render()

    @staticmethod
    def create_new_separator():
        horizontal_line = QtWidgets.QWidget()
        horizontal_line.setFixedHeight(1)
        horizontal_line.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        horizontal_line.setStyleSheet("background-color: #c8c8c8;")
        return horizontal_line

    def process_changes(self):
        for _ in range(10):
            self.app.processEvents()
            time.sleep(0.1)
