"""Small per-pixel alpha overlay. Rendering and image decoding are off the frame path."""
import ctypes as c
from ctypes import wintypes as w
from functools import lru_cache
from math import hypot
import os
import struct
import win32con as K
import win32gui as g

STYLES = (("Dot","Ponto"), ("Cross","Cruz"), ("Ring","Anel"),
          ("Ring + dot","Anel + ponto"), ("Open cross","Cruz aberta"),
          ("Diamond","Losango"), ("Image","Imagem"))
CUSTOM = len(STYLES)-1
MAX_SIDE = 97
user, gdi = c.windll.user32,c.windll.gdi32
gdi.CreateDIBSection.restype = w.HBITMAP
gdi.CreateDIBSection.argtypes = [w.HDC,c.c_void_p,w.UINT,c.POINTER(c.c_void_p),w.HANDLE,w.DWORD]
user.UpdateLayeredWindow.argtypes = [w.HWND,w.HDC,c.POINTER(w.POINT),c.POINTER(w.SIZE),
                                     w.HDC,c.POINTER(w.POINT),w.DWORD,c.c_void_p,w.DWORD]
blend = c.windll.msimg32.AlphaBlend
blend.argtypes = [w.HDC,c.c_int,c.c_int,c.c_int,c.c_int]*2+[w.DWORD]


class ColorDialog(c.Structure):
    _fields_ = [('size',w.DWORD),('owner',w.HWND),('instance',w.HWND),('color',w.DWORD),
                ('palette',c.POINTER(w.DWORD)),('flags',w.DWORD),('data',w.LPARAM),
                ('hook',c.c_void_p),('template',w.LPCWSTR)]


def choose_color(owner, color):
    palette = (w.DWORD*16)(*([0xffffff]*16))
    init = int.from_bytes(bytes.fromhex(color),'little')
    dlg = ColorDialog(c.sizeof(ColorDialog),owner,None,init,palette,3)
    if c.windll.comdlg32.ChooseColorW(c.byref(dlg)):
        return dlg.color.to_bytes(3,'little').hex()
    return color


def choose_image(owner,title):
    try:
        result = g.GetOpenFileNameW(hwndOwner=owner,Title=title,
            Filter="PNG, JPEG, BMP\0*.png;*.jpg;*.jpeg;*.bmp\0\0",
            Flags=K.OFN_FILEMUSTEXIST|K.OFN_PATHMUSTEXIST|K.OFN_NOCHANGEDIR|K.OFN_EXPLORER)
        return result[0] if result else None
    except g.error as exc:
        if exc.winerror:
            raise
        return None


def decode_image(path):
    """Resize once with Windows GDI+ and keep only a small premultiplied bitmap."""
    if os.path.getsize(path)>16*1024*1024:
        raise ValueError('file size')
    gd = c.windll.gdiplus
    token = c.c_size_t()
    src, dst, ctx = c.c_void_p(), c.c_void_p(), c.c_void_p()
    width,height = w.UINT(),w.UINT()
    n = MAX_SIDE
    pixels = (c.c_ubyte*(4*n*n))()
    def check(status):
        if status:
            raise ValueError('GDI+ image error')
    startup = (c.c_size_t*4)(1,0,0,0)
    check(gd.GdiplusStartup(c.byref(token),startup,None))
    try:
        check(gd.GdipLoadImageFromFile(c.c_wchar_p(str(path)),c.byref(src)))
        check(gd.GdipGetImageWidth(src,c.byref(width)))
        check(gd.GdipGetImageHeight(src,c.byref(height)))
        a,b = width.value,height.value
        if not a or not b or a*b>16_777_216:
            raise ValueError('image dimensions')
        check(gd.GdipCreateBitmapFromScan0(n,n,n*4,0x000E200B,pixels,c.byref(dst)))
        check(gd.GdipGetImageGraphicsContext(dst,c.byref(ctx)))
        check(gd.GdipSetInterpolationMode(ctx,7))
        scale = n/max(a,b)
        sx,sy = max(1,round(a*scale)),max(1,round(b*scale))
        check(gd.GdipDrawImageRectI(ctx,src,(n-sx)//2,(n-sy)//2,sx,sy))
        check(gd.GdipFlush(ctx,1))
        if not any(pixels[3::4]):
            raise ValueError('empty image')
        return bytes(pixels)
    finally:
        if ctx: gd.GdipDeleteGraphics(ctx)
        if dst: gd.GdipDisposeImage(dst)
        if src: gd.GdipDisposeImage(src)
        gd.GdiplusShutdown(token)


def marker_center(frame, pos, rect, zoom, locked, follow):
    x,y,n = frame
    if not follow:
        a,b = n//2,n//2
    elif not locked:
        return pos
    else:
        # Project the center of the source pixel through the magnifier transform.
        def project(offset):
            return max(0,min(n-1,int((offset+0.5)*zoom)))
        a,b = project(pos[0]-rect.left),project(pos[1]-rect.top)
    return x+2+a,y+2+b


@lru_cache(maxsize=12)
def bitmap(style,side,color,custom,tint):
    rgb = bytes.fromhex(color)[::-1]
    out = bytearray()
    radius = side//2
    stroke = max(0.9,side/28)
    if style == CUSTOM and custom:
        # Area average preserves fine lines and transparent edges on downsampling.
        for y in range(side):
            for x in range(side):
                samples = [4*(j*MAX_SIDE+i)
                           for j in range(y*MAX_SIDE//side,(y+1)*MAX_SIDE//side)
                           for i in range(x*MAX_SIDE//side,(x+1)*MAX_SIDE//side)]
                pixel = [sum(custom[k+ch] for k in samples)//len(samples) for ch in range(4)]
                if tint:
                    pixel[:3] = [v*pixel[3]//255 for v in rgb]
                out.extend(pixel)
        return bytes(out)
    for j in range(-radius,radius+1):
        for i in range(-radius,radius+1):
            a,b = sorted((abs(i),abs(j)))
            d = hypot(a,b)
            ring = abs(d-(radius-stroke-1))-stroke
            if style==0: distance = d-radius+1
            elif style==1: distance = max(a-stroke,b-radius+1)
            elif style==2: distance = ring
            elif style==4: distance = max(a-stroke,b-radius+1,radius*.34-b)
            elif style==5: distance = abs(a+b-radius+2)*.707-stroke
            else: distance = min(ring,d-max(1.6,radius*.18))
            coverage = max(0.,min(1.,.5-distance))
            alpha = max(coverage,.76*max(0.,min(1.,1.6-distance)))
            out.extend(round(v*coverage) for v in rgb)
            out.append(round(255*alpha))
    return bytes(out)


def paint(dc, hwnd, center, side, pixels, opacity):
    mem = g.CreateCompatibleDC(0)
    ptr = c.c_void_p()
    info = struct.pack('<IiiHHIIiiII',40,side,-side,1,32,0,0,0,0,0,0)
    dib = gdi.CreateDIBSection(None,info,0,c.byref(ptr),None,0)
    if not dib:
        g.DeleteDC(mem)
        raise c.WinError()
    old = g.SelectObject(mem,dib)
    try:
        c.memmove(ptr,pixels,len(pixels))
        alpha = round(255*opacity/100)
        point = w.POINT(center[0]-side//2,center[1]-side//2)
        if hwnd:
            func = (c.c_ubyte*4)(0,0,alpha,1)
            if not user.UpdateLayeredWindow(hwnd,None,c.byref(point),c.byref(w.SIZE(side,side)),
                    mem,c.byref(w.POINT(0,0)),0,func,2):
                raise c.WinError()
        else:
            blend(dc,point.x,point.y,side,side,mem,0,0,side,side,(1<<24)|(alpha<<16))
    finally:
        g.SelectObject(mem,old)
        g.DeleteObject(dib)
        g.DeleteDC(mem)


gdi.CreateRectRgn.restype = w.HRGN
user.SetWindowRgn.argtypes = [w.HWND,w.HRGN,w.BOOL]


class Marker:
    clip = None
    hwnd = None
    previous = None
    position = None
    custom = b''

    def __init__(self,folder):
        self.path = os.path.join(folder,'marker.bgra')
        try:
            with open(self.path,'rb') as f:
                data = f.read(MAX_SIDE**2*4+1)
            if len(data)==MAX_SIDE**2*4:
                self.custom = data
        except OSError:
            pass

    def load(self,path):
        data = decode_image(path)
        os.makedirs(os.path.dirname(self.path),exist_ok=True)
        with open(self.path+'.tmp','wb') as f:
            f.write(data)
        os.replace(self.path+'.tmp',self.path)
        self.custom = data
        self.previous = None

    def create(self,owner,flags,instance):
        self.hwnd = g.CreateWindowEx(flags,'STATIC','',K.WS_POPUP,0,0,1,1,owner,0,instance,None)
        self.previous = self.position = None

    def draw(self,app,center,dc=None,scale=1):
        n = max(5,min(MAX_SIDE,round(app.marker_size*scale)|1))
        key = (app.marker_style,n,app.marker_color,app.marker_opacity,app.marker_tint)
        if dc or self.previous != key:
            pixels = bitmap(app.marker_style,n,app.marker_color,self.custom,app.marker_tint)
            paint(dc,None if dc else self.hwnd,center,n,pixels,app.marker_opacity)
            if dc: return
            self.previous = key
            g.ShowWindow(self.hwnd,K.SW_SHOWNOACTIVATE)
        elif self.position != center:
            g.SetWindowPos(self.hwnd,0,center[0]-n//2,center[1]-n//2,0,0,
                           K.SWP_NOSIZE|K.SWP_NOZORDER|K.SWP_NOACTIVATE)
        self.position = center
        # A pointer near an edge must not draw into a neighboring display.
        x,y,width = app.frame
        left,top = center[0]-n//2-x-2,center[1]-n//2-y-2
        clip = (max(0,-left),max(0,-top),min(n,width-left),min(n,width-top))
        if clip == (0,0,n,n):
            clip = None
        if clip != self.clip:
            region = gdi.CreateRectRgn(*clip) if clip else None
            if user.SetWindowRgn(self.hwnd,region,True):
                self.clip = clip
            elif region:
                g.DeleteObject(region)

    def hide(self):
        if self.hwnd and self.previous:
            g.ShowWindow(self.hwnd,0)
            self.previous = self.position = None

    def close(self):
        if self.hwnd and g.IsWindow(self.hwnd):
            g.DestroyWindow(self.hwnd)
        self.hwnd = self.previous = self.position = self.clip = None
