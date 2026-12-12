"""Winter Lens • Windows x64"""
import ctypes as c
from ctypes import wintypes as w
import os
import sys
import win32api as api
import win32con as K
import win32gui as g

u, mag = c.windll.user32, c.windll.Magnification
u.SetProcessDpiAwarenessContext(c.c_void_p(-4))
instance = api.GetModuleHandle(None)
ROOT = os.path.dirname(os.path.abspath(__file__))
folder = os.path.join(os.environ["LOCALAPPDATA"], "WinterLens")
settings = os.path.join(folder, "settings.txt")
NAME = "Winter Lens"
TRAY, WHEEL, OPEN = 0x8001, 0x8002, 0x8003
RESTART = g.RegisterWindowMessage("TaskbarCreated")
HOOK = c.WINFUNCTYPE(c.c_ssize_t, c.c_int, w.WPARAM, w.LPARAM)
u.SetWindowsHookExW.restype = w.HANDLE
u.SetWindowsHookExW.argtypes = [c.c_int, HOOK, w.HINSTANCE, w.DWORD]
u.UnhookWindowsHookEx.argtypes = [w.HANDLE]
u.CallNextHookEx.argtypes = [w.HANDLE, c.c_int, w.WPARAM, w.LPARAM]
u.CallNextHookEx.restype = c.c_ssize_t
mag.MagSetWindowSource.argtypes = [w.HWND, w.RECT]
mag.MagSetWindowTransform.argtypes = [w.HWND, c.c_void_p]
mag.MagSetWindowFilterList.argtypes = [w.HWND, w.DWORD, c.c_int, c.POINTER(w.HWND)]

def rgb(hexcode):
    return int.from_bytes(bytes.fromhex(hexcode), 'little')

BG, CARD, WHITE, DIM, AQUA, INK, BTN = map(rgb,
    ['101620','1b2635','f5f8ff','b6c6db','65eddb','102333','30445b'])

def clamp(x, lo, hi):
    return max(lo, min(hi, x))

def geometry(x, y, bounds, size, zoom):
    # Keep the pixel under the cursor stationary, including at screen edges.
    l,t,r,b = bounds
    n = min(size, r-l, b-t)
    a = clamp(x-n//2,l,r-n)
    d = clamp(y-n//2,t,b-n)
    sx = x-round((x-a)/zoom)
    sy = y-round((y-d)/zoom)
    span = int(n/zoom+0.99999)
    return a,d,n,w.RECT(sx,sy,sx+span,sy+span)

class Lens:
    active = False
    host = child = hook = None
    last = None
    remainder = 0
    zoom, size = 3., 500
    initialized = False
    focus = 0
    dirty = False

    def __init__(self):
        try:
            with open(settings) as f:
                z,n = f.read().split()
            self.zoom = clamp(round(float(z)*4)/4,1.25,12.)
            self.size = clamp(int(n),150,1500)
        except (OSError, ValueError, OverflowError):
            pass
        self.scale = u.GetDpiForSystem()/96
        self.fonts = {}
        self.buttons = []
        self.icon = g.LoadImage(0,os.path.join(ROOT,'lens.ico'),1,32,32,K.LR_LOADFROMFILE)
        self.brush = g.CreateSolidBrush(AQUA)
        cls = g.WNDCLASS()
        cls.hInstance = instance
        cls.hCursor = g.LoadCursor(0,K.IDC_ARROW)
        cls.hIcon = self.icon
        cls.lpszClassName = "WinterLensPanel"
        cls.lpfnWndProc = self.proc
        g.RegisterClass(cls)
        style = K.WS_CAPTION | K.WS_SYSMENU | K.WS_MINIMIZEBOX
        rect = w.RECT(0,0,self.p(448),self.p(434))
        u.AdjustWindowRect(c.byref(rect),style,False)
        l,t,r,b = rect.left,rect.top,rect.right,rect.bottom
        self.h = g.CreateWindow(cls.lpszClassName,NAME,style,0,0,r-l,b-t,0,0,instance,None)
        try:
            c.windll.dwmapi.DwmSetWindowAttribute(self.h,20,c.byref(c.c_int(1)),4)
        except OSError:
            pass
        self.callback = HOOK(self.mouse)
        self.hot = bool(u.RegisterHotKey(self.h,1,0x4001,ord('J')))
        self.tray(True)
        if not self.hot:
            self.open()
            self.alert("Alt + J já está em uso. Libere o atalho e reabra o Winter Lens.")

    def p(self,n):
        return round(n*self.scale)

    def alert(self,msg):
        g.MessageBox(self.h,msg,NAME,K.MB_ICONWARNING)

    def save(self):
        u.KillTimer(self.h,2)
        if self.dirty:
            try:
                os.makedirs(folder,exist_ok=True)
                with open(settings+'.tmp','w') as f:
                    f.write(f"{self.zoom} {self.size}")
                os.replace(settings+'.tmp',settings)
                self.dirty = False
            except OSError:
                self.dirty = False
                self.alert("Não foi possível salvar os ajustes em "+folder)

    def tray(self,add=False):
        tip = f"{NAME}  •  {self.zoom:g}×  •  Alt + J" if self.active else NAME+"  •  Alt + J"
        try:
            g.Shell_NotifyIcon(0 if add else 1,(self.h,1,7,TRAY,self.icon,tip))
            self.has_tray = True
        except g.error:
            if add:
                self.has_tray = False
                self.open()

    def mouse(self,code,msg,ptr):
        if code == 0 and msg == K.WM_MOUSEWHEEL and u.GetAsyncKeyState(K.VK_SHIFT)&0x8000:
            delta = c.c_short.from_address(ptr+10).value
            g.PostMessage(self.h,WHEEL,0,delta)
            return 1
        return u.CallNextHookEx(None,code,msg,ptr)

    def create(self):
        if not self.initialized:
            if not mag.MagInitialize():
                raise OSError("Falha ao iniciar a ampliação do Windows.")
            self.initialized = True
            cls = g.WNDCLASS()
            cls.hInstance = instance
            cls.lpszClassName = "WinterLensOverlay"
            cls.hbrBackground = self.brush
            cls.lpfnWndProc = g.DefWindowProc
            g.RegisterClass(cls)
        flags = K.WS_EX_LAYERED | K.WS_EX_TRANSPARENT | K.WS_EX_TOPMOST | K.WS_EX_TOOLWINDOW | K.WS_EX_NOACTIVATE
        self.host = g.CreateWindowEx(flags,"WinterLensOverlay","",K.WS_POPUP|K.WS_CLIPCHILDREN,0,0,1,1,0,0,instance,None)
        g.SetLayeredWindowAttributes(self.host,0,255,K.LWA_ALPHA)
        self.child = g.CreateWindowEx(0,"Magnifier","",K.WS_CHILD|K.WS_VISIBLE,2,2,1,1,self.host,0,instance,None)
        if not mag.MagSetWindowFilterList(self.child,0,1,(w.HWND*1)(self.host)):
            raise OSError("Erro ao excluir a lupa da imagem.")

    def update(self):
        pos = g.GetCursorPos()
        if self.last == pos:
            return
        bounds = api.GetMonitorInfo(api.MonitorFromPoint(pos,2))['Monitor']
        a,b,n,rect = geometry(*pos,bounds,self.size,self.zoom)
        if self.last is None or n != self.side:
            self.side = n
            g.MoveWindow(self.child,2,2,n,n,True)
            z = self.zoom
            matrix = (c.c_float*9)(z,0,0,0,z,0,0,0,1)
            if not mag.MagSetWindowTransform(self.child,matrix):
                raise OSError("Erro ao ajustar o zoom.")
        g.SetWindowPos(self.host,-1,a-2,b-2,n+4,n+4,K.SWP_NOACTIVATE)
        if not mag.MagSetWindowSource(self.child,rect):
            raise OSError("Erro ao ampliar a tela.")
        g.InvalidateRect(self.child,None,False)
        self.last = pos

    def stop(self):
        u.KillTimer(self.h,1)
        self.active = False
        self.last = None
        self.remainder = 0
        if self.hook:
            u.UnhookWindowsHookEx(self.hook)
            self.hook = None
        if self.host:
            g.DestroyWindow(self.host)
            self.host = self.child = None

    def toggle(self):
        if self.active:
            self.stop()
        else:
            try:
                self.create()
                self.update()
                self.hook = u.SetWindowsHookExW(14,self.callback,instance,0)
                if not self.hook:
                    raise c.WinError()
                self.active = True
                g.ShowWindow(self.host,K.SW_SHOWNOACTIVATE)
                u.SetTimer(self.h,1,15,None)
            except Exception as exc:
                self.stop()
                self.alert(str(exc))
        self.refresh()

    def refresh(self):
        self.tray()
        g.InvalidateRect(self.h,None,False)

    def change(self,dz=0,ds=0,reset=False):
        self.zoom = 3. if reset else clamp(self.zoom+dz,1.25,12.)
        self.size = 500 if reset else clamp(self.size+ds,150,1500)
        self.last = None
        self.dirty = True
        u.SetTimer(self.h,2,500,None)
        self.refresh()

    def open(self):
        try:
            point = g.GetCursorPos()
        except g.error:
            point = (0,0)
        l,t,r,b = api.GetMonitorInfo(api.MonitorFromPoint(point,2))['Work']
        x,y,X,Y = g.GetWindowRect(self.h)
        if not g.IsWindowVisible(self.h):
            g.SetWindowPos(self.h,0,(l+r-X+x)//2,(t+b-Y+y)//2,0,0,K.SWP_NOSIZE)
        g.ShowWindow(self.h,K.SW_RESTORE)
        try:
            g.SetForegroundWindow(self.h)
        except g.error:
            pass

    def draw(self,h):
        dc,ps = g.BeginPaint(h)
        try:
            p = self.p
            g.SetBkMode(dc,1)
            g.SelectObject(dc,g.GetStockObject(K.NULL_PEN))
            def box(x,y,width,height,color):
                brush = g.CreateSolidBrush(color)
                old = g.SelectObject(dc,brush)
                g.RoundRect(dc,p(x),p(y),p(x+width),p(y+height),p(16),p(16))
                g.SelectObject(dc,old)
                g.DeleteObject(brush)
            def label(x,y,width,height,txt,size,color=WHITE,bold=False,center=False):
                key = size,bold
                if key not in self.fonts:
                    f = g.LOGFONT()
                    f.lfFaceName = "Segoe UI"
                    f.lfHeight = -p(size)
                    f.lfWeight = 600 if bold else 400
                    self.fonts[key] = g.CreateFontIndirect(f)
                g.SelectObject(dc,self.fonts[key])
                g.SetTextColor(dc,color)
                g.DrawText(dc,txt,-1,(p(x),p(y),p(x+width),p(y+height)),36+int(center))
            box(-10,-10,470,460,BG)
            label(24,16,220,42,"Winter Lens",28,WHITE,True)
            label(304,19,120,40,"●  Ativa" if self.active else "○  Em espera",16,AQUA,True,True)
            self.buttons = []
            def button(x,y,width,height,txt,primary=False):
                box(x,y,width,height,AQUA if primary else BTN)
                label(x,y,width,height,txt,25 if width<60 else 17,INK if primary else WHITE,True,True)
                self.buttons.append(tuple(map(p,(x,y,x+width,y+height))))
            for y,title,value in [(76,"Ampliação",f"{self.zoom:g}×".replace('.',',')),(170,"Tamanho da lupa",f"{self.size} × {self.size} px")]:
                box(24,y,400,82,CARD)
                label(42,y+8,200,24,title,16,DIM)
                label(42,y+30,240,42,value,24,WHITE,True)
                button(292,y+16,50,50,"−")
                button(354,y+16,50,50,"+")
            label(26,265,170,28,"Alt + J",16,AQUA,True)
            label(186,265,240,28,"Ligar ou desligar a lupa",16)
            label(26,294,170,28,"Shift + rolagem",16,AQUA,True)
            label(186,294,240,28,"Ajustar o zoom com a lupa",16)
            button(24,341,158,48,"Restaurar")
            button(194,341,230,48,"Desligar lupa" if self.active else "Ligar lupa",True)
            label(0,394,448,34,"Fechar mantém o aplicativo na bandeja." if self.has_tray else "Bandeja indisponível. Fechar encerra o aplicativo.",15,DIM,False,True)
            if self.focus:
                x,y,X,Y = self.buttons[self.focus-1]
                g.DrawFocusRect(dc,(x+4,y+4,X-4,Y-4))
        finally:
            g.EndPaint(h,ps)

    def action(self,i):
        if i==5:
            self.toggle()
        elif i==4:
            self.change(reset=True)
        elif i<2:
            self.change(dz=.25 if i else -.25)
        else:
            self.change(ds=50 if i==3 else -50)

    def menu(self):
        m = g.CreatePopupMenu()
        try:
            for i,s in enumerate(["Desligar lupa" if self.active else "Ligar lupa","Configurações","Sair"],1):
                g.AppendMenu(m,0,i,s)
            g.SetForegroundWindow(self.h)
            cmd = g.TrackPopupMenu(m,258,*g.GetCursorPos(),0,self.h,None)
            g.PostMessage(self.h,0,0,0)
            if cmd==1: self.toggle()
            if cmd==2: self.open()
            if cmd==3: g.DestroyWindow(self.h)
        finally:
            g.DestroyMenu(m)

    def proc(self,h,msg,wp,lp):
        if msg == K.WM_PAINT:
            self.draw(h)
        elif msg == K.WM_ERASEBKGND:
            return 1
        elif msg == K.WM_HOTKEY:
            self.toggle()
        elif msg == K.WM_TIMER:
            if wp==2:
                self.save()
            elif self.active:
                try:
                    self.update()
                except (g.error,api.error,OSError):
                    self.stop()
                    self.refresh()
        elif msg == WHEEL and self.active:
            self.remainder += lp
            steps = int(self.remainder/120)
            if steps:
                self.remainder -= steps*120
                self.change(dz=steps*.25)
        elif msg == TRAY:
            if lp == K.WM_LBUTTONUP: self.open()
            elif lp == K.WM_RBUTTONUP: self.menu()
        elif msg == RESTART:
            self.tray(True)
        elif msg == OPEN:
            self.open()
        elif msg == K.WM_LBUTTONUP:
            for i,(x,y,X,Y) in enumerate(self.buttons):
                if x <= (lp&65535) < X and y <= (lp>>16) < Y:
                    self.focus = 0
                    self.action(i)
                    break
        elif msg == K.WM_KEYDOWN:
            if wp == 27: g.ShowWindow(h,0)
            if wp == 9:
                self.focus = (self.focus-1+(-1 if api.GetKeyState(16)<0 else 1))%6+1
                g.InvalidateRect(h,None,False)
            if wp in (13,32) and self.focus: self.action(self.focus-1)
        elif msg == K.WM_CLOSE or (msg == K.WM_SYSCOMMAND and wp&0xfff0 == K.SC_MINIMIZE):
            if not self.has_tray and msg == K.WM_CLOSE:
                g.DestroyWindow(h)
            else:
                g.ShowWindow(h,0 if self.has_tray else K.SW_MINIMIZE)
        elif msg == K.WM_DISPLAYCHANGE:
            self.last = None
        elif msg == K.WM_DESTROY:
            self.stop()
            self.save()
            if self.hot: u.UnregisterHotKey(h,1)
            if self.initialized: mag.MagUninitialize()
            try: g.Shell_NotifyIcon(2,(h,1))
            except g.error: pass
            g.PostQuitMessage(0)
        else:
            return g.DefWindowProc(h,msg,wp,lp)
        return 0

if __name__ == "__main__":
    existing = g.FindWindow("WinterLensPanel",NAME)
    if existing:
        g.PostMessage(existing,OPEN,0,0)
    else:
        app = Lens()
        g.PumpMessages()


