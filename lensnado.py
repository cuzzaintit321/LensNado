#!/usr/bin/env python3
"""LensNado — local image viewer and non-destructive crop tool."""

import re
import sys
from pathlib import Path
from PyQt5.QtCore import Qt, QPointF, QRectF, QBuffer, QIODevice
from PyQt5.QtGui import (QImageReader, QImage, QPixmap, QPainter, QColor, QPen,
                         QIcon, QKeySequence, QTransform, QBrush, QPainterPath)
from PyQt5.QtWidgets import (QApplication, QWidget, QMainWindow, QVBoxLayout,
                             QHBoxLayout, QPushButton, QLabel, QFileDialog,
                             QMessageBox, QStackedWidget, QShortcut)

FORMATS = {bytes(f).decode() for f in QImageReader.supportedImageFormats()}
FILTER = 'Images (' + ' '.join('*.' + f for f in sorted(FORMATS)) + ')'
ACCENT = '#77e4cb'


def logo(size):
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 64, size / 64)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(ACCENT))
    p.drawRoundedRect(QRectF(1, 1, 62, 62), 17, 17)
    p.setBrush(QColor('#10202a'))
    p.drawEllipse(QPointF(32, 32), 21, 21)
    p.setBrush(QColor(ACCENT))
    p.drawEllipse(QPointF(32, 32), 12, 12)
    p.setBrush(QColor('#10202a'))
    p.drawEllipse(QPointF(32, 32), 8, 8)
    p.setBrush(Qt.white)
    p.drawEllipse(QPointF(39, 24), 4, 4)
    p.end()
    return pm


def listing(paths):
    result = []
    selected = None
    for item in paths:
        path = Path(item).absolute()
        if path.is_dir() or len(paths) == 1:
            folder = path if path.is_dir() else path.parent
            if not path.is_dir():
                selected = path
            try:
                items = [x for x in folder.iterdir()
                         if x.suffix[1:].lower() in FORMATS and x.is_file()
                         and (not x.name.startswith('.') or x == selected)]
            except OSError:
                if not selected:
                    raise
                items = []
            if selected and selected not in items:
                items.append(selected)
            result.extend(sorted(items, key=lambda x: [
                int(v) if v.isdigit() else v for v in re.split(r'(\d+)', x.name.casefold())]))
        else:
            result.append(path)
    result = list(dict.fromkeys(result))
    if not result:
        raise ValueError('No supported images found in this folder.')
    return result, result.index(selected) if selected else 0


def read_image(path):
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    size = reader.size()
    if size.width() * size.height() > 100_000_000:
        raise ValueError('Image exceeds the 100 megapixel limit.')
    image = reader.read()
    if image.isNull():
        raise ValueError(reader.errorString())
    return image


def write_copy(image, path):
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    if not image.save(buf, 'PNG'):
        raise OSError('Could not encode PNG.')
    with path.open('xb') as out:
        out.write(bytes(buf.data()))


class Canvas(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.image = QImage()
        self.mode = 0
        tile = QPixmap(24, 24)
        tile.fill(QColor('#414750'))
        p = QPainter(tile)
        for i in [0, 12]:
            p.fillRect(i, i, 12, 12, QColor('#343941'))
        p.end()
        self.pattern = QBrush(tile)
        self.drag = self.selection = None
        self.cropping = False
        self.fit()

    def fit(self):
        self.auto = True
        self.offset = QPointF()
        self.scale = 1
        self.reflow()

    def reflow(self):
        if self.image.isNull():
            return
        if self.auto:
            self.scale = min(1., max(1, self.width()-48) / self.image.width(),
                             max(1, self.height()-48) / self.image.height())
        self.owner.percent.setText(f'{self.scale*100:.1f}%'.replace('.0%', '%'))
        self.update()

    def resizeEvent(self, event):
        self.reflow()

    def origin(self):
        return QPointF((self.width()-self.image.width()*self.scale)/2,
                       (self.height()-self.image.height()*self.scale)/2) + self.offset

    def zoom(self, factor, at=None):
        if self.image.isNull():
            return
        center = QPointF(self.width()/2, self.height()/2)
        rel = (at if at is not None else center) - center
        new = max(min(.01, self.scale), min(32., self.scale*factor))
        self.offset = rel - (rel-self.offset)*(new/self.scale)
        self.auto = False
        self.scale = new
        self.reflow()

    def wheelEvent(self, e):
        self.zoom(1.2**max(-5, min(5, e.angleDelta().y()/120)), e.posF())

    def image_point(self, pos):
        pos = (pos-self.origin())/self.scale
        return QPointF(max(0, min(pos.x(), self.image.width())),
                       max(0, min(pos.y(), self.image.height())))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.drag = self.image_point(e.localPos()) if self.cropping else e.localPos()
            if self.cropping:
                self.selection = None
                self.update()
            else:
                self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self.drag is None:
            return
        if self.cropping:
            self.selection = QRectF(self.drag, self.image_point(e.localPos())).normalized()
        else:
            self.offset += e.localPos()-self.drag
            self.drag = e.localPos()
            self.auto = False
        self.update()

    def mouseReleaseEvent(self, e):
        if self.drag is not None and e.button() == Qt.LeftButton:
            self.mouseMoveEvent(e)
            self.drag = None
            if not self.cropping:
                self.unsetCursor()

    def mouseDoubleClickEvent(self, e):
        if not self.cropping:
            self.fit() if not self.auto else self.zoom(1/self.scale, e.localPos())

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor('#101217'))
        if self.image.isNull():
            return
        p.translate(self.origin())
        p.scale(self.scale, self.scale)
        bounds = QRectF(self.image.rect())
        if self.mode == 0:
            brush = QBrush(self.pattern)
            brush.setTransform(QTransform().scale(1/self.scale, 1/self.scale))
            p.fillRect(bounds, brush)
        else:
            p.fillRect(bounds, QColor('black' if self.mode == 1 else 'white'))
        p.setRenderHint(QPainter.SmoothPixmapTransform, self.scale < 3)
        p.drawImage(QPointF(), self.image)
        if self.cropping and self.selection:
            mask = QPainterPath()
            mask.addRect(bounds)
            mask.addRect(self.selection)
            p.fillPath(mask, QColor(0, 0, 0, 150))
            p.setPen(QPen(QColor(ACCENT), 2/self.scale))
            p.drawRect(self.selection)
            p.setPen(QPen(QColor(255, 255, 255, 140), 1/self.scale))
            r = self.selection
            for f in (1/3, 2/3):
                x, y = r.left()+r.width()*f, r.top()+r.height()*f
                p.drawLine(QPointF(x,r.top()), QPointF(x,r.bottom()))
                p.drawLine(QPointF(r.left(),y), QPointF(r.right(),y))


class Viewer(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('LensNado')
        self.setWindowIcon(QIcon(logo(128)))
        self.resize(1030, 730)
        self.setMinimumSize(800, 480)
        self.setAcceptDrops(True)
        self.paths = []
        self.index = 0
        self.original = QImage()
        self.dirty = False
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setSpacing(0)
        layout.setContentsMargins(0,0,0,0)
        top = QWidget()
        top.setObjectName('bar')
        row = QHBoxLayout(top)
        row.setContentsMargins(18,12,18,12)
        row.setSpacing(6)
        layout.addWidget(top)
        mark = QLabel()
        mark.setPixmap(logo(30))
        row.addWidget(mark)
        row.addWidget(QLabel('<b style="font-size:17px">LensNado</b>'))
        row.addSpacing(15)
        self.button(row, 'Open', self.open_files, 'Ctrl+O')
        self.button(row, 'Folder', self.open_folder, 'Ctrl+Shift+O')
        row.addStretch()
        self.actions = QWidget()
        edits = QHBoxLayout(self.actions)
        edits.setContentsMargins(0,0,0,0)
        edits.setSpacing(5)
        self.button(edits,'Rotate',self.rotate,'R')
        self.crop_button = self.button(edits,'Crop',self.crop,'C')
        self.reset_button = self.button(edits,'Reset',self.reset,'Ctrl+R')
        self.button(edits,'Info',self.info,'I')
        self.button(edits,'Save copy',self.save,'Ctrl+Shift+S','primary')
        row.addWidget(self.actions)
        self.button(row,'Full screen',self.fullscreen,'F11')
        self.stack = QStackedWidget()
        layout.addWidget(self.stack,1)
        empty = QWidget()
        empty.setObjectName('empty')
        column = QVBoxLayout(empty)
        column.setSpacing(14)
        column.addStretch()
        hero = QLabel()
        hero.setPixmap(logo(86))
        column.addWidget(hero,0,Qt.AlignCenter)
        column.addSpacing(8)
        column.addWidget(QLabel('<b style="font-size:26px">Open an image</b>'),0,Qt.AlignCenter)
        column.addWidget(QLabel('<span style="color:#adb6c5">Drop images or a folder here to start browsing</span>'),0,Qt.AlignCenter)
        column.addSpacing(10)
        launch = QPushButton('Choose images…')
        launch.setObjectName('primary')
        launch.clicked.connect(self.open_files)
        column.addWidget(launch,0,Qt.AlignCenter)
        column.addStretch()
        self.stack.addWidget(empty)
        self.canvas = Canvas(self)
        self.stack.addWidget(self.canvas)
        self.bottom = QWidget()
        self.bottom.setObjectName('bar')
        controls = QHBoxLayout(self.bottom)
        controls.setContentsMargins(15,11,15,11)
        controls.setSpacing(5)
        self.button(controls,'‹',lambda:self.step(-1),'Left')
        self.position = QLabel()
        controls.addWidget(self.position)
        self.button(controls,'›',lambda:self.step(1),'Right')
        controls.addSpacing(10)
        self.dimensions = QLabel()
        controls.addWidget(self.dimensions)
        controls.addStretch()
        self.bg = self.button(controls,'Checkerboard',self.background,'B')
        self.button(controls,'−',lambda:self.canvas.zoom(.8),'-')
        self.percent = self.button(controls,'100%',self.actual,'1')
        self.percent.setMinimumWidth(76)
        self.button(controls,'+',lambda:self.canvas.zoom(1.25),'+')
        self.button(controls,'Fit',self.canvas.fit,'F')
        layout.addWidget(self.bottom)
        self.actions.hide()
        self.bottom.hide()
        for key, fn in [('Escape',self.escape),('Return',self.apply_crop),
                        ('=',lambda:self.canvas.zoom(1.25)),('Ctrl+Q',self.close)]:
            QShortcut(QKeySequence(key),self,activated=fn)
        self.setStyleSheet("""
        QWidget {background:#191d25; color:#edf0f6; font:14px 'Inter','Noto Sans',sans-serif}
        QWidget#empty, QWidget#empty QLabel {background:#101217}
        QPushButton {background:#282e39;border:1px solid #333b49; border-radius:8px;
                     min-width:14px; padding:8px 12px}
        QPushButton:hover {background:#394354}
        QPushButton:pressed {background:#464f60}
        QPushButton:disabled {color:#8994a6}
        QPushButton#primary {background:#77e4cb;color:#10251f;font-weight:600;border:none;padding:10px 17px}
        QPushButton#primary:hover {background:#a3f1df}
        """)

    def button(self, layout, title, function, key, name=''):
        b = QPushButton(title)
        b.setObjectName(name)
        b.setToolTip(f'{title}  ({key})')
        QShortcut(QKeySequence(key),self,activated=b.click)
        b.clicked.connect(function)
        layout.addWidget(b)
        return b

    def open_files(self):
        files, _ = QFileDialog.getOpenFileNames(self,'Open images','',FILTER+';;All files (*)')
        if files:
            self.load(files)

    def open_folder(self):
        folder = QFileDialog.getExistingDirectory(self,'Browse folder')
        if folder:
            self.load([folder])

    def dragEnterEvent(self, event):
        if any(url.isLocalFile() for url in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        if paths:
            event.acceptProposedAction()
            self.load(paths)

    def load(self, paths):
        try:
            self.display(*listing(paths))
        except (OSError, ValueError) as error:
            QMessageBox.warning(self,'Open images',str(error))

    def display(self, paths, index):
        try:
            image = read_image(paths[index])
        except (OSError, ValueError) as error:
            QMessageBox.warning(self,'Cannot open image',f'{paths[index].name}\n{error}')
            return
        if not self.leave():
            return
        self.paths, self.index = paths, index
        self.original = image
        self.stack.setCurrentWidget(self.canvas)
        self.actions.show()
        self.bottom.show()
        self.reset()

    def step(self, delta):
        if len(self.paths)>1:
            self.display(self.paths,(self.index+delta)%len(self.paths))

    def refresh(self):
        im = self.canvas.image
        self.setWindowTitle(('* ' if self.dirty else '')+self.paths[self.index].name+' — LensNado')
        self.position.setText(f'  {self.index+1} / {len(self.paths)}  ')
        self.dimensions.setText(f'{im.width()} × {im.height()} px')
        self.reset_button.setEnabled(self.dirty)
        self.canvas.fit()

    def reset(self):
        self.cancel_crop()
        self.canvas.image = self.original
        self.dirty = False
        self.refresh()

    def actual(self):
        self.canvas.fit()
        self.canvas.zoom(1/self.canvas.scale)

    def background(self):
        self.canvas.mode = (self.canvas.mode+1)%3
        self.bg.setText(['Checkerboard','Black','White'][self.canvas.mode])
        self.canvas.update()

    def rotate(self):
        self.cancel_crop()
        self.canvas.image = self.canvas.image.transformed(QTransform().rotate(90))
        self.dirty = True
        self.refresh()

    def cancel_crop(self):
        c = self.canvas
        c.cropping = False
        c.selection = c.drag = None
        c.unsetCursor()
        self.crop_button.setText('Crop')
        c.update()

    def crop(self):
        if self.canvas.cropping:
            self.apply_crop()
            return
        self.canvas.cropping = True
        self.canvas.setCursor(Qt.CrossCursor)
        self.crop_button.setText('Apply crop')
        self.dimensions.setText('Drag to crop  ·  Esc cancels')

    def apply_crop(self):
        c = self.canvas
        if c.cropping and c.selection and c.selection.isValid():
            c.image = c.image.copy(c.selection.toAlignedRect().intersected(c.image.rect()))
            self.cancel_crop()
            self.dirty = True
            self.refresh()

    def escape(self):
        if self.canvas.cropping:
            self.cancel_crop()
            im = self.canvas.image
            self.dimensions.setText(f'{im.width()} × {im.height()} px')
        elif self.isFullScreen():
            self.showNormal()

    def fullscreen(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def info(self):
        path = self.paths[self.index]
        im = self.canvas.image
        try:
            size = f'{path.stat().st_size:,} bytes'
        except OSError:
            size = 'File unavailable'
        QMessageBox.information(self,'Image information',
            f'{path}\n\nSource size  ·  {size}\nCurrent dimensions  ·  {im.width()} × {im.height()} px\n'
            f'Alpha channel  ·  {"Yes" if im.hasAlphaChannel() else "No"}')

    def save(self):
        if self.canvas.cropping:
            QMessageBox.information(self,'Crop active','Apply the crop or press Esc before saving.')
            return False
        src = self.paths[self.index]
        filename, _ = QFileDialog.getSaveFileName(self,'Save a new PNG',
            str(src.with_name(src.stem+'-copy.png')),'PNG (*.png)',options=QFileDialog.DontConfirmOverwrite)
        if not filename:
            return False
        target = Path(filename if filename.lower().endswith('.png') else filename+'.png')
        try:
            write_copy(self.canvas.image, target)
        except FileExistsError:
            QMessageBox.warning(self,'File exists','Choose a new filename. Existing files are never replaced.')
            return False
        except OSError as error:
            QMessageBox.warning(self,'Unable to save',str(error))
            return False
        self.dirty = False
        if target not in self.paths:
            self.paths.insert(self.index+1,target)
        self.index = self.paths.index(target)
        self.original = self.canvas.image
        self.refresh()
        return True

    def leave(self):
        if not self.dirty:
            return True
        choice = QMessageBox.question(self,'Unsaved edits','Save your edits as a new PNG before leaving?',
            QMessageBox.Save|QMessageBox.Discard|QMessageBox.Cancel,QMessageBox.Cancel)
        return choice == QMessageBox.Discard or (choice == QMessageBox.Save and self.save())

    def closeEvent(self, event):
        if not self.leave():
            event.ignore()


if __name__ == '__main__':
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    app = QApplication(sys.argv)
    app.setApplicationName('LensNado')
    app.setDesktopFileName('lensnado')
    window = Viewer()
    window.show()
    if len(sys.argv)>1:
        window.load(sys.argv[1:])
    sys.exit(app.exec_())
