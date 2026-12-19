import json
import tempfile
import os
import winterlens as wl
from winterlens import g, K, u, mag, w, c
from unittest.mock import patch


def dispatch_snip(app):
    assert not app.snapshot.hwnd
    msg = w.MSG()
    assert u.PeekMessageW(c.byref(msg),app.h,wl.PREPARE,wl.PREPARE,1)
    u.DispatchMessageW(c.byref(msg))


def pump_one():
    # A continuous frame timer can keep PumpWaitingMessages from returning.
    message=w.MSG()
    if u.PeekMessageW(c.byref(message),None,0,0,1):
        u.TranslateMessage(c.byref(message))
        u.DispatchMessageW(c.byref(message))
        return True
    return False

for screen in [(0,0,1920,1080),(-1366,-200,0,568)]:
    l,t,r,b=screen
    for zoom in (1.25,3,4.5,12):
        for x,y in [(l,t),(l+250,t+350),(r-1,b-1)]:
            a,d,n,rect=wl.geometry(x,y,screen,500,zoom)
            assert l<=a<=x<a+n<=r and t<=d<=y<d+n<=b
            assert l<=rect.left<rect.right<=r and t<=rect.top<rect.bottom<=b
            assert abs((x-rect.left)*zoom-(x-a))<=zoom/2

for bounds in [(0,0,1920,1080),(-1366,-768,0,0),(1920,0,3840,1080)]:
    l,t,r,b=bounds
    for anchor in range(10):
        x,y,n=wl.placement(bounds,1500,anchor,(-3000,5000))
        assert l<=x and t<=y and x+n+4<=r and y+n+4<=b
        for point in [(l,t),(r-1,b-1)]:
            rect=wl.pinned_source(point,bounds,n,1.25)
            assert l<=rect.left<rect.right<=r and t<=rect.top<rect.bottom<=b
assert wl.placement((-1920,0,0,1080),500,9,(-800,200))==(-800,200,500)
assert wl.placement((0,0,1920,1080),500,1,(0,0))==(708,0,500)

with tempfile.TemporaryDirectory() as tmp, patch.object(g,'GetCursorPos',return_value=(700,550)) as cursor, patch.object(g,'Shell_NotifyIcon') as tray, patch.object(u,'RegisterHotKey',return_value=1) as register, patch.object(u,'UnregisterHotKey',return_value=1):
    wl.folder=tmp
    wl.settings=os.path.join(tmp,'settings.txt')
    with open(wl.settings,'w') as f:
        f.write('2.75 450')
    app=wl.Lens()
    assert app.zoom==2.75 and app.size==450 and not app.pt and not app.locked
    app.action(4)
    app.alert=print
    assert not g.IsWindowVisible(app.h) and tray.called
    g.SendMessage(app.h,wl.TRAY,1,K.WM_LBUTTONUP)
    g.UpdateWindow(app.h)
    assert len(app.buttons)==16
    def screenshot(name):
        g.UpdateWindow(app.h)
        if not os.getenv("CHECK_PANEL"):
            return
        from PIL import Image
        import win32ui
        dc=g.GetDC(app.h)
        src=win32ui.CreateDCFromHandle(dc)
        dst=src.CreateCompatibleDC()
        bmp=win32ui.CreateBitmap()
        _,_,width,height=g.GetClientRect(app.h)
        bmp.CreateCompatibleBitmap(src,width,height)
        dst.SelectObject(bmp)
        dst.BitBlt((0,0),(width,height),src,(0,0),K.SRCCOPY)
        Image.frombuffer('RGB',(width,height),bmp.GetBitmapBits(True),'raw','BGRX',0,1).save(name+'.png')
        g.ReleaseDC(app.h,dc)
    def check_live_refresh():
        # A static pointer must not freeze a moving source or trigger layout work.
        with patch.object(mag,'MagSetWindowSource',wraps=mag.MagSetWindowSource) as capture, patch.object(
                g,'InvalidateRect',wraps=g.InvalidateRect) as repaint, patch.object(
                app,'layout_lens',wraps=app.layout_lens) as layout:
            for _ in range(12):
                g.SendMessage(app.h,K.WM_TIMER,1,0)
            assert capture.call_count == repaint.call_count == 12
            layout.assert_not_called()
            if os.getenv('CHECK_REFRESH'):
                import time
                capture.reset_mock()
                start=time.perf_counter()
                while time.perf_counter()-start < 1:
                    if not pump_one():
                        time.sleep(0.001)
                print('lock',app.locked,'refresh requests in 1s',capture.call_count)
                assert capture.call_count>1

    screenshot('panel')
    app.action('lang')
    app.action('lock')
    screenshot('panel-pt')
    app.action('customize')
    app.action('marker')
    screenshot('marker-pt')
    app.action('lang')
    screenshot('marker-en')
    app.action('lang')
    app.action('back')
    assert app.pt and app.locked
    app.action('lock')
    g.SendMessage(app.h,K.WM_CLOSE,0,0)
    assert not g.IsWindowVisible(app.h)
    for _ in range(3):
        g.SendMessage(app.h,K.WM_HOTKEY,1,0)
        assert app.active and app.hook
        worker = app.hook
        assert worker.is_alive() and worker.native_id != wl.threading.get_native_id()
        if not worker.mouse_hook:
            with patch.object(u,'SetWindowsHookExW',return_value=71) as install, patch.object(u,'UnhookWindowsHookEx') as remove, patch.object(u,'CallNextHookEx',return_value=5), patch.object(u,'GetAsyncKeyState',return_value=0) as state:
                left, right = w.DWORD(K.VK_LSHIFT), w.DWORD(K.VK_RSHIFT)
                for key in (left,left,right):
                    assert worker.keyboard(0,K.WM_KEYDOWN,c.addressof(key))==5
                assert worker.mouse_hook==71 and install.call_count==1
                state.return_value=0x8000
                worker.keyboard(0,K.WM_KEYUP,c.addressof(left))
                assert worker.mouse_hook==71
                state.return_value=0
                worker.keyboard(0,K.WM_KEYUP,c.addressof(right))
                remove.assert_called_once_with(71)
                assert not worker.mouse_hook
        check_live_refresh()
        cursor.return_value=(-1+1920,1079)
        app.update()
        rect=w.RECT()
        assert mag.MagGetWindowSource(app.child,c.byref(rect))
        print('source',rect.left,rect.top,rect.right,rect.bottom)
        for delta,want in [(60,3),(60,3.25),(-120,3)]:
            data=(c.c_int*3)(0,0,delta<<16)
            with patch.object(u,'GetAsyncKeyState',return_value=0x8000):
                assert app.mouse(0,K.WM_MOUSEWHEEL,c.addressof(data))==1
            message=w.MSG()
            assert u.PeekMessageW(c.byref(message),app.h,wl.WHEEL,wl.WHEEL,1)
            u.DispatchMessageW(c.byref(message))
            assert app.zoom==want,app.zoom
        app.action(3)
        app.update()
        assert app.side==550
        app.action(4)
        app.save()
        assert json.load(open(wl.settings))['zoom']==3
        app.toggle()
        assert not app.active and not app.hook and not app.host and not worker.is_alive()
        with patch.object(mag,'MagSetWindowSource') as capture:
            g.SendMessage(app.h,K.WM_TIMER,1,0)
            capture.assert_not_called()
    app.open()
    g.UpdateWindow(app.h)
    app.action('lenskey')
    with patch.object(wl.api,'GetKeyState',side_effect=lambda k: 0x8000 if k==17 else 0):
        app.keydown(76)
    assert app.keys[0]==(2,76) and app.reg[0]==3
    assert not app.bind(1,2,76)
    register.return_value=0
    assert not app.bind(0,1,80) and app.keys[0]==(2,76) and app.reg[0]==3
    register.return_value=1
    assert app.bind(1,0,117)
    with patch.object(app,'popup',return_value=len(app.screens)-1):
        app.action('screen')
    with patch.object(app,'popup',return_value=2):
        app.action('anchor')
    assert app.anchor==2
    l,t,r,b=app.screen['Monitor']
    for axis,target in [('x',l+40),('y',t+50)]:
        app.action(axis)
        for ch in str(target):
            app.keydown(189 if ch=='-' else ord(ch))
        app.keydown(13)
    assert app.position()==(l+40,t+50,500)
    g.SendMessage(app.h,K.WM_HOTKEY,app.reg[1],0)
    assert app.locked
    cursor.return_value=(640,420)
    g.SendMessage(app.h,K.WM_HOTKEY,app.reg[0],0)
    assert app.active
    check_live_refresh()
    fixed=g.GetWindowRect(app.host)
    assert fixed[:2]==(l+40,t+50),fixed
    for point in [(300,320),(900,480),(l+300,t+300)]:
        cursor.return_value=point
        app.update()
        assert g.GetWindowRect(app.host)==fixed
        rect=w.RECT()
        assert mag.MagGetWindowSource(app.child,c.byref(rect))
        assert rect.left<=point[0]<rect.right and rect.top<=point[1]<rect.bottom
    print('Pinned overlay:',fixed,'displays:',len(app.screens))
    app.save()
    restored=wl.Lens.__new__(wl.Lens)
    restored.load()
    assert restored.pt and restored.locked and restored.keys==app.keys
    assert restored.xy==app.xy and restored.device==app.device
    saved = app.screen
    replacement = dict(Device='SIMULATED',Monitor=(-1280,-720,0,0),Work=(-1280,-720,0,-40),Flags=1)
    with patch.object(wl,'displays',return_value=[replacement]):
        g.SendMessage(app.h,K.WM_DISPLAYCHANGE,0,0)
        assert app.screen==replacement and app.device==saved['Device']
        assert app.position()==(-1240,-670,500)
    g.SendMessage(app.h,K.WM_DISPLAYCHANGE,0,0)
    assert app.screen==saved and app.position()==(l+40,t+50,500)
    for width,height,dpi in [(1280,680,144),(800,560,96),(3840,2100,192),(720,1100,120)]:
        scale=wl.panel_scale((0,0,width,height),dpi)
        assert scale*wl.WIDTH<=width and scale*wl.HEIGHT<=height
    g.SendMessage(app.h,K.WM_HOTKEY,app.reg[1],0)
    app.update()
    assert not app.locked and g.GetWindowRect(app.host)!=fixed
    # Exercise the actual HWND and per-pixel layer, not only configuration flags.
    import lens_marker as mk
    from pathlib import Path
    app.action('customize')
    assert app.marker_on and app.marker_follow and app.marker_style==3
    cursor.return_value = (640,420)
    app.update()
    assert app.active and g.IsWindowVisible(app.marker.hwnd)
    def verify_marker(point):
        cursor.return_value=point
        app.update()
        left,top,right,bottom=g.GetWindowRect(app.marker.hwnd)
        assert right-left==bottom-top==app.marker_size
        ex=g.GetWindowLong(app.marker.hwnd,K.GWL_EXSTYLE)
        for flag in (K.WS_EX_TRANSPARENT,K.WS_EX_NOACTIVATE,K.WS_EX_LAYERED):
            assert ex & flag
        return ((left+right)//2,(top+bottom)//2)
    for screen in app.screens:
        x0,y0,x1,y1=screen['Monitor']
        for pos in [(x0,y0),((x0+x1)//2,(y0+y1)//2),(x1-1,y1-1)]:
            assert verify_marker(pos)==pos
    app.action('lock')
    for screen in app.screens:
        app.screen=screen
        app.anchor=1
        app.change()
        for source in app.screens:
            a,b,r,d=source['Monitor']
            for pt in [(a,b),((a+r)//2,(b+d)//2),(r-1,d-1)]:
                X,Y=verify_marker(pt)
                x,y,n=app.frame
                assert x+2<=X<x+2+n and y+2<=Y<y+2+n
                assert int((X-x-2)/app.zoom)+app.source_rect.left==pt[0]
                assert int((Y-y-2)/app.zoom)+app.source_rect.top==pt[1]
    app.action('center')
    assert verify_marker((0,0))==(app.frame[0]+2+app.side//2,app.frame[1]+2+app.side//2)
    app.action('marker')
    app.update()
    assert not g.IsWindowVisible(app.marker.hwnd)
    app.action('marker')
    for i in range(6):
        app.action('style'+str(i))
        app.update()
        assert g.IsWindowVisible(app.marker.hwnd)
    app.action('alpha-')
    app.action('size+')
    with patch.object(mk,'choose_color',return_value='f53f61'):
        app.action('color')
    assert (app.marker_color,app.marker_opacity,app.marker_size)==('f53f61',70,33)
    # The application icon contains an embedded PNG with transparency.
    ico=Path(wl.ROOT,'lens.ico').read_bytes()
    off=ico.index(b'\x89PNG\r\n\x1a\n')
    chosen=Path(tmp,'test.png')
    chosen.write_bytes(ico[off:ico.index(b'IEND',off)+8])
    with patch.object(mk,'choose_image',return_value=str(chosen)):
        app.action('image')
    assert app.marker_style==mk.CUSTOM
    assert min(app.marker.custom[3::4])==0 and max(app.marker.custom[3::4])>0
    chosen.unlink()
    app.action('tint')
    app.update()
    app.save()
    saved_marker=mk.Marker(tmp)
    assert saved_marker.custom==app.marker.custom
    restored.load()
    assert restored.marker_on and restored.marker_tint and not restored.marker_follow
    assert restored.marker_style==mk.CUSTOM and restored.marker_color=='f53f61'
    assert restored.marker_size==33 and restored.marker_opacity==70
    # Use an in-memory desktop so the test never reads a user's screen or clipboard.
    import lens_snip as sn
    cursor.return_value=(350,300)
    app.marker_style=1
    app.marker_size=29
    app.marker_opacity=100
    app.marker_color="ff0000"
    app.marker_follow=True
    app.marker_on=True
    app.zoom=2.75
    app.last=None
    screen=g.GetDC(0)
    try:
        with sn.surface(screen,800,700) as desktop:
            brush=g.CreateSolidBrush(0x673512)
            g.FillRect(desktop,(0,0,800,700),brush)
            g.DeleteObject(brush)
            real_show=app.snapshot.show
            def show_memory(lens,unused):
                assert not g.IsWindowVisible(lens.host)
                assert not g.IsWindowVisible(lens.marker.hwnd)
                real_show(lens,desktop,K.SRCCOPY)
            with patch.object(app.snapshot,'show',side_effect=show_memory), patch.object(os,'startfile',create=True) as launch:
                for fixed in (True,False):
                    app.locked=fixed
                    app.last=None
                    app.update()
                    x,y,n=app.frame
                    mx,my=app.marker.position
                    if fixed:
                        g.SendMessage(app.h,K.WM_HOTKEY,sn.SNIP_ID,0)
                        launch.assert_called_once_with('ms-screenclip:')
                    else:
                        key=w.DWORD(ord('S'))
                        with patch.object(u,'GetAsyncKeyState',return_value=0x8000),patch.object(u,'CallNextHookEx',return_value=73):
                            assert app.capture_key(0,K.WM_KEYDOWN,c.addressof(key))==73
                        dispatch_snip(app)
                    shot=app.snapshot
                    assert shot.hwnd and g.IsWindowVisible(shot.hwnd)
                    assert not (g.GetWindowLong(shot.hwnd,K.GWL_EXSTYLE)&K.WS_EX_LAYERED)
                    assert g.GetWindowRect(shot.hwnd)==(x,y,x+n+4,y+n+4)
                    assert g.GetPixel(shot.dc,0,0)==wl.AQUA
                    assert g.GetPixel(shot.dc,25,25)==0x673512
                    assert g.GetPixel(shot.dc,mx-x,my-y)==0xff
                    popup_dc=g.GetDC(shot.hwnd)
                    try:
                        assert g.GetPixel(popup_dc,25,25)==0x673512
                        assert g.GetPixel(popup_dc,mx-x,my-y)==0xff
                    finally:
                        g.ReleaseDC(shot.hwnd,popup_dc)
                    frame=shot.hwnd
                    if fixed:
                        g.SendMessage(app.h,sn.RESTORE,0,0)
                    else:
                        shot.deadline=0
                        g.SendMessage(app.h,K.WM_TIMER,1,0)
                    assert not g.IsWindow(frame) and shot.buffer is None
                    assert app.active and g.IsWindowVisible(app.host)
                    app.update()
                    assert g.IsWindowVisible(app.marker.hwnd)
                g.SendMessage(app.h,K.WM_TIMER,3,0)
                assert app.snapshot.hwnd and launch.call_count==2
                g.SendMessage(app.h,K.WM_HOTKEY,sn.SNIP_ID,0)
                assert not app.snapshot.hwnd
                with patch.object(u,'CallNextHookEx',return_value=21):
                    key=w.DWORD(K.VK_SNAPSHOT)
                    assert app.capture_key(0,K.WM_KEYDOWN,c.addressof(key))==21
                    dispatch_snip(app)
                    assert app.snapshot.hwnd
                    g.SendMessage(app.h,sn.RESTORE,0,0)
            with patch.object(app.snapshot,'show',side_effect=OSError('capture failed')):
                app.prepare_snip()
                assert app.active and g.IsWindowVisible(app.host) and not app.snapshot.hwnd
    finally:
        g.ReleaseDC(0,screen)
    print('Snip pixels, marker, border, shortcuts, timeout and recovery OK')

    handle=app.marker.hwnd
    app.stop()
    assert not g.IsWindow(handle) and not app.hook and not app.snip_hot
    print('Marker position, styles, visibility, custom PNG and preferences OK')

    g.DestroyWindow(app.h)
    print('OK')

