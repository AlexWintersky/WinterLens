"""Short-lived GDI snapshot of the lens for Windows screen snipping."""
import ctypes as c
from ctypes import wintypes as w
from contextlib import contextmanager
import time

import win32con as K
import win32gui as g

import lens_marker as marker

u = c.windll.user32
gdi = c.windll.gdi32
dwm = c.windll.dwmapi
COPY = K.SRCCOPY | 0x40000000  # CAPTUREBLT, after hiding our own layers
SNIP_ID = 42
RESTORE = K.WM_APP + 42
gdi.StretchBlt.argtypes = [w.HDC,c.c_int,c.c_int,c.c_int,c.c_int]*2+[w.DWORD]
gdi.IntersectClipRect.argtypes = [w.HDC,c.c_int,c.c_int,c.c_int,c.c_int]
gdi.BitBlt.argtypes = [w.HDC,c.c_int,c.c_int,c.c_int,c.c_int,w.HDC,c.c_int,c.c_int,w.DWORD]


@contextmanager
def surface(dc,width,height):
    mem = g.CreateCompatibleDC(dc)
    try:
        bmp = g.CreateCompatibleBitmap(dc,width,height)
        try:
            old = g.SelectObject(mem,bmp)
            try:
                yield mem
            finally:
                g.SelectObject(mem,old)
        finally:
            g.DeleteObject(bmp)
    finally:
        g.DeleteDC(mem)


def render(app,screen,out,rop=COPY):
    x,y,n = app.frame
    r = app.source_rect
    width,height = r.right-r.left,r.bottom-r.top
    g.FillRect(out,(0,0,n+4,n+4),app.brush)
    state = g.SaveDC(out)
    try:
        gdi.IntersectClipRect(out,2,2,n+2,n+2)
        # Read only the unscaled crop. Scale before clipping to preserve fractional zoom.
        with surface(screen,width,height) as src:
            if not gdi.BitBlt(src,0,0,width,height,screen,r.left,r.top,rop):
                raise c.WinError()
            g.SetStretchBltMode(out,K.COLORONCOLOR)
            if not gdi.StretchBlt(out,2,2,max(n,round(width*app.zoom)),max(n,round(height*app.zoom)),
                                  src,0,0,width,height,K.SRCCOPY):
                raise c.WinError()
        if app.marker_on:
            mx,my = marker.marker_center(app.frame,app.last,r,app.zoom,app.locked,app.marker_follow)
            app.marker.draw(app,(mx-x,my-y),out)
    finally:
        g.RestoreDC(out,state)


class Snapshot:
    """A standard opaque popup, with no Magnifier control or layered child."""
    hwnd = None
    buffer = None
    registered = False
    busy = False
    dragging = False

    def __init__(self,instance):
        self.instance = instance

    def proc(self,h,msg,wp,lp):
        if msg==K.WM_ERASEBKGND:
            return 1
        if msg==K.WM_MOUSEACTIVATE:
            return K.MA_NOACTIVATE
        if msg==K.WM_NCHITTEST:
            return K.HTTRANSPARENT
        if msg==K.WM_PAINT:
            dc,ps = g.BeginPaint(h)
            try:
                if self.buffer:
                    g.BitBlt(dc,0,0,self.side,self.side,self.dc,0,0,K.SRCCOPY)
            finally:
                g.EndPaint(h,ps)
            return 0
        return g.DefWindowProc(h,msg,wp,lp)

    def show(self,app,screen,rop=COPY):
        if not self.registered:
            cls = g.WNDCLASS()
            cls.lpszClassName = 'WinterLensSnapshot'
            cls.hInstance = self.instance
            cls.lpfnWndProc = self.proc
            g.RegisterClass(cls)
            self.registered = True
        x,y,n = app.frame
        self.side = n+4
        buf = surface(screen,self.side,self.side)
        self.dc = buf.__enter__()
        self.buffer = buf
        render(app,screen,self.dc,rop)
        self.hwnd = g.CreateWindowEx(K.WS_EX_NOACTIVATE|K.WS_EX_TOOLWINDOW|K.WS_EX_TOPMOST,
                                    'WinterLensSnapshot','',K.WS_POPUP,x,y,self.side,self.side,
                                    0,0,self.instance,None)
        g.ShowWindow(self.hwnd,K.SW_SHOWNOACTIVATE)
        g.UpdateWindow(self.hwnd)
        dwm.DwmFlush()
        self.sequence = u.GetClipboardSequenceNumber()
        self.deadline = time.monotonic()+20
        self.dragging = False

    def finished(self):
        if u.GetAsyncKeyState(K.VK_LBUTTON)&0x8000:
            self.dragging = True
        elif self.dragging:
            return True
        return (time.monotonic()>=self.deadline or
                u.GetClipboardSequenceNumber()!=self.sequence or
                bool(u.GetAsyncKeyState(K.VK_ESCAPE)&0x8000))

    def close(self):
        if self.hwnd:
            g.DestroyWindow(self.hwnd)
            self.hwnd = None
        if self.buffer:
            self.buffer.__exit__(None,None,None)
            self.buffer = None
            self.dc = None
