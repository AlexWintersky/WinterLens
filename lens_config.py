"""Win32 display enumeration, placement and per-user settings for Winter Lens."""
import json
import math
import os
from ctypes import wintypes as w
import win32api as api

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

VERSION = "1.2.1"
DEFAULT_KEYS = ((1, 74), (1, 75))
KEYS = {n: chr(n) for n in (*range(48,58), *range(65,91))}
KEYS.update({112+i: f'F{i+1}' for i in range(24) if i != 11})
KEYS.update({96+i: f'Num {i}' for i in range(10)})
KEYS.update({32:'Space', 45:'Ins', 46:'Del', 36:'Home', 35:'End',
             33:'PgUp', 34:'PgDn', 37:'←', 38:'↑', 39:'→', 40:'↓'})
MODS = ((2,17,'Ctrl'), (1,18,'Alt'), (4,16,'Shift'))
ANCHORS = (
    ('Top left','Topo esquerdo'), ('Top center','Topo central'), ('Top right','Topo direito'),
    ('Middle left','Centro esquerdo'), ('Center','Centro'), ('Middle right','Centro direito'),
    ('Bottom left','Base esquerda'), ('Bottom center','Base central'), ('Bottom right','Base direita'),
    ('Custom X / Y','X / Y personalizado'))
WIDTH, HEIGHT = 516, 674


def valid_key(mod, key):
    # Reserve typing keys and Windows' debugger shortcut.
    return key in KEYS and 0 <= mod <= 7 and (mod & 3 or 112 <= key <= 135)


def key_text(pair):
    mod, key = pair
    return ' + '.join([label for bit, _, label in MODS if mod & bit] + [KEYS[key]])


def displays():
    found = [api.GetMonitorInfo(m[0]) for m in api.EnumDisplayMonitors()]
    return sorted(found, key=lambda m: (not (m['Flags'] & 1), m['Device']))


def placement(bounds, size, anchor, xy):
    """Position of the outer frame in desktop pixels. Allow for the 2 px frame."""
    l,t,r,b = bounds
    n = min(size, r-l-4, b-t-4)
    if anchor == 9:
        x,y = xy
    else:
        x = l + (r-l-n-4)*(anchor%3)//2
        y = t + (b-t-n-4)*(anchor//3)//2
    return clamp(x,l,r-n-4), clamp(y,t,b-n-4), n


def pinned_source(pos, bounds, n, zoom):
    l,t,r,b = bounds
    span = min(r-l,b-t,math.ceil(n/zoom))
    x = clamp(pos[0]-span//2,l,r-span)
    y = clamp(pos[1]-span//2,t,b-span)
    return w.RECT(x,y,x+span,y+span)



def panel_scale(work,dpi):
    l,t,r,b = work
    factor = dpi / 96
    return max(0.4,min(factor,(r-l-16*factor)/WIDTH,(b-t-48*factor)/HEIGHT))


class Preferences:
    pt = locked = False
    marker_on = marker_tint = False
    marker_follow = True
    marker_size = 29
    marker_color = "65eddb"
    marker_opacity = 75
    marker_style = 3
    anchor = 1
    xy = (0,0)
    origin = ()
    device = ''
    zoom, size = 3., 500

    def load_settings(self, settings):
        self.keys = list(DEFAULT_KEYS)
        try:
            with open(settings,encoding='utf-8') as f:
                raw = f.read().strip()
            if not raw.startswith('{'):
                z,n = raw.split()
                data = dict(zoom=z,size=n)
            else:
                data = json.loads(raw)
            self.zoom = clamp(round(float(data['zoom'])*4)/4,1.25,12.)
            self.size = clamp(int(data['size']),150,1500)
            self.pt = data.get('language') == 'pt-BR'
            self.locked = data.get('locked') is True
            self.anchor = clamp(int(data.get('anchor',1)),0,9)
            self.origin = tuple(map(int,data.get('origin',())))
            if len(self.origin)!=2: self.origin = ()
            self.device = str(data.get('device',''))
            x,y = data.get('xy',[2,2])
            self.xy = (int(x),int(y))
            pairs = [tuple(map(int,k)) for k in data.get('keys',DEFAULT_KEYS)]
            if len(pairs)==2 and pairs[0]!=pairs[1] and all(valid_key(*k) for k in pairs):
                self.keys = pairs
            self.marker_on = data.get('marker_on') is True
            self.marker_follow = data.get('marker_follow') is not False
            self.marker_tint = data.get('marker_tint') is True
            self.marker_size = clamp(int(data.get('marker_size',29))|1,5,97)
            self.marker_opacity = clamp(int(data.get('marker_opacity',75)),5,100)
            self.marker_style = clamp(int(data.get('marker_style',3)),0,6)
            color = str(data.get('marker_color',''))
            if len(color)==6 and all(v in '0123456789abcdefABCDEF' for v in color):
                self.marker_color = color.lower()
        except (OSError,ValueError,TypeError,OverflowError,KeyError):
            pass

    def write_settings(self,settings):
        os.makedirs(os.path.dirname(settings),exist_ok=True)
        with open(settings+'.tmp','w',encoding='utf-8') as f:
            json.dump(dict(zoom=self.zoom,size=self.size,language='pt-BR' if self.pt else 'en',
                           keys=self.keys,locked=self.locked,device=self.device,origin=self.origin,
                           xy=self.xy,anchor=self.anchor,marker_on=self.marker_on,
                           marker_follow=self.marker_follow,marker_tint=self.marker_tint,
                           marker_size=self.marker_size,marker_opacity=self.marker_opacity,
                           marker_color=self.marker_color,marker_style=self.marker_style),f)
        os.replace(settings+'.tmp',settings)
