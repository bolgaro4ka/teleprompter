import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
    QTextEdit,
    QLineEdit
)

from etypes import FileNotAllowError

try:
    from docx import Document
except ImportError:
    Document = None

try:
    from striprtf.striprtf import rtf_to_text
except ImportError:
    rtf_to_text = None


MODE_FIXED = 1   # пользователь сам задаёт время на строку
MODE_MANUAL = 2  # переход только по клику
MODE_AUTO = 3    # время на строку считается автоматически

FONT = "Segoe UI"


# ============================================================
# Чтение файлов разных форматов
# ============================================================

def read_text_from_file(filename: str) -> str:
    path = Path(filename)
    suffix = path.suffix.lower()

    if suffix in (".txt", ".md"):
        return path.read_text(encoding="utf-8")

    if suffix == ".docx":
        if Document is None:
            raise ModuleNotFoundError("Установите python-docx:\npip install python-docx")
        doc = Document(filename)
        return "\n".join(p.text for p in doc.paragraphs)

    if suffix == ".rtf":
        if rtf_to_text is None:
            raise ModuleNotFoundError("Установите striprtf:\npip install striprtf")
        raw = path.read_text(encoding="utf-8", errors="ignore")
        return rtf_to_text(raw)

    raise FileNotAllowError(f"Формат {suffix} не поддерживается")


def split_into_lines(text: str, spliter: str) -> list[str]:
    lines = []
    for line in text.split(spliter or '.'):
        if len(line) > 30:
            line = [item.strip() for item in line.split(',')]
        else:
            line = [line.strip()]
        if line:
            for item in line:
                lines.append(item)
    return lines


# ============================================================
# Стартовое окно: выбор режима, файла и параметров
# ============================================================

class StartDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Телепромптер — настройка")
        self.setMinimumWidth(420)

        self.filename = None
        self.mode = MODE_MANUAL

        layout = QVBoxLayout(self)

        # --- выбор файла ---
        file_row = QHBoxLayout()
        self.file_label = QLabel("Файл не выбран")
        self.file_label.setWordWrap(True)
        browse_btn = QPushButton("Выбрать файл…")
        browse_btn.clicked.connect(self.choose_file)
        file_row.addWidget(self.file_label, 1)
        file_row.addWidget(browse_btn)
        layout.addLayout(file_row)

        # --- выбор режима ---
        self.radio_fixed = QRadioButton("1. Фиксированное время на строку")
        self.radio_manual = QRadioButton("2. Переход вручную (клик ЛКМ)")
        self.radio_auto = QRadioButton("3. Автоматический расчёт времени")
        self.radio_manual.setChecked(True)

        layout.addWidget(self.radio_fixed)
        layout.addWidget(self.radio_manual)
        layout.addWidget(self.radio_auto)

        form = QFormLayout()

        self.seconds_spin = QSpinBox()
        self.seconds_spin.setRange(1, 120)
        self.seconds_spin.setValue(5)
        self.seconds_spin.setSuffix(" сек")
        form.addRow("Время на строку (режим 1):", self.seconds_spin)

        self.spliter = QLineEdit()
        form.addRow("Символ разеления:", self.spliter)

        self.wpm_spin = QSpinBox()
        self.wpm_spin.setRange(50, 400)
        self.wpm_spin.setValue(130)
        self.wpm_spin.setSuffix(" слов/мин")
        form.addRow("Скорость чтения (режим 3):", self.wpm_spin)

        self.font_spin = QSpinBox()
        self.font_spin.setRange(16, 120)
        self.font_spin.setValue(50)
        form.addRow("Размер шрифта:", self.font_spin)

        layout.addLayout(form)

        # --- кнопки ---
        btn_row = QHBoxLayout()
        ok_btn = QPushButton("Начать")
        ok_btn.clicked.connect(self.try_accept)
        cancel_btn = QPushButton("Отмена")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addStretch()
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(ok_btn)
        layout.addLayout(btn_row)

    def choose_file(self):
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Открыть",
            "",
            "Документы (*.txt *.docx *.md *.rtf)",
        )
        if filename:
            self.filename = filename
            self.file_label.setText(Path(filename).name)

    def try_accept(self):
        if not self.filename:
            QMessageBox.warning(self, "Файл не выбран", "Сначала выберите файл со сценарием.")
            return

        if self.radio_fixed.isChecked():
            self.mode = MODE_FIXED
        elif self.radio_auto.isChecked():
            self.mode = MODE_AUTO
        else:
            self.mode = MODE_MANUAL

        self.accept()

    def get_settings(self):
        return {
            "filename": self.filename,
            "mode": self.mode,
            "seconds_per_line": self.seconds_spin.value(),
            "wpm": self.wpm_spin.value(),
            "font_size": self.font_spin.value(),
            "spliter": self.spliter.text()
        }


# ============================================================
# Главное окно телепромптера
# ============================================================

class Teleprompter(QMainWindow):
    def __init__(self, settings: dict):
        super().__init__()

        self.mode = settings["mode"]
        self.seconds_per_line = settings["seconds_per_line"]
        self.wpm = settings["wpm"]
        self.font_size = settings["font_size"]

        self.spliter = settings["spliter"]

        self.lines = ["Пустой документ"]
        self.current = 0
        self.line_durations = [self.seconds_per_line]
        self.line_elapsed = 0.0
        self.paused = False

        self.load_file(settings["filename"])
        self.init_ui()
        self.init_timer()

    # -----------------------

    def load_file(self, filename: str):
        try:
            text = read_text_from_file(filename)
            lines = split_into_lines(text, self.spliter)
            self.lines = lines if lines else ["Документ пуст"]
        except Exception as e:
            self.lines = [str(e)]

        self.current = 0
        self.compute_durations()

    def compute_durations(self):
        """Рассчитывает длительность показа для каждой строки."""
        if self.mode == MODE_FIXED:
            self.line_durations = [self.seconds_per_line for _ in self.lines]

        elif self.mode == MODE_AUTO:
            min_duration = 1.5
            durations = []
            for line in self.lines:
                word_count = max(1, len(line.split()))
                duration = (word_count / self.wpm) * 60.0
                durations.append(max(min_duration, duration))
            self.line_durations = durations

        else:  # MODE_MANUAL
            self.line_durations = [0 for _ in self.lines]

    # -----------------------

    def init_ui(self):
        self.setWindowTitle("Телепромптер")
        self.setStyleSheet("background:black;")

        central = QWidget()
        self.setCentralWidget(central)

        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(25)
        text_layout.setContentsMargins(80, 80, 80, 40)

        self.prev2 = QLabel()
        self.prev1 = QLabel()
        self.currentLabel = QLabel()
        self.next1 = QLabel()
        self.next2 = QLabel()

        for lbl in (self.prev2, self.prev1, self.currentLabel, self.next1, self.next2):
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setWordWrap(True)

        text_layout.addStretch()
        text_layout.addWidget(self.prev2)
        text_layout.addWidget(self.prev1)
        text_layout.addWidget(self.currentLabel)
        text_layout.addWidget(self.next1)
        text_layout.addWidget(self.next2)
        text_layout.addStretch()

        outer.addLayout(text_layout, 1)

        # --- нижняя панель с прогрессом (режимы 1 и 3) ---
        self.progress_label = QLabel("")
        self.progress_label.setStyleSheet("color:#888;")
        self.progress_label.setFont(QFont(FONT, 16))

        bottom_row = QHBoxLayout()
        bottom_row.setContentsMargins(20, 0, 30, 20)
        bottom_row.addStretch()
        bottom_row.addWidget(self.progress_label)
        outer.addLayout(bottom_row)

        self.progress_label.setVisible(self.mode in (MODE_FIXED, MODE_AUTO))

        self.showFullScreen()
        self.update_labels()
        self.update_progress_label()

    def init_timer(self):
        self.timer = QTimer(self)
        self.timer.setInterval(100)  # 0.1 сек
        self.timer.timeout.connect(self.on_tick)

        if self.mode in (MODE_FIXED, MODE_AUTO):
            self.timer.start()

    # -----------------------

    def update_labels(self):
        def get(idx):
            if 0 <= idx < len(self.lines):
                return self.lines[idx]
            return ""

        self.prev2.setText(get(self.current - 2))
        self.prev1.setText(get(self.current - 1))
        self.currentLabel.setText(get(self.current))
        self.next1.setText(get(self.current + 1))
        self.next2.setText(get(self.current + 2))

        small = max(16, self.font_size - 10)

        self.prev2.setFont(QFont(FONT, small))
        self.prev1.setFont(QFont(FONT, small))
        self.next1.setFont(QFont(FONT, small))
        self.next2.setFont(QFont(FONT, small))
        self.currentLabel.setFont(QFont(FONT, self.font_size, QFont.Weight.Bold))

        gray = "color:#666;"
        white = "color:white;"

        self.prev2.setStyleSheet(gray)
        self.prev1.setStyleSheet(gray)
        self.next1.setStyleSheet(gray)
        self.next2.setStyleSheet(gray)
        self.currentLabel.setStyleSheet(white)

    @staticmethod
    def fmt_time(seconds: float) -> str:
        seconds = max(0, int(round(seconds)))
        m, s = divmod(seconds, 60)
        return f"{m}:{s:02d}"

    def update_progress_label(self):
        if self.mode not in (MODE_FIXED, MODE_AUTO):
            return

        total_for_line = self.line_durations[self.current] if self.current < len(self.line_durations) else 0
        remaining_line = max(0.0, total_for_line - self.line_elapsed)

        remaining_total = remaining_line
        for d in self.line_durations[self.current + 1:]:
            remaining_total += d

        pause_mark = " (На паузе)" if self.paused else ""
        text = (
            f"Строка: {self.fmt_time(self.line_elapsed)} / {self.fmt_time(total_for_line)}"
            f"   |   Осталось всего: {self.fmt_time(remaining_total)}{pause_mark}"
        )
        self.progress_label.setText(text)

    # -----------------------

    def on_tick(self):
        if self.paused:
            return

        self.line_elapsed += 0.1

        duration = self.line_durations[self.current] if self.current < len(self.line_durations) else 0

        if self.line_elapsed >= duration:
            if self.current < len(self.lines) - 1:
                self.current += 1
                self.line_elapsed = 0.0
                self.update_labels()
            else:
                self.line_elapsed = duration
                self.timer.stop()

        self.update_progress_label()

    def reset_line_timer(self):
        self.line_elapsed = 0.0
        if self.mode in (MODE_FIXED, MODE_AUTO) and not self.timer.isActive():
            self.timer.start()
        self.update_progress_label()

    # -----------------------

    def next_line(self):
        if self.current < len(self.lines) - 1:
            self.current += 1
            self.update_labels()
            self.reset_line_timer()

    def prev_line(self):
        if self.current > 0:
            self.current -= 1
            self.update_labels()
            self.reset_line_timer()

    def toggle_pause(self):
        if self.mode in (MODE_FIXED, MODE_AUTO):
            self.paused = not self.paused
            self.update_progress_label()

    # -----------------------

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.next_line()
        elif event.button() == Qt.MouseButton.RightButton:
            self.prev_line()

    # -----------------------

    def keyPressEvent(self, event):
        key = event.key()

        if key == Qt.Key.Key_Right:
            self.next_line()

        elif key == Qt.Key.Key_Left:
            self.prev_line()

        elif key == Qt.Key.Key_Space:
            self.toggle_pause()

        elif key == Qt.Key.Key_F11:
            if self.isFullScreen():
                self.showNormal()
            else:
                self.showFullScreen()

        elif key == Qt.Key.Key_Escape:
            self.close()

        elif key in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self.font_size += 2
            self.update_labels()

        elif key == Qt.Key.Key_Minus:
            self.font_size = max(16, self.font_size - 2)
            self.update_labels()


# ============================================================

def main():
    app = QApplication(sys.argv)

    dialog = StartDialog()
    if dialog.exec() != QDialog.DialogCode.Accepted:
        sys.exit(0)

    settings = dialog.get_settings()

    w = Teleprompter(settings)
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()