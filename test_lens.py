import tempfile
import os
import winterlens as wl
from winterlens import g, K, u, mag, w, c
from unittest.mock import patch

for screen in [(0,0,1920,1080),(-1366,-200,0,568)]:
    l,t,r,b=screen
    for zoom in (1.25,3,4.5,12):
        for x,y in [(l,t),(l+250,t+350),(r-1,b-1)]:
            a,d,n,rect=wl.geometry(x,y,screen,500,zoom)
            assert l<=a<=x<a+n<=r and t<=d<=y<d+n<=b
            assert l<=rect.left<rect.right<=r and t<=rect.top<rect.bottom<=b
            assert abs((x-rect.left)*zoom-(x-a))<=zoom/2

with tempfile.TemporaryDirectory() as tmp, patch.object(g,'GetCursorPos',return_value=(700,550)) as cursor, patch.object(g,'Shell_NotifyIcon') as tray:
    wl.folder=tmp
    wl.settings=os.path.join(tmp,'settings.txt')
    app=wl.Lens()
    app.alert=print
    assert not g.IsWindowVisible(app.h) and tray.called
    g.SendMessage(app.h,wl.TRAY,1,K.WM_LBUTTONUP)
    g.UpdateWindow(app.h)
    assert len(app.buttons)==6
    if os.getenv("CHECK_PANEL"):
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
        Image.frombuffer('RGB',(width,height),bmp.GetBitmapBits(True),'raw','BGRX',0,1).save('panel.png')
        g.ReleaseDC(app.h,dc)
    g.SendMessage(app.h,K.WM_CLOSE,0,0)
    assert not g.IsWindowVisible(app.h)
    for _ in range(3):
        g.SendMessage(app.h,K.WM_HOTKEY,1,0)
        assert app.active and app.hook
        cursor.return_value=(-1+1920,1079)
        app.update()
        rect=w.RECT()
        assert mag.MagGetWindowSource(app.child,c.byref(rect))
        print('source',rect.left,rect.top,rect.right,rect.bottom)
        for delta,want in [(60,3),(60,3.25),(-120,3)]:
            data=(c.c_int*3)(0,0,delta<<16)
            with patch.object(u,'GetAsyncKeyState',return_value=0x8000):
                assert app.mouse(0,K.WM_MOUSEWHEEL,c.addressof(data))==1
            g.PumpWaitingMessages()
            assert app.zoom==want,app.zoom
        app.action(3)
        app.update()
        assert app.side==550
        app.action(4)
        app.save()
        assert open(wl.settings).read()=='3.0 500'
        app.toggle()
        assert not app.active and not app.hook and not app.host
    g.DestroyWindow(app.h)
    print('OK')
