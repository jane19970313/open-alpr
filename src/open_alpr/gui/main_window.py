"""PySide6 HUD for live ANPR camera monitoring and engine tuning."""

from __future__ import annotations

import sys
from pathlib import Path

import yaml
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QFrame,
    QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton,
    QSplitter, QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from open_alpr.gui.camera_worker import CameraWorker
from open_alpr.anpr.recognition.registry import available_engines

ROOT = Path.cwd()
CAMERAS_CONFIG = ROOT / "config" / "cameras.yaml"
CAMERAS_LOCAL_CONFIG = ROOT / "config" / "cameras.local.yaml"
ANPR_CONFIG = ROOT / "config" / "anpr.yaml"
ANPR_LOCAL_CONFIG = ROOT / "config" / "anpr.local.yaml"

DARK_STYLE = """
QMainWindow, QWidget { background: #0b1118; color: #dce7ef; font-family: 'DejaVu Sans'; }
QFrame#Panel { background: #111c27; border: 1px solid #203443; border-radius: 10px; }
QLabel#Muted { color: #7890a3; }
QLabel#Metric { color: #54e0c0; font-size: 25px; font-weight: 700; }
QLabel#Section { color: #83a9bd; font-size: 10px; font-weight: 700; letter-spacing: 2px; }
QPushButton { background: #183344; border: 1px solid #2a5366; border-radius: 7px;
              padding: 10px 15px; color: #dff8f2; font-weight: 700; }
QPushButton:hover { background: #20506a; }
QPushButton:disabled { color: #526371; background: #17212a; }
QPushButton#Primary { background: #087f72; border-color: #16b8a0; }
QPushButton#Danger { background: #542b35; border-color: #914353; }
QLineEdit, QComboBox, QDoubleSpinBox { background: #0b151e; border: 1px solid #2a4152;
    border-radius: 6px; padding: 8px; color: #e4f2f7; min-height: 20px; }
QTableWidget { background: #0d1721; alternate-background-color: #111e2a;
    border: 1px solid #203443; gridline-color: #203443; }
QHeaderView::section { background: #172735; color: #8eacbf; padding: 7px; border: 0; }
QTabWidget::pane { border: 1px solid #203443; border-radius: 8px; }
QTabBar::tab { background: #111c27; color: #7890a3; padding: 9px 16px; }
QTabBar::tab:selected { color: #54e0c0; border-bottom: 2px solid #54e0c0; }
"""


def load_yaml(path: Path, fallback: Path) -> dict:
    selected = path if path.is_file() else fallback
    if not selected.is_file():
        return {}
    with selected.open("r", encoding="utf-8") as stream:
        return yaml.safe_load(stream) or {}


class SettingsDialog(QDialog):
    def __init__(self, camera: dict, anpr: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("SYSTEM CONFIGURATION")
        self.setMinimumWidth(560)
        self.anpr = anpr
        tabs = QTabWidget()
        camera_page = QWidget()
        camera_form = QFormLayout(camera_page)
        self.camera_id = QLineEdit(str(camera.get("id", "entrance_01")))
        self.source = QLineEdit(str(camera.get("source", "")))
        self.role = QComboBox()
        self.role.addItems(["entry", "exit", "monitor"])
        self.role.setCurrentText(str(camera.get("role", "entry")))
        self.sample_fps = QDoubleSpinBox()
        self.sample_fps.setRange(0.2, 30.0)
        self.sample_fps.setSingleStep(0.5)
        self.sample_fps.setValue(float(camera.get("sample_fps", 5.0)))
        camera_form.addRow("Camera ID", self.camera_id)
        camera_form.addRow("RTSP URL", self.source)
        camera_form.addRow("Lane role", self.role)
        camera_form.addRow("Sampling FPS", self.sample_fps)
        tabs.addTab(camera_page, "CAMERA")

        engine_page = QWidget()
        engine_form = QFormLayout(engine_page)
        self.backend = QComboBox()
        for engine_name, engine_label in available_engines().items():
            self.backend.addItem(engine_label, engine_name)
        current_engine = str(anpr.get("engine", {}).get("name", "fast_alpr"))
        current_index = self.backend.findData(current_engine)
        if current_index >= 0:
            self.backend.setCurrentIndex(current_index)
        else:
            self.backend.addItem(f"{current_engine} (not installed)", current_engine)
            self.backend.setCurrentIndex(self.backend.count() - 1)
        self.detector = QLineEdit(str(anpr.get("engine", {}).get("detector_model", "")))
        self.ocr = QLineEdit(str(anpr.get("engine", {}).get("ocr_model", "")))
        temporal = anpr.get("temporal", {})
        self.min_det = QDoubleSpinBox()
        self.min_det.setRange(0.0, 1.0)
        self.min_det.setSingleStep(0.05)
        self.min_det.setValue(float(temporal.get("min_mean_detection_confidence", 0.60)))
        self.min_ocr = QDoubleSpinBox()
        self.min_ocr.setRange(0.0, 1.0)
        self.min_ocr.setSingleStep(0.05)
        self.min_ocr.setValue(float(temporal.get("min_mean_ocr_confidence", 0.85)))
        self.min_count = QDoubleSpinBox()
        self.min_count.setDecimals(0)
        self.min_count.setRange(1, 20)
        self.min_count.setValue(float(temporal.get("min_observations", 2)))
        engine_form.addRow("Recognition backend", self.backend)
        engine_form.addRow("Detector model", self.detector)
        engine_form.addRow("OCR model", self.ocr)
        engine_form.addRow("Min. detector confidence", self.min_det)
        engine_form.addRow("Min. OCR confidence", self.min_ocr)
        engine_form.addRow("Min. repeated readings", self.min_count)
        tabs.addTab(engine_page, "ENGINE LAB")

        layout = QVBoxLayout(self)
        layout.addWidget(tabs)
        note = QLabel(
            "FastALPR is built in. Other installed ALPR providers appear in this selector "
            "when they register an open_alpr.engines adapter. Detector/OCR model fields are "
            "used by FastALPR; provider-specific settings can be supplied in the local YAML. "
            "Changes apply after restarting the live session."
        )
        note.setObjectName("Muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        buttons = QHBoxLayout()
        cancel = QPushButton("CANCEL")
        save = QPushButton("SAVE CONFIGURATION")
        save.setObjectName("Primary")
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self.accept)
        buttons.addStretch(1)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)

    def values(self) -> tuple[dict, dict]:
        camera = {
            "id": self.camera_id.text().strip(),
            "role": self.role.currentText(),
            "enabled": True,
            "source": self.source.text().strip(),
            "sample_fps": self.sample_fps.value(),
        }
        anpr = dict(self.anpr)
        anpr["engine"] = {
            "name": self.backend.currentData(),
            "detector_model": self.detector.text().strip(),
            "ocr_model": self.ocr.text().strip(),
        }
        temporal = dict(anpr.get("temporal", {}))
        temporal.update({
            "min_mean_detection_confidence": self.min_det.value(),
            "min_mean_ocr_confidence": self.min_ocr.value(),
            "min_observations": int(self.min_count.value()),
        })
        anpr["temporal"] = temporal
        return camera, anpr


class HudMainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("OPEN-ALPR  |  INTELLIGENT ENTRY CONTROL")
        self.resize(1540, 920)
        self.camera_config = load_yaml(CAMERAS_LOCAL_CONFIG, CAMERAS_CONFIG)
        cameras = self.camera_config.get("cameras", [])
        self.camera = next((item for item in cameras if item.get("enabled", True)), {})
        self.anpr_config = load_yaml(ANPR_LOCAL_CONFIG, ANPR_CONFIG)
        self.worker: CameraWorker | None = None
        self.observation_total = 0
        self.event_total = 0
        self._build_ui()
        self._set_connection(False, "STANDBY")
        self.stop_button.setEnabled(False)

    def _panel(self, title: str) -> tuple[QFrame, QVBoxLayout]:
        frame = QFrame()
        frame.setObjectName("Panel")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(15, 13, 15, 15)
        heading = QLabel(title)
        heading.setObjectName("Section")
        layout.addWidget(heading)
        return frame, layout

    def _build_ui(self):
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(18, 15, 18, 18)
        root.setSpacing(12)

        header = QHBoxLayout()
        title_stack = QVBoxLayout()
        brand = QLabel("OPEN-ALPR")
        brand.setStyleSheet("font-size:22px;font-weight:800;letter-spacing:3px;color:#e7f5fa;")
        sub = QLabel("AUTOMATED NUMBER PLATE RECOGNITION  /  CONTROL HUD")
        sub.setObjectName("Muted")
        title_stack.addWidget(brand)
        title_stack.addWidget(sub)
        header.addLayout(title_stack)
        header.addStretch(1)
        self.connection = QLabel("●  STANDBY")
        self.connection.setStyleSheet("color:#e5b65c;font-weight:700;letter-spacing:1px;")
        header.addWidget(self.connection)
        header.addSpacing(20)
        live_tag = QLabel("LOCAL INFERENCE  •  LIVE MONITOR")
        live_tag.setObjectName("Muted")
        header.addWidget(live_tag)
        root.addLayout(header)

        metrics = QHBoxLayout()
        self.metric_camera = self._metric_card("CAMERA", "OFFLINE")
        self.metric_fps = self._metric_card("SAMPLING", "— FPS")
        self.metric_plates = self._metric_card("OBSERVATIONS", "0")
        self.metric_events = self._metric_card("VEHICLE EVENTS", "0")
        for card in (self.metric_camera, self.metric_fps, self.metric_plates, self.metric_events):
            metrics.addWidget(card)
        root.addLayout(metrics)

        splitter = QSplitter(Qt.Horizontal)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        video_panel, video_layout = self._panel("01  /  LIVE CAMERA FEED")
        self.video = QLabel("NO CAMERA SIGNAL\n\nConfigure an RTSP source to begin")
        self.video.setAlignment(Qt.AlignCenter)
        self.video.setMinimumSize(580, 360)
        self.video.setStyleSheet(
            "background:#050a0f;color:#547080;border:1px solid #203443;"
            "border-radius:7px;font-size:15px;letter-spacing:2px;"
        )
        video_layout.addWidget(self.video, 1)
        self.video_meta = QLabel("SOURCE: —")
        self.video_meta.setObjectName("Muted")
        video_layout.addWidget(self.video_meta)
        left_layout.addWidget(video_panel, 1)

        control_panel, control_layout = self._panel("02  /  SESSION CONTROL")
        controls = QHBoxLayout()
        self.start_button = QPushButton("▶  START MONITORING")
        self.start_button.setObjectName("Primary")
        self.stop_button = QPushButton("■  STOP")
        self.stop_button.setObjectName("Danger")
        self.settings_button = QPushButton("⚙  CONFIGURATION")
        self.start_button.clicked.connect(self.start_monitoring)
        self.stop_button.clicked.connect(self.stop_monitoring)
        self.settings_button.clicked.connect(self.open_settings)
        controls.addWidget(self.start_button)
        controls.addWidget(self.stop_button)
        controls.addWidget(self.settings_button)
        control_layout.addLayout(controls)
        self.engine_label = QLabel("ENGINE  /  FastALPR ONNX")
        self.engine_label.setObjectName("Muted")
        control_layout.addWidget(self.engine_label)
        left_layout.addWidget(control_panel)
        splitter.addWidget(left)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        plate_panel, plate_layout = self._panel("03  /  LATEST PLATE READINGS")
        self.latest_plate = QLabel("— — — — —")
        self.latest_plate.setAlignment(Qt.AlignCenter)
        self.latest_plate.setStyleSheet(
            "font-size:30px;font-weight:800;letter-spacing:5px;color:#54e0c0;"
            "background:#08131b;padding:18px;border:1px solid #1d5a58;border-radius:8px;"
        )
        plate_layout.addWidget(self.latest_plate)
        self.latest_detail = QLabel("Waiting for first detection")
        self.latest_detail.setObjectName("Muted")
        self.latest_detail.setAlignment(Qt.AlignCenter)
        plate_layout.addWidget(self.latest_detail)
        self.readings = QTableWidget(0, 4)
        self.readings.setHorizontalHeaderLabels(["TIME", "PLATE", "DET.", "OCR"])
        self.readings.horizontalHeader().setStretchLastSection(True)
        self.readings.setMaximumHeight(270)
        plate_layout.addWidget(self.readings)
        right_layout.addWidget(plate_panel, 3)

        events_panel, events_layout = self._panel("04  /  CONSOLIDATED VEHICLE EVENTS")
        self.events = QTableWidget(0, 3)
        self.events.setHorizontalHeaderLabels(["PLATE", "STATUS", "READS"])
        self.events.horizontalHeader().setStretchLastSection(True)
        events_layout.addWidget(self.events)
        right_layout.addWidget(events_panel, 2)
        splitter.addWidget(right)
        splitter.setSizes([850, 560])
        root.addWidget(splitter, 1)

        footer = QLabel(
            "ANPR REPORTS OBSERVATIONS ONLY  •  ACCESS AUTHORIZATION AND SAFETY ARE SEPARATE"
        )
        footer.setObjectName("Muted")
        footer.setAlignment(Qt.AlignCenter)
        root.addWidget(footer)
        self.setCentralWidget(central)

    def _metric_card(self, caption: str, value: str) -> QFrame:
        frame, layout = self._panel(caption)
        value_label = QLabel(value)
        value_label.setObjectName("Metric")
        layout.addWidget(value_label)
        frame.value_label = value_label
        return frame

    def _set_metric(self, frame: QFrame, value: str):
        frame.value_label.setText(value)

    def _set_connection(self, online: bool, message: str):
        color = "#54e0c0" if online else "#e5b65c"
        self.connection.setStyleSheet(
            f"color:{color};font-weight:700;letter-spacing:1px;"
        )
        self.connection.setText(f"●  {message}")

    def start_monitoring(self):
        if self.worker and self.worker.isRunning():
            return
        if not self.camera or not self.camera.get("source"):
            QMessageBox.warning(self, "Camera not configured", "Configure an RTSP camera first.")
            self.open_settings()
            return
        engine = self.anpr_config.get("engine", {})
        if engine.get("name", "fast_alpr") not in available_engines():
            QMessageBox.warning(
                self, "Engine unavailable",
                "The selected engine adapter is not installed. Install its provider package "
                "and restart the HUD."
            )
            return
        self.worker = CameraWorker(
            self.camera, engine, self.anpr_config.get("temporal", {})
        )
        self.worker.frame_ready.connect(self.on_frame)
        self.worker.observation_ready.connect(self.on_observation)
        self.worker.event_ready.connect(self.on_event)
        self.worker.status_changed.connect(self.on_status)
        self.worker.metrics_changed.connect(self.on_metrics)
        self.worker.start()
        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self._set_metric(self.metric_camera, "CONNECTING")
        self._set_metric(
            self.metric_fps, f"{float(self.camera.get('sample_fps', 5.0)):g} FPS"
        )
        self.video_meta.setText(
            f"SOURCE: {self.camera.get('id')}  |  {self.camera.get('source')}"
        )
        engine_label = available_engines().get(engine.get("name", "fast_alpr"), engine.get("name"))
        self.engine_label.setText(
            f"ENGINE  /  {engine_label}  |  {engine.get('detector_model', 'provider defaults')}"
        )

    def stop_monitoring(self):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            if not self.worker.wait(10000):
                QMessageBox.warning(
                    self, "Camera is still stopping",
                    "The RTSP reader has not exited yet. Please wait before starting another session."
                )
                return
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self._set_connection(False, "STANDBY")
        self._set_metric(self.metric_camera, "OFFLINE")

    def on_frame(self, image):
        pixmap = QPixmap.fromImage(image)
        self.video.setPixmap(
            pixmap.scaled(self.video.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        )

    def on_status(self, online: bool, message: str):
        self._set_connection(online, message)
        if message.startswith("ERROR:"):
            self._set_metric(self.metric_camera, "ERROR")
            self.start_button.setEnabled(True)
            self.stop_button.setEnabled(False)
        else:
            self._set_metric(self.metric_camera, "ONLINE" if online else "RECONNECTING")

    def on_metrics(self, observation_count: int, event_count: int):
        self.observation_total = observation_count
        self.event_total = event_count
        self._set_metric(self.metric_plates, str(observation_count))
        self._set_metric(self.metric_events, str(event_count))

    def on_observation(self, item: dict):
        self.latest_plate.setText(item.get("plate_text") or "UNREADABLE")
        ocr = item.get("ocr_confidence")
        region = item.get("region") or "REGION N/A"
        detection = item.get("detection_confidence", 0)
        if ocr is None:
            detail = f"{region}   •   DETECTION {detection:.3f}   •   OCR N/A"
        else:
            detail = f"{region}   •   DETECTION {detection:.3f}   •   OCR {ocr:.3f}"
        self.latest_detail.setText(detail)
        row = self.readings.rowCount()
        self.readings.insertRow(row)
        values = [
            str(item.get("observed_at", "")).split("T")[-1][:8],
            str(item.get("plate_text") or "—"),
            f"{item.get('detection_confidence', 0):.2f}",
            f"{ocr:.2f}" if ocr is not None else "—",
        ]
        for col, value in enumerate(values):
            self.readings.setItem(row, col, QTableWidgetItem(value))
        if self.readings.rowCount() > 100:
            self.readings.removeRow(0)
        self.readings.scrollToBottom()

    def on_event(self, item: dict):
        row = self.events.rowCount()
        self.events.insertRow(row)
        values = [
            str(item.get("plate_text", "—")),
            str(item.get("status", "review")).upper(),
            str(item.get("observation_count", 0)),
        ]
        for col, value in enumerate(values):
            self.events.setItem(row, col, QTableWidgetItem(value))
        if self.events.rowCount() > 100:
            self.events.removeRow(0)

    def open_settings(self):
        dialog = SettingsDialog(self.camera, self.anpr_config, self)
        if dialog.exec() != QDialog.Accepted:
            return
        camera, anpr = dialog.values()
        engine_name = anpr["engine"].get("name", "fast_alpr")
        models_missing = (
            engine_name == "fast_alpr"
            and (
                not anpr["engine"].get("detector_model")
                or not anpr["engine"].get("ocr_model")
            )
        )
        if not camera["id"] or not camera["source"] or models_missing:
            QMessageBox.warning(
                self, "Invalid configuration",
                "Camera ID and RTSP URL are required. FastALPR also requires detector and OCR model names."
            )
            return
        CAMERAS_LOCAL_CONFIG.parent.mkdir(parents=True, exist_ok=True)
        with CAMERAS_LOCAL_CONFIG.open("w", encoding="utf-8") as stream:
            yaml.safe_dump(
                {"cameras": [camera]}, stream, sort_keys=False, allow_unicode=True
            )
        with ANPR_LOCAL_CONFIG.open("w", encoding="utf-8") as stream:
            yaml.safe_dump(anpr, stream, sort_keys=False, allow_unicode=True)
        self.camera = camera
        self.anpr_config = anpr
        QMessageBox.information(
            self, "Configuration saved",
            "Local settings saved. Restart monitoring to apply model changes."
        )

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            if not self.worker.wait(10000):
                QMessageBox.warning(
                    self, "Camera is still stopping",
                    "Wait for the camera reader to stop before closing the HUD."
                )
                event.ignore()
                return
        event.accept()


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(DARK_STYLE)
    window = HudMainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
