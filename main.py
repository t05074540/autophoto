import sys
import os
import json
import ctypes
from datetime import datetime

import pyautogui
import pygetwindow as gw
import win32gui
import win32ui
from PIL import Image

from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QVBoxLayout,
    QHBoxLayout, QSpinBox, QFileDialog, QComboBox, QCheckBox,
    QGroupBox
)
from PyQt5.QtCore import QTimer


SETTINGS_FILE = "settings.json"


class ScreenshotApp(QWidget):

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Windows 雙視窗定時截圖工具")
        self.setGeometry(300, 120, 650, 780)

        self.save_path = os.path.join(os.getcwd(), "screenshots")
        self.windows = []
        self.settings = self.load_settings()

        self.timer = QTimer()
        self.timer.timeout.connect(self.take_screenshot)

        self.init_ui()
        self.refresh_windows()
        self.apply_settings()

    def init_ui(self):
        layout = QVBoxLayout()

        layout.addWidget(QLabel("截圖模式"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItems([
            "背景截圖優先",
            "一般螢幕截圖",
            "只用背景截圖"
        ])
        layout.addWidget(self.mode_combo)

        layout.addWidget(QLabel("選擇第 1 個要截圖的程式視窗"))
        self.window_combo_1 = QComboBox()
        layout.addWidget(self.window_combo_1)

        self.group1 = self.create_crop_group("視窗 1 範圍")
        layout.addWidget(self.group1)

        layout.addWidget(QLabel("選擇第 2 個要截圖的程式視窗"))
        self.window_combo_2 = QComboBox()
        layout.addWidget(self.window_combo_2)

        self.group2 = self.create_crop_group("視窗 2 範圍")
        layout.addWidget(self.group2)

        self.refresh_button = QPushButton("重新整理視窗清單")
        self.refresh_button.clicked.connect(self.refresh_windows)
        layout.addWidget(self.refresh_button)

        layout.addWidget(QLabel("截圖間隔（秒）"))
        self.interval_box = QSpinBox()
        self.interval_box.setMinimum(1)
        self.interval_box.setMaximum(86400)
        self.interval_box.setValue(60)
        layout.addWidget(self.interval_box)

        self.folder_button = QPushButton("選擇儲存資料夾")
        self.folder_button.clicked.connect(self.select_folder)
        layout.addWidget(self.folder_button)

        self.save_settings_button = QPushButton("儲存目前設定")
        self.save_settings_button.clicked.connect(self.save_current_settings)
        layout.addWidget(self.save_settings_button)

        self.start_button = QPushButton("開始截圖")
        self.start_button.clicked.connect(self.start_capture)
        layout.addWidget(self.start_button)

        self.stop_button = QPushButton("停止截圖")
        self.stop_button.clicked.connect(self.stop_capture)
        layout.addWidget(self.stop_button)

        self.status = QLabel("狀態：停止")
        layout.addWidget(self.status)

        self.setLayout(layout)

    def create_crop_group(self, title):
        group = QGroupBox(title)
        layout = QVBoxLayout()

        checkbox = QCheckBox("啟用指定範圍截圖")
        layout.addWidget(checkbox)

        x_box = self.create_spinbox(0, 10000, 0)
        y_box = self.create_spinbox(0, 10000, 0)
        w_box = self.create_spinbox(1, 10000, 800)
        h_box = self.create_spinbox(1, 10000, 600)

        layout.addLayout(self.create_row("X", x_box))
        layout.addLayout(self.create_row("Y", y_box))
        layout.addLayout(self.create_row("寬度", w_box))
        layout.addLayout(self.create_row("高度", h_box))

        group.checkbox = checkbox
        group.x_box = x_box
        group.y_box = y_box
        group.w_box = w_box
        group.h_box = h_box
        group.setLayout(layout)

        return group

    def create_spinbox(self, min_value, max_value, default_value):
        box = QSpinBox()
        box.setMinimum(min_value)
        box.setMaximum(max_value)
        box.setValue(default_value)
        return box

    def create_row(self, text, widget):
        row = QHBoxLayout()
        row.addWidget(QLabel(text))
        row.addWidget(widget)
        return row

    def load_settings(self):
        if not os.path.exists(SETTINGS_FILE):
            return {}

        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            return {}

    def save_current_settings(self):
        data = {
            "save_path": self.save_path,
            "interval": self.interval_box.value(),
            "mode": self.mode_combo.currentText(),
            "window_1_title": self.window_combo_1.currentText(),
            "window_2_title": self.window_combo_2.currentText(),
            "window_1_crop": self.get_crop_data(self.group1),
            "window_2_crop": self.get_crop_data(self.group2)
        }

        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)

        self.status.setText("設定已儲存")

    def apply_settings(self):
        if not self.settings:
            return

        self.save_path = self.settings.get("save_path", self.save_path)
        self.interval_box.setValue(self.settings.get("interval", 60))

        mode_index = self.mode_combo.findText(
            self.settings.get("mode", "背景截圖優先")
        )
        if mode_index >= 0:
            self.mode_combo.setCurrentIndex(mode_index)

        self.set_combo_by_text(
            self.window_combo_1,
            self.settings.get("window_1_title", "")
        )

        self.set_combo_by_text(
            self.window_combo_2,
            self.settings.get("window_2_title", "")
        )

        self.set_crop_data(
            self.group1,
            self.settings.get("window_1_crop", {})
        )

        self.set_crop_data(
            self.group2,
            self.settings.get("window_2_crop", {})
        )

        self.status.setText("已載入上次設定")

    def set_combo_by_text(self, combo, text):
        if not text:
            return

        index = combo.findText(text)

        if index >= 0:
            combo.setCurrentIndex(index)

    def get_crop_data(self, group):
        return {
            "enabled": group.checkbox.isChecked(),
            "x": group.x_box.value(),
            "y": group.y_box.value(),
            "w": group.w_box.value(),
            "h": group.h_box.value()
        }

    def set_crop_data(self, group, data):
        if not data:
            return

        group.checkbox.setChecked(data.get("enabled", False))
        group.x_box.setValue(data.get("x", 0))
        group.y_box.setValue(data.get("y", 0))
        group.w_box.setValue(data.get("w", 800))
        group.h_box.setValue(data.get("h", 600))

    def refresh_windows(self):
        old_1 = self.window_combo_1.currentText() if hasattr(self, "window_combo_1") else ""
        old_2 = self.window_combo_2.currentText() if hasattr(self, "window_combo_2") else ""

        self.window_combo_1.clear()
        self.window_combo_2.clear()
        self.windows.clear()

        for window in gw.getAllWindows():
            try:
                title = window.title.strip()

                if title and window.width > 0 and window.height > 0:
                    self.windows.append(window)
                    self.window_combo_1.addItem(title)
                    self.window_combo_2.addItem(title)
            except:
                pass

        self.set_combo_by_text(self.window_combo_1, old_1)
        self.set_combo_by_text(self.window_combo_2, old_2)

        self.status.setText(f"找到 {len(self.windows)} 個視窗")

    def select_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "選擇儲存資料夾")

        if folder:
            self.save_path = folder
            self.status.setText(f"儲存位置：{folder}")
            self.save_current_settings()

    def start_capture(self):
        if self.window_combo_1.currentIndex() < 0 or self.window_combo_2.currentIndex() < 0:
            self.status.setText("請先選擇兩個視窗")
            return

        self.save_current_settings()

        interval = self.interval_box.value() * 1000
        self.timer.start(interval)

        self.status.setText("狀態：執行中")
        self.take_screenshot()

    def stop_capture(self):
        self.timer.stop()
        self.save_current_settings()
        self.status.setText("狀態：停止，設定已儲存")

    def capture_window_by_printwindow(self, hwnd, crop_region=None):
        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        width = right - left
        height = bottom - top

        if width <= 0 or height <= 0:
            return None

        hwnd_dc = win32gui.GetWindowDC(hwnd)
        mfc_dc = win32ui.CreateDCFromHandle(hwnd_dc)
        save_dc = mfc_dc.CreateCompatibleDC()

        bitmap = win32ui.CreateBitmap()
        bitmap.CreateCompatibleBitmap(mfc_dc, width, height)
        save_dc.SelectObject(bitmap)

        result = ctypes.windll.user32.PrintWindow(
            hwnd,
            save_dc.GetSafeHdc(),
            2
        )

        bmpinfo = bitmap.GetInfo()
        bmpstr = bitmap.GetBitmapBits(True)

        img = Image.frombuffer(
            "RGB",
            (bmpinfo["bmWidth"], bmpinfo["bmHeight"]),
            bmpstr,
            "raw",
            "BGRX",
            0,
            1
        )

        win32gui.DeleteObject(bitmap.GetHandle())
        save_dc.DeleteDC()
        mfc_dc.DeleteDC()
        win32gui.ReleaseDC(hwnd, hwnd_dc)

        if result != 1:
            return None

        if self.is_black_image(img):
            return None

        if crop_region:
            x, y, w, h = crop_region
            img = img.crop((x, y, x + w, y + h))

        return img

    def capture_window_by_screen(self, hwnd, crop_region=None):
        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        width = right - left
        height = bottom - top

        if width <= 0 or height <= 0:
            return None

        screenshot = pyautogui.screenshot(
            region=(left, top, width, height)
        )

        if crop_region:
            x, y, w, h = crop_region
            screenshot = screenshot.crop((x, y, x + w, y + h))

        return screenshot

    def is_black_image(self, img):
        small = img.resize((20, 20))
        pixels = list(small.getdata())

        avg = sum(
            r + g + b
            for r, g, b in pixels
        ) / (len(pixels) * 3)

        return avg < 5

    def capture_window(self, hwnd, save_path, crop_region=None):
        mode = self.mode_combo.currentText()
        img = None

        if mode == "一般螢幕截圖":
            img = self.capture_window_by_screen(hwnd, crop_region)

        elif mode == "只用背景截圖":
            img = self.capture_window_by_printwindow(hwnd, crop_region)

        else:
            img = self.capture_window_by_printwindow(hwnd, crop_region)

            if img is None:
                img = self.capture_window_by_screen(hwnd, crop_region)

        if img is None:
            return False

        img.save(save_path)
        return True

    def safe_filename(self, text):
        safe = "".join(
            c for c in text
            if c not in r'\/:*?"<>|'
        ).strip()

        return safe[:80] if safe else "未命名視窗"

    def generate_filepath(self, window_title, index_name, timestamp):
        safe_title = self.safe_filename(window_title)
        date_folder = datetime.now().strftime("%Y-%m-%d")

        final_folder = os.path.join(self.save_path, date_folder)
        os.makedirs(final_folder, exist_ok=True)

        filename = f"{index_name}_{safe_title}_{timestamp}.png"
        filepath = os.path.join(final_folder, filename)

        return filepath, filename

    def get_crop_region(self, group):
        if not group.checkbox.isChecked():
            return None

        return (
            group.x_box.value(),
            group.y_box.value(),
            group.w_box.value(),
            group.h_box.value()
        )

    def take_one_window(self, combo, group, index_name, timestamp):
        index = combo.currentIndex()

        if index < 0 or index >= len(self.windows):
            return False, f"{index_name}：沒有可截圖的視窗"

        window = self.windows[index]
        hwnd = window._hWnd
        title = combo.currentText()

        filepath, filename = self.generate_filepath(
            title,
            index_name,
            timestamp
        )

        success = self.capture_window(
            hwnd,
            filepath,
            self.get_crop_region(group)
        )

        if success:
            return True, f"{index_name} 已儲存"

        return False, f"{index_name} 截圖失敗"

    def take_screenshot(self):
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S-%f")[:-3]

        try:
            success_1, msg_1 = self.take_one_window(
                self.window_combo_1,
                self.group1,
                "視窗1",
                timestamp
            )

            success_2, msg_2 = self.take_one_window(
                self.window_combo_2,
                self.group2,
                "視窗2",
                timestamp
            )

            self.status.setText(f"{msg_1} / {msg_2}")

        except Exception as e:
            self.status.setText(f"錯誤：{str(e)}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ScreenshotApp()
    window.show()
    sys.exit(app.exec_())