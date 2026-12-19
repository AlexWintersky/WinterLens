"""Winter Lens • Windows x64"""
import ctypes as c
from ctypes import wintypes as w
import os
import threading
from lens_config import (ANCHORS, HEIGHT, WIDTH, MODS, VERSION, Preferences,
                         clamp, displays, geometry, key_text, panel_scale,
                         pinned_source, placement, valid_key)
import lens_marker as mk
import lens_snip as snip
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

PREPARE = 0x8004

class InputThread(threading.Thread):
    """Keep synchronous Windows input callbacks off the magnifier thread."""
    def __init__(self, app):
        super().__init__(daemon=True, name="Lens input")
        self.ready = threading.Event()
        self.error = None
        self.mouse_hook = None
        self.mouse_proc = HOOK(app.mouse)
        self.key_proc = HOOK(self.keyboard)
        self.capture = app.capture_key

    def watch_wheel(self, enabled):
        if enabled and not self.mouse_hook:
            self.mouse_hook = u.SetWindowsHookExW(14,self.mouse_proc,instance,0)
        elif not enabled and self.mouse_hook:
            u.UnhookWindowsHookEx(self.mouse_hook)
            self.mouse_hook = None

    def keyboard(self, code, msg, ptr):
        if code == 0:
            key = w.DWORD.from_address(ptr).value
            if key in (K.VK_LSHIFT,K.VK_RSHIFT,K.VK_SHIFT):
                # Windows updates async key state *after* this callback.
                other = K.VK_RSHIFT if key == K.VK_LSHIFT else K.VK_LSHIFT
                down = msg in (K.WM_KEYDOWN,K.WM_SYSKEYDOWN)
                self.watch_wheel(down or bool(u.GetAsyncKeyState(other)&0x8000))
        return self.capture(code,msg,ptr)

    def run(self):
        msg = w.MSG()
        keyboard = None
        try:
            u.PeekMessageW(c.byref(msg),None,0,0,0)
            keyboard = u.SetWindowsHookExW(13,self.key_proc,instance,0)
            if not keyboard:
                raise c.WinError()
            self.watch_wheel(bool(u.GetAsyncKeyState(K.VK_SHIFT)&0x8000))
            self.ready.set()
            while u.GetMessageW(c.byref(msg),None,0,0)>0:
                u.DispatchMessageW(c.byref(msg))
        except Exception as exc:
            self.error = exc
        finally:
            self.watch_wheel(False)
            if keyboard:
                u.UnhookWindowsHookEx(keyboard)
            self.ready.set()
            self.key_proc = self.mouse_proc = self.capture = None

    def close(self):
        if self.is_alive():
            u.PostThreadMessageW(self.native_id,K.WM_QUIT,0,0)
            self.join(timeout=0.5)


class Lens(Preferences):
    active = False
    host = child = hook = None
    last = None
    remainder = 0
    initialized = False
    focus = 0
    dirty = False
    editing = None
    number = ''
    frame = None
    source_rect = None
    snip_hot = False

    def tr(self,en,pt):
        return pt if self.pt else en

    def load(self):
        self.load_settings(settings)

    def save(self):
        u.KillTimer(self.h,2)
        if self.dirty:
            self.dirty = False
            try:
                self.write_settings(settings)
            except OSError:
                self.alert(self.tr("Could not save settings in ","Erro ao salvar em ")+folder)

    def __init__(self):
        self.load()
        self.marker = mk.Marker(folder)
        self.snapshot = snip.Snapshot(instance)
        self.marker_page = False
        if self.marker_style==mk.CUSTOM and not self.marker.custom:
            self.marker_style = 3
        self.screens = displays()
        self.select_screen()
        self.editing = None
        self.has_tray = False
        self.reg = [None,None]
        self.next_id = 3
        self.scale = panel_scale(self.screens[0]['Work'],u.GetDpiForSystem())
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
        rect = w.RECT(0,0,self.p(WIDTH),self.p(HEIGHT))
        u.AdjustWindowRect(c.byref(rect),style,False)
        self.h = g.CreateWindow(cls.lpszClassName,NAME,style,0,0,rect.right-rect.left,rect.bottom-rect.top,0,0,instance,None)
        try:
            c.windll.dwmapi.DwmSetWindowAttribute(self.h,20,c.byref(c.c_int(1)),4)
        except OSError:
            pass
        for i,(mod,key) in enumerate(self.keys):
            if u.RegisterHotKey(self.h,i+1,0x4000|mod,key):
                self.reg[i] = i+1
        self.tray(True)
        if None in self.reg:
            self.open()
            bad = ', '.join(key_text(self.keys[i]) for i,v in enumerate(self.reg) if not v)
            self.alert(bad + self.tr(" is unavailable. Click the shortcut to change it.",
                                     " indisponível. Clique no atalho para alterá-lo."))

    def select_screen(self):
        self.screen = next((m for m in self.screens if m['Device']==self.device), self.screens[0])
        if not self.device:
            self.device = self.screen['Device']

    def position(self):
        bounds = self.screen['Monitor']
        coords = self.xy
        if self.origin:
            coords = tuple(v + current - saved for v,current,saved in zip(coords,bounds,self.origin))
        return placement(bounds,self.size,self.anchor,coords)

    def bind(self,i,mod,key):
        pair = mod,key
        if not valid_key(*pair):
            self.alert(self.tr("Use Ctrl or Alt with a letter, number or navigation key, or use F1–F24 except F12.",
                               "Use Ctrl ou Alt com letra, número ou tecla de navegação, ou F1–F24 exceto F12."))
            return False
        if self.reg[i] and pair==self.keys[i]:
            return True
        # Reserve the replacement first so a conflict never disables the old key.
        new_id = self.next_id
        if pair==self.keys[1-i] or not u.RegisterHotKey(self.h,new_id,0x4000|mod,key):
            self.alert(self.tr("Shortcut unavailable. Choose another combination.",
                               "Atalho indisponível. Escolha outra combinação."))
            return False
        if self.reg[i]:
            u.UnregisterHotKey(self.h,self.reg[i])
        self.reg[i] = new_id
        self.next_id = next(n for n in (1,2,3) if n not in self.reg)
        self.keys[i] = pair
        self.change()
        return True

    def p(self,n):
        return round(n*self.scale)

    def alert(self,msg):
        g.MessageBox(self.h,msg,NAME,K.MB_ICONWARNING)

    def tray(self,add=False):
        tip = NAME+"  •  "+key_text(self.keys[0])
        if self.active:
            tip += f"  •  {self.zoom:g}×"
        if self.locked:
            tip += self.tr("  •  Locked","  •  Fixa")
        try:
            g.Shell_NotifyIcon(0 if add else 1,(self.h,1,7,TRAY,self.icon,tip))
            self.has_tray = True
        except g.error:
            if add:
                self.has_tray = False
                self.open()

    def capture_key(self,code,msg,ptr):
        # Observe just the Windows capture shortcuts while the lens is on.
        # Always forward the original event, even if the desktop is unavailable.
        if code==0 and msg in (K.WM_KEYDOWN,K.WM_SYSKEYDOWN):
            key = w.DWORD.from_address(ptr).value
            if self.snapshot.hwnd:
                if key==K.VK_ESCAPE:
                    g.PostMessage(self.h,snip.RESTORE,0,0)
            elif self.active and not self.snapshot.busy and (
                    key==K.VK_SNAPSHOT or
                    (key==ord('S') and u.GetAsyncKeyState(K.VK_SHIFT)&0x8000 and
                     (u.GetAsyncKeyState(K.VK_LWIN)|u.GetAsyncKeyState(K.VK_RWIN))&0x8000)):
                g.PostMessage(self.h,PREPARE,0,0)
        return u.CallNextHookEx(None,code,msg,ptr)

    def prepare_snip(self,launch=False):
        if not self.active or self.snapshot.busy or self.snapshot.hwnd:
            return
        u.KillTimer(self.h,3)
        self.snapshot.busy = True
        try:
            self.update()
            self.marker.hide()
            g.ShowWindow(self.host,K.SW_HIDE)
            snip.dwm.DwmFlush()
            dc = g.GetDC(0)
            try:
                self.snapshot.show(self,dc)
            finally:
                g.ReleaseDC(0,dc)
            if launch:
                os.startfile('ms-screenclip:')
        except Exception as exc:
            self.resume_live()
            if launch:
                self.alert(self.tr("Could not start screen snipping.","Falha ao iniciar o recorte.")+'\n'+str(exc))
        finally:
            self.snapshot.busy = False

    def resume_live(self):
        self.snapshot.close()
        self.last = None
        if self.active:
            g.ShowWindow(self.host,K.SW_SHOWNOACTIVATE)

    def mouse(self,code,msg,ptr):
        if self.snapshot.hwnd:
            if code==0 and msg==K.WM_LBUTTONUP:
                g.PostMessage(self.h,snip.RESTORE,0,0)
            return u.CallNextHookEx(None,code,msg,ptr)
        if code == 0 and msg == K.WM_MOUSEWHEEL and u.GetAsyncKeyState(K.VK_SHIFT)&0x8000:
            delta = c.c_short.from_address(ptr+10).value
            g.PostMessage(self.h,WHEEL,0,delta)
            return 1
        return u.CallNextHookEx(None,code,msg,ptr)

    def create(self):
        if not self.initialized:
            if not mag.MagInitialize():
                raise OSError(self.tr("Windows magnification could not start.","Falha ao iniciar a ampliação do Windows."))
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
        self.marker.create(self.host,flags,instance)
        excluded = (w.HWND*2)(self.host,self.marker.hwnd)
        if not mag.MagSetWindowFilterList(self.child,0,2,excluded):
            raise OSError(self.tr("Could not exclude the lens from its own image.","Erro ao excluir a lupa da imagem."))

    def update(self):
        pos = g.GetCursorPos()
        # Only geometry depends on pointer motion. Video frames change in place.
        if self.last != pos or self.source_rect is None:
            self.source_rect = self.layout_lens(pos)
            self.last = pos
            if self.marker_on:
                center = mk.marker_center(self.frame,pos,self.source_rect,self.zoom,self.locked,self.marker_follow)
                self.marker.draw(self,center)
            else:
                self.marker.hide()
        if not mag.MagSetWindowSource(self.child,self.source_rect):
            raise OSError(self.tr("Could not magnify the screen.","Erro ao ampliar a tela."))
        g.InvalidateRect(self.child,None,False)

    def layout_lens(self,pos):
        bounds = api.GetMonitorInfo(api.MonitorFromPoint(pos,2))['Monitor']
        if self.locked:
            x,y,n = self.position()
            rect = pinned_source(pos,bounds,n,self.zoom)
        else:
            a,b,n,rect = geometry(*pos,bounds,self.size,self.zoom)
            x,y = a-2,b-2
        if self.last is None or n != self.side:
            self.side = n
            g.MoveWindow(self.child,2,2,n,n,True)
            z = self.zoom
            matrix = (c.c_float*9)(z,0,0,0,z,0,0,0,1)
            if not mag.MagSetWindowTransform(self.child,matrix):
                raise OSError(self.tr("Could not set zoom.","Erro ao ajustar o zoom."))
        if self.frame != (x,y,n):
            flags = K.SWP_NOACTIVATE | K.SWP_NOZORDER
            if self.frame and self.frame[2] == n:
                flags |= K.SWP_NOSIZE
            g.SetWindowPos(self.host,0,x,y,n+4,n+4,flags)
            self.frame = x,y,n
        return rect

    def stop(self):
        u.KillTimer(self.h,1)
        u.KillTimer(self.h,3)
        self.active = False
        if self.hook:
            self.hook.close()
            self.hook = None
        if self.snip_hot:
            u.UnregisterHotKey(self.h,snip.SNIP_ID)
            self.snip_hot = False
        self.snapshot.close()
        self.last = None
        self.remainder = 0
        self.frame = None
        self.source_rect = None
        self.marker.close()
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
                self.hook = InputThread(self)
                self.hook.start()
                self.hook.ready.wait()
                if self.hook.error:
                    raise self.hook.error
                if (3,ord('S')) not in self.keys:
                    self.snip_hot = bool(u.RegisterHotKey(self.h,snip.SNIP_ID,0x4003,ord('S')))
                self.active = True
                g.ShowWindow(self.host,K.SW_SHOWNOACTIVATE)
                if not u.SetTimer(self.h,1,15,None):
                    raise c.WinError()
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

    def fit_panel(self,work,dpi,point=None):
        scale = panel_scale(work,dpi)
        if scale != self.scale:
            self.scale = scale
            for font in self.fonts.values():
                g.DeleteObject(font)
            self.fonts.clear()
        rect = w.RECT(0,0,self.p(WIDTH),self.p(HEIGHT))
        u.AdjustWindowRectExForDpi(c.byref(rect),K.WS_CAPTION|K.WS_SYSMENU|K.WS_MINIMIZEBOX,False,0,dpi)
        width,height = rect.right-rect.left,rect.bottom-rect.top
        l,t,r,b = work
        x,y = point or ((l+r-width)//2,(t+b-height)//2)
        g.SetWindowPos(self.h,0,clamp(x,l,r-width),clamp(y,t,b-height),width,height,
                       K.SWP_NOZORDER|K.SWP_NOACTIVATE)
        g.InvalidateRect(self.h,None,False)

    def open(self):
        try:
            point = g.GetCursorPos()
        except g.error:
            point = (0,0)
        if not g.IsWindowVisible(self.h):
            monitor = api.MonitorFromPoint(point,2)
            work = api.GetMonitorInfo(monitor)['Work']
            dx,dy = w.UINT(),w.UINT()
            c.windll.shcore.GetDpiForMonitor(w.HANDLE(int(monitor)),0,c.byref(dx),c.byref(dy))
            self.fit_panel(work,dx.value or u.GetDpiForSystem())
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
                g.DrawText(dc,txt,-1,(p(x),p(y),p(x+width),p(y+height)),36+K.DT_NOPREFIX+int(center))
            t = self.tr
            box(-10,-10,WIDTH+20,HEIGHT+20,BG)
            label(22,10,180,44,"Winter Lens",27,WHITE,True)
            label(186,14,54,38,"v"+VERSION,15,DIM)
            status = t("●  On","●  Ativa") if self.active else t("○  Off","○  Inativa")
            label(264,14,100,38,status,16,AQUA,True,True)
            self.buttons = []
            def button(action,x,y,width,height,txt,primary=False,size=16):
                edit = action == self.editing
                box(x,y,width,height,AQUA if primary or edit else BTN)
                label(x,y,width,height,txt,size,INK if primary or edit else WHITE,True,True)
                self.buttons.append((action,tuple(map(p,(x,y,x+width,y+height)))))
            button('lang',376,15,118,36,t("EN  /  PT-BR","PT-BR  /  EN"),False,14)
            if self.marker_page:
                self.draw_marker_page(dc,box,label,button)
                if 0 < self.focus <= len(self.buttons):
                    x,y,X,Y = self.buttons[self.focus-1][1]
                    g.DrawFocusRect(dc,(x+4,y+4,X-4,Y-4))
                return
            for i,(x,title,value) in enumerate([
                    (22,t("Zoom","Ampliação"),f"{self.zoom:g}×".replace('.',',' if self.pt else '.')),
                    (264,t("Lens size","Tamanho da lupa"),f"{self.size} px")]):
                box(x,65,230,84,CARD)
                label(x+14,72,205,24,title,15,DIM)
                label(x+14,96,118,42,value,22,WHITE,True)
                button(i*2,x+130,98,40,38,"−",False,22)
                button(i*2+1,x+178,98,40,38,"+",False,22)
            label(24,157,300,30,t("Shortcuts","Atalhos"),18,WHITE,True)
            label(290,158,204,28,t("Shift + wheel  ·  Zoom","Shift + rolagem  ·  Zoom"),15,DIM,False,True)
            box(22,193,472,112,CARD)
            for i,(action,title) in enumerate([('lenskey',t("Toggle lens","Ligar / desligar")),
                                                ('lockkey',t("Toggle lock","Fixar / soltar"))]):
                y = 204+50*i
                label(38,y,185,40,title,17)
                txt = key_text(self.keys[i]) if self.reg[i] else "!  "+key_text(self.keys[i])
                if self.editing==action:
                    txt = t("Press keys…","Pressione as teclas…")
                button(action,225,y,253,40,txt,False,15)
            label(24,315,270,36,t("Lens position","Posição da lupa"),18,WHITE,True)
            lock = ("☑  " if self.locked else "☐  ")+t("Lock on screen","Fixar na tela")
            button('lock',297,315,197,36,lock,self.locked,16)
            box(22,361,472,134,CARD)
            l,top,r,b = self.screen['Monitor']
            idx = self.screens.index(self.screen)+1
            label(38,368,216,24,t("Display","Monitor"),15,DIM)
            label(264,368,208,24,t("Anchor","Âncora"),15,DIM)
            button('screen',38,394,214,37,f"{idx}   ·   {r-l} × {b-top}    ▾",False,15)
            button('anchor',264,394,214,37,t(*ANCHORS[self.anchor])+"   ▾",False,15)
            for i,(x,action) in enumerate([(38,'x'),(264,'y')]):
                label(x,441,32,40,action.upper(),17,AQUA,True)
                val = self.number+"|" if self.editing==action else str(self.position()[i])+" px"
                button(action,x+32,441,182,40,val)
            hint = t("Click a shortcut or coordinate to edit it.","Clique em um atalho ou coordenada para editar.")
            if self.editing in ('x','y'):
                hint = t("Desktop pixels   ·   Enter to apply   ·   Esc to cancel",
                         "Pixels da área de trabalho   ·   Enter salva   ·   Esc cancela")
            elif self.editing:
                hint = t("Press a combination   ·   Esc to cancel","Pressione a combinação   ·   Esc cancela")
            label(8,497,500,34,hint,15,DIM,False,True)
            button("marker",22,536,230,40,("☑  " if self.marker_on else "☐  ")+t("Show marker","Mostrar mira"),self.marker_on)
            button("customize",264,536,230,40,t("Customize marker  ›","Personalizar mira  ›"))
            button(4,22,588,188,46,t("Reset zoom & size","Restaurar medidas"),False,16)
            button(5,222,588,272,46,self.toggle_name(),True,17)
            footer = t("Close to tray","Fechar minimiza para a bandeja") if self.has_tray else t("Close to exit","Fechar encerra o app")
            if self.active and self.snip_hot:
                footer = t("Snip with the lens","Recortar com a lupa")+"   ·   Ctrl + Alt + S"
            label(0,637,WIDTH,32,footer,14,DIM,False,True)
            if 0 < self.focus <= len(self.buttons):
                x,y,X,Y = self.buttons[self.focus-1][1]
                g.DrawFocusRect(dc,(x+4,y+4,X-4,Y-4))
        finally:
            g.EndPaint(h,ps)

    def draw_marker_page(self,dc,box,label,button):
        t = self.tr
        label(22,62,248,42,t("Click marker","Mira da lupa"),21,WHITE,True)
        button('marker',296,65,198,36,("☑  " if self.marker_on else "☐  ")+t("Show marker","Mostrar mira"),self.marker_on)
        box(22,114,472,130,CARD)
        box(32,124,110,110,rgb('0d121a'))
        self.marker.draw(self,(self.p(87),self.p(179)),dc,self.scale)
        label(158,124,300,26,t("Preview","Prévia"),16,DIM)
        label(158,151,316,34,t(*mk.STYLES[self.marker_style]),22,WHITE,True)
        label(158,190,312,30,t("Click point","Ponto de clique") if self.marker_follow else t("Lens center","Centro da lupa"),16,AQUA)
        for i,(en,pt) in enumerate(mk.STYLES[:mk.CUSTOM]):
            button('style'+str(i),22+(i%3)*160,257+44*(i//3),152,37,t(en,pt),self.marker_style==i,15)
        button('image',22,348,230,38,t("Load image…","Carregar imagem…"),False,16)
        if self.marker.custom:
            button('custom',264,348,230,38,t("Saved image","Imagem salva"),self.marker_style==mk.CUSTOM,16)
        else:
            label(264,348,230,38,"PNG   ·   JPEG   ·   BMP",15,DIM,False,True)
        box(22,398,472,133,CARD)
        for y,title,key,value in [(408,t("Size","Tamanho"),"size",f"{self.marker_size} px"),
                                   (450,t("Opacity","Opacidade"),"alpha",f"{self.marker_opacity}%")]:
            label(38,y,170,34,title,16,WHITE,True)
            button(key+'-',228,y,46,34,"−",False,20)
            label(278,y,150,34,value,17,AQUA,True,True)
            button(key+'+',432,y,46,34,"+",False,20)
        label(38,491,82,32,t("Color","Cor"),16,WHITE,True)
        box(111,495,24,24,rgb(self.marker_color))
        button("color",146,491,140,32,"#"+self.marker_color.upper(),False,15)
        self.buttons[-1] = ("color",tuple(map(self.p,(104,491,286,523))))
        if self.marker_style==mk.CUSTOM:
            button("tint",296,491,182,32,("☑ " if self.marker_tint else "☐ ")+t("Tint image","Colorir imagem"),self.marker_tint,15)
        else:
            label(294,491,184,32,t("Click to change","Clique para mudar"),14,DIM,False,True)
        button('clickpoint',22,544,230,37,t("Click point","Ponto de clique"),self.marker_follow)
        button('center',264,544,230,37,t("Lens center","Centro da lupa"),not self.marker_follow)
        label(10,585,496,28,t("Tracks the click even at screen edges.","Segue o clique até nas bordas da tela.") if self.marker_follow else t("Stays centered even when the pointer moves off center.","Fica no centro mesmo se o cursor sair dele."),14,DIM,False,True)
        button('back',22,618,472,40,t("Back to lens","Voltar à lupa"),True)

    def marker_action(self,i):
        if i in ('customize','back'):
            self.marker_page = i=='customize'
            self.focus = 0
        elif i=='marker':
            self.marker_on = not self.marker_on
        elif i.startswith('style'):
            self.marker_style = int(i[-1])
        elif i=='custom' and self.marker.custom:
            self.marker_style = mk.CUSTOM
        elif i=='image':
            try:
                path = mk.choose_image(self.h,self.tr("Choose a marker","Escolha a imagem da mira"))
                if path:
                    self.marker.load(path)
                    self.marker_style = mk.CUSTOM
                    self.marker_tint = False
            except (OSError,ValueError,g.error):
                self.alert(self.tr("Choose a visible PNG, JPEG or BMP up to 16 MB and 16 megapixels.",
                                   "Escolha um PNG, JPEG ou BMP visível de até 16 MB e 16 megapixels."))
        elif i=='color':
            old = self.marker_color
            self.marker_color = mk.choose_color(self.h,old)
            if self.marker_style==mk.CUSTOM and old!=self.marker_color:
                self.marker_tint = True
        elif i=='tint':
            self.marker_tint = not self.marker_tint
        elif i in ('clickpoint','center'):
            self.marker_follow = i=='clickpoint'
        elif i in ('alpha+','alpha-'):
            self.marker_opacity = clamp(self.marker_opacity+(5 if i=='alpha+' else -5),5,100)
        elif i in ('size+','size-'):
            self.marker_size = clamp(self.marker_size+(4 if i=='size+' else -4),5,97)
        self.refresh()
        if i not in ('customize','back'):
            self.dirty = True
            u.SetTimer(self.h,2,500,None)
            self.last = None
        g.UpdateWindow(self.h)

    def toggle_name(self):
        return self.tr("Turn lens off","Desligar lupa") if self.active else self.tr("Turn lens on","Ligar lupa")

    def popup(self,items,selected=-1,at=None):
        menu = g.CreatePopupMenu()
        try:
            for i,s in enumerate(items):
                g.AppendMenu(menu,K.MF_CHECKED if i==selected else 0,i+1,s)
            try:
                g.SetForegroundWindow(self.h)
            except g.error:
                pass
            x,y = at or g.GetCursorPos()
            # TPM_RETURNCMD | TPM_RIGHTBUTTON
            result = u.TrackPopupMenu(w.HMENU(int(menu)),258,x,y,0,self.h,None)
            g.PostMessage(self.h,0,0,0)
            return result-1
        finally:
            g.DestroyMenu(menu)

    def menu(self):
        lock = self.tr("Follow pointer","Seguir cursor") if self.locked else self.tr("Lock on screen","Fixar na tela")
        items = [self.toggle_name(),lock,self.tr("Settings","Configurações")]
        if self.active:
            items.append(self.tr("Snip in 3 seconds","Recortar em 3 segundos"))
        items.append(self.tr("Exit","Sair"))
        cmd = self.popup(items)
        if cmd==0: self.toggle()
        if cmd==1: self.action('lock')
        if cmd==2: self.open()
        if cmd==len(items)-1:
            g.DestroyWindow(self.h)
        elif cmd==3 and self.active:
            u.SetTimer(self.h,3,3000,None)

    def action(self,i):
        if self.editing in ('x','y') and self.editing!=i:
            self.commit_number()
        self.editing = None
        if i in ('x','y','lenskey','lockkey'):
            self.editing = i
            self.focus = next((k for k,(a,_) in enumerate(self.buttons,1) if a==i),0)
            self.number = ''
        elif i=='lang':
            self.pt = not self.pt
        elif i=='lock':
            self.locked = not self.locked
        elif i in ('screen','anchor'):
            x,_,_,y = next(rect for key,rect in self.buttons if key==i)
            point = g.ClientToScreen(self.h,(x,y))
            if i=='screen':
                items = []
                for j,m in enumerate(self.screens):
                    l,t,r,b = m['Monitor']
                    items.append(f"{j+1}   ·   {r-l} × {b-t}     ({l}, {t})")
                choice = self.popup(items,self.screens.index(self.screen),point)
                if choice>=0:
                    a,b = self.origin or self.screen['Monitor'][:2]
                    self.screen = self.screens[choice]
                    self.device = self.screen['Device']
                    l,t = self.screen['Monitor'][:2]
                    self.xy = (self.xy[0]+l-a,self.xy[1]+t-b)
                    self.origin = (l,t)
            else:
                choice = self.popup([self.tr(*v) for v in ANCHORS],self.anchor,point)
                if choice>=0:
                    self.xy = self.position()[:2]
                    self.origin = self.screen['Monitor'][:2]
                    self.device = self.screen['Device']
                    self.anchor = choice
        elif isinstance(i,str):
            return self.marker_action(i)
        elif i==5:
            self.toggle()
            return
        elif i==4:
            return self.change(reset=True)
        elif i<2:
            return self.change(dz=.25 if i else -.25)
        else:
            return self.change(ds=50 if i==3 else -50)
        self.change()

    def commit_number(self):
        if self.number not in ('','-'):
            coords = list(self.position()[:2])
            coords[int(self.editing=='y')] = int(self.number)
            self.anchor = 9
            self.xy = tuple(coords)
            self.origin = self.screen['Monitor'][:2]
            self.device = self.screen['Device']
        self.editing = None
        self.change()

    def keydown(self,key,repeat=False):
        if key==27:
            if self.editing:
                self.editing = None
                self.refresh()
            elif self.marker_page:
                self.marker_action('back')
            else:
                g.ShowWindow(self.h,0 if self.has_tray else K.SW_MINIMIZE)
            return
        if self.editing in ('lenskey','lockkey'):
            if key in (16,17,18,91,92,160,161,162,163,164,165) or repeat:
                return
            mod = sum(bit for bit,vk,_ in MODS if api.GetKeyState(vk)&0x8000)
            i = int(self.editing=='lockkey')
            self.editing = None
            self.bind(i,mod,key)
            self.refresh()
            return
        if self.editing in ('x','y'):
            if key in (13,9):
                self.commit_number()
                if key==13: return
            else:
                if key==8: self.number = self.number[:-1]
                if key in (189,109) and not self.number: self.number = '-'
                if 96<=key<=105: key-=48
                if 48<=key<=57 and len(self.number)<7: self.number+=chr(key)
                self.refresh()
                return
        if key==9 and self.buttons:
            self.focus = (self.focus-1+(-1 if api.GetKeyState(16)<0 else 1))%len(self.buttons)+1
            g.InvalidateRect(self.h,None,False)
        if key in (13,32) and self.focus and not repeat:
            self.action(self.buttons[self.focus-1][0])

    def proc(self,h,msg,wp,lp):
        if msg == K.WM_PAINT:
            self.draw(h)
        elif msg == K.WM_ERASEBKGND:
            return 1
        elif msg == PREPARE:
            self.prepare_snip()
        elif msg == snip.RESTORE:
            if self.snapshot.hwnd:
                self.resume_live()
        elif msg == K.WM_HOTKEY:
            if wp==snip.SNIP_ID and self.snip_hot:
                if self.snapshot.hwnd:
                    self.resume_live()
                else:
                    self.prepare_snip(True)
            elif self.editing in ('lenskey','lockkey'):
                if wp in self.reg:
                    i = int(self.editing=='lockkey')
                    self.editing = None
                    self.bind(i,*self.keys[self.reg.index(wp)])
                    self.refresh()
            elif wp == self.reg[0]:
                self.toggle()
            elif wp == self.reg[1]:
                self.action('lock')
        elif msg == K.WM_TIMER:
            if wp==2:
                self.save()
            elif wp==3:
                u.KillTimer(self.h,3)
                self.prepare_snip(True)
            elif wp==1 and self.active and not self.snapshot.busy:
                try:
                    if self.snapshot.hwnd:
                        if not self.snapshot.finished():
                            return 0
                        self.resume_live()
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
            for i,(x,y,X,Y) in self.buttons:
                if x <= (lp&65535) < X and y <= (lp>>16) < Y:
                    self.focus = 0
                    self.action(i)
                    break
        elif msg==K.WM_KEYDOWN or (msg==K.WM_SYSKEYDOWN and self.editing):
            if msg==K.WM_SYSKEYDOWN and wp==K.VK_F4:
                return g.DefWindowProc(h,msg,wp,lp)
            self.keydown(wp,bool(lp & (1<<30)))
        elif msg==K.WM_KILLFOCUS and self.editing:
            self.editing = None
            g.InvalidateRect(h,None,False)
        elif msg == K.WM_CLOSE or (msg == K.WM_SYSCOMMAND and wp&0xfff0 == K.SC_MINIMIZE):
            self.editing = None
            if not self.has_tray and msg == K.WM_CLOSE:
                g.DestroyWindow(h)
            else:
                g.ShowWindow(h,0 if self.has_tray else K.SW_MINIMIZE)
        elif msg==0x02E0 and hasattr(self,'h'):  # WM_DPICHANGED
            rect = w.RECT.from_address(lp)
            point = rect.left,rect.top
            work = api.GetMonitorInfo(api.MonitorFromRect((rect.left,rect.top,rect.right,rect.bottom),2))['Work']
            self.fit_panel(work,wp & 65535,point)
        elif msg == K.WM_DISPLAYCHANGE:
            if self.snapshot.hwnd:
                self.resume_live()
            self.screens = displays() or self.screens
            self.select_screen()
            if g.IsWindowVisible(h):
                work = api.GetMonitorInfo(api.MonitorFromWindow(h,2))['Work']
                self.fit_panel(work,u.GetDpiForWindow(h),g.GetWindowRect(h)[:2])
            self.last = None
            self.refresh()
        elif msg == K.WM_ENDSESSION and wp:
            self.save()
        elif msg == K.WM_DESTROY:
            self.stop()
            self.save()
            for hot in self.reg:
                if hot: u.UnregisterHotKey(h,hot)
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


