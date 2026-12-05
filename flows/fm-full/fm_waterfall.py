"""Qt views of a fixed-frequency spectrum and its recent PSD history."""

import numpy as np
from PyQt5 import QtCore, QtGui, QtWidgets


BIN_COUNT = 8192
SPAN_MHZ = 20.0
HISTORY_SECONDS = 10
PSD_WINDOW_SECONDS = 244 * BIN_COUNT / (SPAN_MHZ * 1e6)
HISTORY_ROWS = round(HISTORY_SECONDS / PSD_WINDOW_SECONDS)
LOW_DBFS, HIGH_DBFS = -110.0, -40.0
MARKER_COLOR = "#b12665"


def rf_x(rect, centre_mhz, rf_mhz):
    """Both plots use the centers of the first and last shifted FFT bins as endpoints."""
    first = centre_mhz - SPAN_MHZ / 2
    span = SPAN_MHZ * (BIN_COUNT - 1) / BIN_COUNT
    return rect.left() + rect.width() * (rf_mhz - first) / span


def color_levels(dbfs):
    """Index 0 is unfilled history; 1 to 255 encode the fixed dBFS scale."""
    values = np.nan_to_num(dbfs, nan=LOW_DBFS, posinf=HIGH_DBFS, neginf=LOW_DBFS)
    fraction = (np.clip(values, LOW_DBFS, HIGH_DBFS) - LOW_DBFS) / (HIGH_DBFS - LOW_DBFS)
    return (1 + np.rint(fraction * 254)).astype(np.uint8)


def pool_peaks(image, rows, columns):
    """Keep narrow signals and short bursts visible when shrinking the display."""
    if columns < image.shape[1]:
        starts = np.arange(columns) * image.shape[1] // columns
        image = np.maximum.reduceat(image, starts, axis=1)
    if rows < image.shape[0]:
        starts = np.arange(rows) * image.shape[0] // rows
        image = np.maximum.reduceat(image, starts, axis=0)
    return np.ascontiguousarray(image)


class PsdHistory:
    """A fixed-size raster indexed by PSD window number, independent of GUI refreshes."""

    def __init__(self):
        self.rows = np.zeros((HISTORY_ROWS, BIN_COUNT), dtype=np.uint8)
        self.cursor = 0
        self.last_window = None

    def append(self, window, dbfs):
        if dbfs.shape != (BIN_COUNT,) or (self.last_window is not None and window <= self.last_window):
            return False
        gap = 0 if self.last_window is None else window - self.last_window - 1
        if gap >= HISTORY_ROWS:
            self.rows.fill(0)
            self.cursor = 0
        elif gap:
            self.rows[(self.cursor + np.arange(gap)) % HISTORY_ROWS] = 0
            self.cursor = (self.cursor + gap) % HISTORY_ROWS
        self.rows[self.cursor] = color_levels(dbfs)
        self.cursor = (self.cursor + 1) % HISTORY_ROWS
        self.last_window = window
        return True

    def newest_first(self):
        return np.concatenate((self.rows[:self.cursor][::-1], self.rows[self.cursor:][::-1]))


class SpectrumZones(QtWidgets.QWidget):
    """Paint fixed edge/DC regions and the selection over the native Qwt canvas."""

    def __init__(self, canvas, centre_mhz, selected_mhz):
        super().__init__(canvas)
        self.centre_mhz = centre_mhz
        self.selected_mhz = selected_mhz
        self.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
        self.setAttribute(QtCore.Qt.WA_NoSystemBackground)
        canvas.installEventFilter(self)
        self.setGeometry(canvas.rect())
        self.show()
        self.raise_()

    def eventFilter(self, watched, event):
        if event.type() == QtCore.QEvent.Resize:
            self.setGeometry(watched.rect())
        return False

    def set_selection(self, selected_mhz):
        self.selected_mhz = selected_mhz
        self.update()

    def paintEvent(self, event):
        rect = QtCore.QRectF(self.parentWidget().contentsRect())
        if rect.isEmpty():
            return
        x = lambda offset: rf_x(rect, self.centre_mhz, self.centre_mhz + offset)
        painter = QtGui.QPainter(self)
        painter.setClipRect(rect)
        top, height = rect.top(), rect.height()
        edge = QtGui.QColor(70, 83, 104, 50)
        painter.fillRect(QtCore.QRectF(rect.left(), top, x(-8.0) - rect.left(), height), edge)
        painter.fillRect(QtCore.QRectF(x(8.0), top, rect.right() - x(8.0), height), edge)
        painter.fillRect(QtCore.QRectF(x(-0.03), top, x(0.03) - x(-0.03), height), QtGui.QColor(137, 93, 24, 70))
        painter.setPen(QtGui.QPen(QtGui.QColor("#895d18"), 1, QtCore.Qt.DashLine))
        dc = x(0.0)
        painter.drawLine(QtCore.QPointF(dc, top), QtCore.QPointF(dc, rect.bottom()))
        painter.drawText(QtCore.QPointF(dc + 5, top + 15), "DC")
        if self.selected_mhz is not None:
            mark = rf_x(rect, self.centre_mhz, self.selected_mhz)
            painter.setPen(QtGui.QPen(QtGui.QColor(MARKER_COLOR), 1, QtCore.Qt.DashLine))
            painter.drawLine(QtCore.QPointF(mark, top), QtCore.QPointF(mark, rect.bottom()))


def _palette():
    stops = ((16, 21, 42), (37, 57, 128), (17, 125, 164), (69, 200, 166), (251, 224, 109))
    ramp = np.linspace(0, len(stops) - 1, 255)
    channels = [np.interp(ramp, np.arange(len(stops)), values).astype(int) for values in zip(*stops)]
    return [QtGui.QColor("#11141c").rgb(), *(QtGui.qRgb(*rgb) for rgb in zip(*channels))]


class Waterfall(QtWidgets.QWidget):
    """Render recent computed PSD, aligned to the spectrum canvas."""

    def __init__(self, receiver, canvas, centre_mhz, selected_mhz):
        super().__init__()
        self.receiver = receiver
        self.canvas = canvas
        self.centre_mhz = centre_mhz
        self.selected_mhz = selected_mhz
        self.history = PsdHistory()
        self.colors = _palette()
        self.cached_key = None
        self.cached_image = None
        self.setFixedHeight(154)
        self.setAccessibleName("Waterfall, recent RF spectrum")
        if canvas is not None:
            canvas.installEventFilter(self)
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(100)

    def eventFilter(self, watched, event):
        if event.type() in (QtCore.QEvent.Resize, QtCore.QEvent.Move):
            self.update()
        return False

    def refresh(self):
        changed = False
        for window, dbfs in self.receiver.take():
            changed = self.history.append(window, dbfs) or changed
        if changed:
            self.update()

    def set_selection(self, selected_mhz):
        self.selected_mhz = selected_mhz
        self.update()

    def plot_rect(self):
        if self.canvas is not None and self.canvas.width() > 1:
            canvas_rect = self.canvas.contentsRect()
            left = self.mapFromGlobal(self.canvas.mapToGlobal(canvas_rect.topLeft())).x()
            width = canvas_rect.width()
        else:
            # Keep the view usable if a Qt backend does not expose a Qwt canvas.
            left, width = 52, max(1, self.width() - 64)
        return QtCore.QRectF(left, 28, width, self.height() - 32)

    def _image(self, rect):
        rows = max(1, round(rect.height()))
        columns = max(1, round(rect.width()))
        key = (self.history.last_window, rows, columns)
        if self.cached_key != key:
            data = pool_peaks(self.history.newest_first(), rows, columns)
            image = QtGui.QImage(data.data, data.shape[1], data.shape[0], data.strides[0], QtGui.QImage.Format_Indexed8)
            image.setColorTable(self.colors)
            self.cached_image = image.copy()
            self.cached_key = key
        return self.cached_image

    def paintEvent(self, event):
        rect = self.plot_rect()
        painter = QtGui.QPainter(self)
        painter.setPen(self.palette().color(QtGui.QPalette.WindowText))
        selection = "" if self.selected_mhz is None else f"  ·  {self.selected_mhz:.1f} MHz"
        painter.drawText(QtCore.QPointF(max(5, rect.left()), 18), "Waterfall · recent RF history" + selection)
        self._draw_scale(painter)
        painter.drawImage(rect, self._image(rect))
        for age, anchor in (("Now", rect.top() + 12), (f"−{HISTORY_SECONDS / 2:g} s", rect.center().y()),
                            (f"−{HISTORY_SECONDS:g} s", rect.bottom())):
            painter.drawText(QtCore.QRectF(0, anchor - 13, max(0, rect.left() - 6), 16),
                             QtCore.Qt.AlignRight, age)
        painter.save()
        painter.setClipRect(rect)
        if self.history.last_window is None:
            painter.setPen(QtGui.QColor("#d9dce3"))
            painter.drawText(rect, QtCore.Qt.AlignCenter, "Waiting for spectrum data")
        if self.selected_mhz is not None:
            mark = rf_x(rect, self.centre_mhz, self.selected_mhz)
            painter.setPen(QtGui.QPen(QtGui.QColor("#ffc4e3"), 1, QtCore.Qt.DashLine))
            painter.drawLine(QtCore.QPointF(mark, rect.top()), QtCore.QPointF(mark, rect.bottom()))
        painter.restore()

    def _draw_scale(self, painter):
        if self.width() < 575:
            return
        high_label = f"{HIGH_DBFS:.0f} dBFS"
        right = self.width() - painter.fontMetrics().horizontalAdvance(high_label) - 12
        left = right - 115
        gradient = QtGui.QLinearGradient(left, 0, right, 0)
        for level in (1, 65, 128, 191, 255):
            gradient.setColorAt((level - 1) / 254, QtGui.QColor.fromRgb(self.colors[level]))
        painter.fillRect(QtCore.QRectF(left, 8, right - left, 11), gradient)
        painter.drawText(QtCore.QRectF(left - 44, 4, 40, 18), QtCore.Qt.AlignRight, f"{LOW_DBFS:.0f}")
        painter.drawText(QtCore.QPointF(right + 5, 18), high_label)
