import tempfile
import unittest
from unittest.mock import patch
from PyQt5.QtTest import QTest
from PyQt5.QtCore import QMimeData,QUrl,QPoint
from PyQt5.QtGui import QDropEvent,QDragEnterEvent
from lensnado import *

app=QApplication([])
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name)
        self.pic=QImage(120,80,QImage.Format_ARGB32)
        self.pic.fill(QColor(255,120,70,125))
        for name in ('pic2.png','pic10.png','pic1.png'):
            self.pic.save(str(self.folder/name))
        self.w=Viewer()
        self.w.show()
        app.processEvents()
        self.w.load([self.folder])
        app.processEvents()
        self.addCleanup(self.finish)

    def finish(self):
        self.w.dirty=False
        self.w.close()

    def key(self,key):
        QTest.keyClick(self.w,key)
        QTest.qWait(125)

    def test_nav(self):
        self.assertEqual([p.name for p in self.w.paths],['pic1.png','pic2.png','pic10.png'])
        self.key(Qt.Key_Left)
        self.assertEqual(self.w.index,2)
        self.key(Qt.Key_Right)
        self.assertEqual(self.w.index,0)

    def test_drop(self):
        mime=QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(self.folder/'pic2.png'))])
        for event in (QDragEnterEvent,QDropEvent):
            e=event(QPoint(20,20),Qt.CopyAction,mime,Qt.LeftButton,Qt.NoModifier)
            QApplication.sendEvent(self.w,e)
            self.assertTrue(e.isAccepted())
        self.assertEqual(self.w.index,1)

    def test_zoom_and_background(self):
        c=self.w.canvas
        self.key(Qt.Key_Equal)
        self.assertGreater(c.scale,1)
        self.key(Qt.Key_F)
        self.assertEqual(c.scale,1)
        for i in [1,2,0]:
            self.key(Qt.Key_B)
            self.assertEqual(c.mode,i)

    def test_rotate_reset(self):
        self.key(Qt.Key_R)
        self.assertEqual(self.w.canvas.image.width(),80)
        self.w.reset()
        self.assertEqual(self.w.canvas.image.width(),120)

    def test_crop_save(self):
        c=self.w.canvas
        self.key(Qt.Key_C)
        self.assertTrue(c.cropping)
        xy=c.origin().toPoint()
        QTest.mousePress(c,Qt.LeftButton,pos=xy+QPoint(5,5))
        QTest.mouseRelease(c,Qt.LeftButton,pos=xy+QPoint(55,35))
        self.key(Qt.Key_Return)
        self.assertEqual((c.image.width(),c.image.height()),(50,30))
        target=self.folder/'export.png'
        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(target),'')):
            self.assertTrue(self.w.save())
        self.assertEqual(read_image(target).pixelColor(0,0).alpha(),125)
        with self.assertRaises(FileExistsError):
            write_copy(self.pic,target)
        self.assertEqual(read_image(target).width(),50)
        self.assertEqual(read_image(self.folder/'pic1.png').width(),120)

    def test_cancel(self):
        self.w.rotate()
        with patch.object(QMessageBox,'question',return_value=QMessageBox.Cancel):
            self.w.step(1)
        self.assertTrue(self.w.dirty)
        self.assertEqual(self.w.index,0)

    def test_invalid(self):
        file=self.folder/'bad.png'
        file.write_bytes(b'bad')
        with self.assertRaises(ValueError):
            read_image(file)
