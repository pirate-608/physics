"""Draw exact optical geometry as SVG; leave the experiment report untouched."""
from pathlib import Path
from math import sin, cos, tan, asin, atan2, pi, hypot, degrees, radians
from html import escape
import json

OUT = Path(__file__).resolve().parent
BLUE = '#2563eb'
ORANGE = '#ea580c'
GREEN = '#15803d'
TEAL = '#0f766e'
PURPLE = '#7c3aed'
INK = '#17212b'
GRAY = '#64748b'
LIGHT = '#cbd5e1'
D = 3332.94
LAM = 546.07


class Drawing:
    def __init__(self, width, height, title):
        self.width, self.height = width, height
        self.parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
                      '<rect width="100%" height="100%" fill="white"/>',
                      '<g font-family="Microsoft YaHei, Noto Sans CJK SC, sans-serif" fill="' + INK + '">']
        self.text(55, 60, title, size=34, weight='bold')

    def line(self, a, b, color=INK, width=2.5, dash=None, opacity=1):
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ''
        self.parts.append(f'<line x1="{a[0]:.3f}" y1="{a[1]:.3f}" x2="{b[0]:.3f}" y2="{b[1]:.3f}" stroke="{color}" stroke-width="{width}" opacity="{opacity}"{dash_attr}/>')

    def poly(self, points, fill='none', stroke=INK, width=2.5, opacity=1):
        pts = ' '.join(f'{x:.3f},{y:.3f}' for x, y in points)
        self.parts.append(f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}" stroke-width="{width}" opacity="{opacity}"/>')

    def path(self, points, color=INK, width=2.5, dash=None, opacity=1):
        s = 'M' + ' L'.join(f'{x:.3f},{y:.3f}' for x, y in points)
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ''
        self.parts.append(f'<path d="{s}" fill="none" stroke="{color}" stroke-width="{width}" opacity="{opacity}"{dash_attr}/>')

    def ellipse(self, x, y, rx, ry, fill='white', stroke=TEAL, width=2):
        self.parts.append(f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{fill}" stroke="{stroke}" stroke-width="{width}"/>')

    def circle(self, x, y, r=5, color=INK):
        self.parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>')

    def text(self, x, y, s, size=24, color=INK, anchor='start', weight='normal', rotate=None):
        rot = f' transform="rotate({rotate} {x} {y})"' if rotate is not None else ''
        self.parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" font-weight="{weight}"{rot}>{escape(s)}</text>')

    def arrow(self, a, b, color=INK, width=2.5, head=13):
        self.line(a, b, color, width)
        ang = atan2(b[1]-a[1], b[0]-a[0])
        p1 = (b[0]-head*cos(ang)+0.43*head*sin(ang), b[1]-head*sin(ang)-0.43*head*cos(ang))
        p2 = (b[0]-head*cos(ang)-0.43*head*sin(ang), b[1]-head*sin(ang)+0.43*head*cos(ang))
        self.poly([b, p1, p2], fill=color, stroke=color, width=1)

    def save(self, name):
        p = OUT / f'{name}.svg'
        p.write_text('\n'.join(self.parts + ['</g>', '</svg>']), encoding='utf-8')
        return p


class Map:
    """Equal scale in x and y: angles are drawn without distortion."""
    def __init__(self, x, y, width, height, xmin, xmax, ymin, ymax):
        self.scale = min(width/(xmax-xmin), height/(ymax-ymin))
        self.left = x + (width-self.scale*(xmax-xmin))/2
        self.top = y + (height-self.scale*(ymax-ymin))/2
        self.xmin, self.ymax = xmin, ymax

    def __call__(self, p):
        return (self.left + (p[0]-self.xmin)*self.scale,
                self.top + (self.ymax-p[1])*self.scale)


def add(a, b): return (a[0]+b[0], a[1]+b[1])
def sub(a, b): return (a[0]-b[0], a[1]-b[1])
def mul(v, k): return (v[0]*k, v[1]*k)
def dot(a, b): return a[0]*b[0]+a[1]*b[1]
def unit(angle): return (cos(angle), sin(angle))
def mix(a, b, t): return add(a, mul(sub(b, a), t))


def ray(draw, m, a, b, color, dash=None, arrow_at=.55, width=3):
    draw.line(m(a), m(b), color, width, dash)
    if arrow_at is not None:
        draw.arrow(m(mix(a, b, arrow_at-.08)), m(mix(a, b, arrow_at+.08)), color, width, 12)


def arc(draw, m, center, radius, start, end, color=GRAY, width=2):
    pts = [m(add(center, mul(unit(radians(start+(end-start)*j/60)), radius))) for j in range(61)]
    draw.path(pts, color, width)


def lens(draw, m, center=(0, 0), direction=(1, 0), height=2.7):
    # A lens icon aligned perpendicular to its optical axis.
    v = (-direction[1], direction[0])
    pts = []
    for j in range(81):
        a = 2*pi*j/80
        pts.append(m(add(center, add(mul(direction, .12*cos(a)), mul(v, height/2*sin(a))))))
    draw.poly(pts, fill='#e0f2fe', stroke=TEAL, width=2)


def autocollimation():
    dr = Drawing(1600, 980, '自准直测顶角：先找到面的法线，再测两条法线的夹角')
    dr.text(55, 105, '蓝色：发出光；橙色虚线：返回光。重合光路用两种线型表示。', size=23, color=GRAY)
    dr.line((1000, 135), (1000, 890), LIGHT, 1.5)
    for row, tilt in enumerate([0, radians(6)]):
        top = 165 + row*365
        dr.text(55, top, '(a) 光轴沿法线：反射像与叉丝重合' if row == 0 else '(b) 光学面稍偏转：反射像与叉丝错开', size=26, weight='bold')
        m = Map(60, top+25, 920, 300, -3.8, 4.8, -1.6, 1.6)
        f = (-3, 0)
        dr.line(m((-3.6, 0)), m((4.6, 0)), GRAY, 1.5, '7 6')
        dr.line(m((-3, -1.25)), m((-3, 1.25)), LIGHT, 1.5, '5 5')
        lens(dr, m, height=2.8)
        t = (-sin(tilt), cos(tilt))
        dr.line(m(add((4, 0), mul(t, -1.4))), m(add((4, 0), mul(t, 1.4))), INK, 6)
        for h in [-.48, .48]:
            p = (4-tan(tilt)*h, h)
            q = (0, h-p[0]*tan(2*tilt))
            target = (-3, -3*tan(2*tilt))
            ray(dr, m, f, (0, h), BLUE, arrow_at=.45)
            ray(dr, m, (0, h), p, BLUE, arrow_at=.35)
            ray(dr, m, p, q, ORANGE, dash='7 5', arrow_at=.30)
            ray(dr, m, q, target, ORANGE, dash='7 5', arrow_at=.70)
        fp = m(f)
        dr.line((fp[0]-9, fp[1]), (fp[0]+9, fp[1]), PURPLE, 3)
        dr.line((fp[0], fp[1]-9), (fp[0], fp[1]+9), PURPLE, 3)
        dr.text(*m((-3, 1.4)), '照亮的叉丝 F', size=22, anchor='middle')
        dr.text(*m((0, 1.5)), '望远镜物镜', size=22, anchor='middle')
        dr.text(*m((4, 1.5)), '光学面', size=22, anchor='middle')
        if row == 0:
            dr.text(*m((2, -.25)), '平行光往返同一路径', size=22, anchor='middle')
            dr.text(*m((-3, -.40)), 'F′ = F', size=22, color=PURPLE, anchor='middle')
        else:
            target = (-3, -3*tan(2*tilt))
            dr.circle(*m(target), 6, ORANGE)
            dr.text(*m((-2.7, -.86)), '反射像 F′', size=22, color=ORANGE)
            dr.text(520, top+350, '返回光改变方向，聚焦位置移动', size=22, anchor='middle')

    dr.text(1050, 165, '(c) 望远镜先后对准两个面', size=26, weight='bold')
    m = Map(1035, 205, 510, 585, -3.7, 3.7, -4.5, 4)
    a, b, c = (0, 0), (-1.8, -1.8*3**.5), (1.8, -1.8*3**.5)
    dr.poly([m(a), m(b), m(c)], fill='#ecfdf5', stroke=TEAL, width=3)
    o = (0, -2.4/3**.5)
    # The normals meet inside the prism; their outward directions subtend 120 deg.
    midleft, midright = mix(a, b, .5), mix(a, c, .5)
    o = (0, midleft[1]-.9/3**.5)
    for mid, ang, label in [(midleft, 150, '位置 1'), (midright, 30, '位置 2')]:
        n = unit(radians(ang)); v = (-n[1], n[0])
        dr.line(m(o), m(mid), GRAY, 1.8, '5 5')
        ray(dr, m, mid, add(mid, mul(n, 1.2)), BLUE, arrow_at=.70)
        inner, outer = add(mid, mul(n, 1.35)), add(mid, mul(n, 2.45))
        dr.poly([m(add(inner, mul(v, .18))), m(add(outer, mul(v, .18))), m(add(outer, mul(v, -.18))), m(add(inner, mul(v, -.18)))], fill='#f1f5f9', stroke=INK, width=2)
        p = add(mid, mul(n, 1.8))
        dr.text(*m(add(p, (0, .50))), label, size=23, anchor='middle')
        dr.text(*m(add(mid, mul(n, .8))), 'n₁' if ang == 150 else 'n₂', size=23, color=BLUE, anchor='middle')
    arc(dr, m, a, .48, 240, 300, TEAL)
    dr.text(*m((0, -.83)), 'A = 60°', size=23, color=TEAL, anchor='middle')
    arc(dr, m, o, .66, 30, 150, PURPLE)
    dr.text(*m((0, o[1]+.70)), 'β = 120°', size=23, color=PURPLE, anchor='middle')
    dr.text(*m((0, .30)), '顶点 A', size=23, anchor='middle')
    dr.text(1300, 810, 'A + β = 180°', size=30, anchor='middle', weight='bold')
    dr.text(1300, 855, 'A = 180° − β', size=30, anchor='middle', color=PURPLE)
    dr.text(55, 940, '自准直利用望远镜内部照明；两个望远镜图标表示同一台望远镜的两个先后位置。', size=24)
    return dr.save('01_autocollimation')


def tilted_lines():
    dr = Drawing(1600, 640, '谱线倾斜：先看零级狭缝像，再检查光栅姿态')
    dr.text(55, 104, '将各级视场并列示意；实际需转动望远镜分别观察。叉丝已调成竖直。', size=23, color=GRAY)
    for col, mode in enumerate(['normal', 'slit', 'grating']):
        cx = 290 + col*510; cy = 340
        for j, xx in enumerate([-145, 0, 145]):
            cc = cx+xx
            dr.ellipse(cc, cy, 67, 70, fill='#f8fafc', stroke=LIGHT)
            dr.line((cc, cy-62), (cc, cy+62), GRAY, 1.5, '5 5')
            dr.line((cc-59, cy), (cc+59, cy), GRAY, 1.5, '5 5')
            shift = 0 if mode == 'normal' else (18 if mode == 'slit' or xx else 0)
            dr.line((cc-shift, cy-52), (cc+shift, cy+52), GREEN, 6)
            dr.text(cc, cy+110, ['−级', '零级', '+级'][j], size=21, anchor='middle')
        title = ['方向正常', '零级也斜', '零级竖直、两侧倾斜'][col]
        dr.text(cx, 168, title, size=27, anchor='middle', weight='bold')
        dr.text(cx, 548, ['狭缝像与竖叉丝平行', '先转动狭缝，调正狭缝像', '再检查刻线方向、载物台姿态'][col], size=24, anchor='middle')
    dr.text(55, 610, '仪器主轴、狭缝及光栅刻线应按实验要求调至竖直；实际倾斜形态也会受具体失调方式影响。', size=23)
    return dr.save('02_line_alignment')


def slit_width():
    dr = Drawing(1600, 1050, '狭缝宽度如何变成谱线像的宽度')
    dr.text(55, 104, '画狭缝宽度的截面；蓝、橙两束来自狭缝两边，波长相同。只追踪一个衍射级次。', size=23, color=GRAY)
    theta0 = asin(LAM/D)
    u0 = unit(theta0); v0 = (-u0[1], u0[0])
    gc = (3, 0); tc = add(gc, mul(u0, 3.7)); fc = add(tc, mul(u0, 2.3))
    for row, half_width in enumerate([.28, .065]):
        y = 180 + row*395
        dr.text(55, y, '(a) 狭缝较宽：两边的像相距较远，谱线宽' if row == 0 else '(b) 狭缝较窄：两边的像靠近，谱线细，但通光量减小', size=26, weight='bold')
        m = Map(60, y+35, 1465, 340, -3.7, 10.4, -1.45, 2.3)
        dr.line(m((-3, -1.1)), m((-3, -half_width)), INK, 7)
        dr.line(m((-3, half_width)), m((-3, 1.1)), INK, 7)
        lens(dr, m, (0, 0), height=2.3)
        dr.line(m((3, -1.15)), m((3, 1.15)), PURPLE, 5)
        lens(dr, m, tc, u0, height=2.3)
        dr.line(m(add(fc, mul(v0, -.7))), m(add(fc, mul(v0, .7))), LIGHT, 2, '5 5')
        images = []
        for ys, color in [(-half_width, BLUE), (half_width, ORANGE)]:
            source = (-3, ys)
            incidence = atan2(-ys, 3)
            theta = asin(sin(incidence)+LAM/D)
            u = unit(theta)
            target = add(fc, mul(v0, 2.3*tan(theta-theta0)))
            images.append(target)
            dr.circle(*m(source), 5, color)
            for h in [-.38, .38]:
                q0 = (0, h)
                p = (3, h+3*tan(incidence))
                distance = dot(sub(tc, p), u0)/dot(u, u0)
                q1 = add(p, mul(u, distance))
                alpha = 1 if row == 0 else .66
                dr.path([m(source), m(q0), m(p), m(q1), m(target)], color, 2.6, opacity=alpha)
                ray(dr, m, q0, p, color, arrow_at=.60, width=2.5)
                ray(dr, m, q1, target, color, arrow_at=.50, width=2.5)
        dr.line(m(images[0]), m(images[1]), GREEN, 12 if row == 0 else 6)
        for p, label in [((-3, 1.4), '狭缝'), ((0, 1.4), '平行光管物镜'), ((3, 1.4), '光栅'), (add(tc, (0, 1.4)), '望远镜物镜'), (add(fc, (.45, .45)), '谱线像')]:
            dr.text(*m(p), label, size=23, anchor='middle')
        dr.text(*m((1.3, -.96)), '不同狭缝位置 → 不同出射方向', size=23, anchor='middle')
    dr.text(55, 1010, '狭缝较宽时，许多位置的像叠成宽谱线；适当缩窄狭缝能减轻双线重叠。尺寸按示意设置。', size=23)
    return dr.save('03_slit_width')


def grating_overview(dr, m, incidence, xcaption, ycaption):
    dr.line(m((0, -1.5)), m((0, 1.5)), PURPLE, 6)
    dr.line(m((-3.2, 0)), m((4.5, 0)), GRAY, 1.7, '7 6')
    dr.text(*m((4.25, -.20)), '法线', size=22, anchor='middle', color=GRAY)
    ray(dr, m, mul(unit(incidence), -3), (0, 0), TEAL, arrow_at=.55, width=3.5)
    vals = []
    for k, color, length in [(2, BLUE, 3.9), (0, GRAY, 3.8), (-2, ORANGE, 3.9)]:
        theta = asin(sin(incidence)+k*LAM/D)
        vals.append(theta)
        ray(dr, m, (0, 0), mul(unit(theta), length), color, arrow_at=.72, width=3.5)
        p = mul(unit(theta), length)
        offset = .28 if k == 2 else (-.27 if k == -2 else .16)
        dr.text(*m(add(p, (0, offset))), f'{k:+d}级  {degrees(theta):.2f}°' if k else f'零级  {degrees(theta):.2f}°', size=21, color=color, anchor='middle')
    dr.text(*m((-2, .5)), f'入射角 i = {degrees(incidence):.0f}°', size=22, anchor='middle')
    dr.text(*m((0, 1.8)), '透射光栅', size=23, anchor='middle', color=PURPLE)
    gp = degrees(vals[0]-incidence); gm = degrees(incidence-vals[2])
    dr.text(xcaption, ycaption, f'相对零级的角距：+2级 {gp:.2f}°；−2级 {gm:.2f}°', size=24, anchor='middle')


def oblique_grating():
    dr = Drawing(1600, 1280, '斜入射：入射光已带有相位差，出射光程差必须减去它')
    dr.text(55, 104, '上图使用你的光栅常数 d = 3332.94 nm、绿光 λ = 546.07 nm；角度以同一法线为基准。', size=23, color=GRAY)
    dr.text(55, 165, '(a) 垂直入射：正、负同级对称', size=26, weight='bold')
    dr.text(825, 165, '(b) 斜入射：相对零级的角距也不同', size=26, weight='bold')
    m1 = Map(55, 180, 720, 340, -3.3, 4.8, -1.6, 2.1)
    m2 = Map(825, 180, 720, 340, -3.3, 4.8, -1.6, 2.1)
    grating_overview(dr, m1, 0, 415, 565)
    grating_overview(dr, m2, radians(10), 1185, 565)
    dr.line((55, 610), (1545, 610), LIGHT, 1.5)
    dr.text(55, 670, '(c) 相邻两缝的光程差：把两条路放在同一对波面之间比较', size=26, weight='bold')
    m = Map(85, 700, 850, 450, -3.3, 3.3, -2.4, 2.4)
    i = radians(20)
    theta = asin(sin(i)+2*LAM/D)
    ui, ut = unit(i), unit(theta)
    vi, vt = (-ui[1], ui[0]), (-ut[1], ut[0])
    a, b = (0, 1), (0, -1)
    c = sub(a, mul(ui, 2*sin(i)))
    e = add(b, mul(ut, 2*sin(theta)))
    dr.line(m((0, -1.35)), m((0, 1.35)), PURPLE, 5)
    for p in [a, b]:
        ray(dr, m, sub(p, mul(ui, 3)), p, BLUE, arrow_at=.32)
        ray(dr, m, p, add(p, mul(ut, 1.9 if p == a else 2.5)), ORANGE, arrow_at=.70)
    dr.line(m(add(b, mul(vi, -.2))), m(add(b, mul(vi, 2.35))), BLUE, 2, '6 5')
    dr.line(m(add(a, mul(vt, -2.35))), m(add(a, mul(vt, .2))), ORANGE, 2, '6 5')
    dr.line(m(c), m(a), BLUE, 7)
    dr.line(m(b), m(e), ORANGE, 7)
    # Right-angle marks make CA=d sin(i) and BD=d sin(theta) explicit.
    dr.path([m(add(c, mul(ui, .13))), m(add(c, add(mul(ui, .13), mul(vi, -.13)))), m(add(c, mul(vi, -.13)))], GRAY, 1.7)
    dr.path([m(add(e, mul(ut, -.13))), m(add(e, add(mul(ut, -.13), mul(vt, .13)))), m(add(e, mul(vt, .13)))], GRAY, 1.7)
    arc(dr, m, b, .48, 90, 110, BLUE, 1.8)
    dr.text(*m((-.24, -.38)), 'i', size=23, color=BLUE)
    arc(dr, m, a, .53, -90, degrees(theta)-90, ORANGE, 1.8)
    dr.text(*m((.35, .39)), 'θ', size=23, color=ORANGE)
    for p, label, offset in [(a, 'A', (.15, .17)), (b, 'B', (-.22, -.2)), (c, 'C', (-.18, .18)), (e, 'D', (.15, -.22))]:
        dr.circle(*m(p), 4.5, INK)
        dr.text(*m(add(p, offset)), label, size=24, weight='bold')
    dr.text(*m((.14, -.08)), 'd', size=26, color=PURPLE)
    dr.text(*m((-1.0, 1.4)), '入射波面', size=22, color=BLUE, anchor='middle')
    dr.text(*m((1.25, -.90)), '出射波面', size=22, color=ORANGE, anchor='middle')
    dr.text(985, 715, f'下图另取 i = 20°，θ = {degrees(theta):.2f}°', size=23, color=GRAY)
    dr.text(985, 765, 'C 与 B 在同一入射波面', size=25, color=BLUE)
    dr.text(985, 810, 'A 与 D 在同一出射波面', size=25, color=ORANGE)
    dr.text(985, 890, 'A 路：入射多走 CA = d sin i', size=25, color=BLUE)
    dr.text(985, 940, 'B 路：出射多走 BD = d sin θ', size=25, color=ORANGE)
    dr.text(985, 1020, 'B 路 − A 路：', size=27, weight='bold')
    dr.text(985, 1070, 'δ = d(sin θ − sin i)', size=30, weight='bold')
    dr.text(985, 1120, '明纹要求 δ = kλ', size=27)
    dr.text(55, 1215, '斜入射使两缝在入射时已“不同步”；光栅方程同时计入入射段与出射段。', size=25)
    # Verify the two rays compared really start and end on equal-phase planes.
    assert abs(dot(sub(c, b), ui)) < 1e-10
    assert abs(dot(sub(e, a), ut)) < 1e-10
    assert abs(sin(theta)-sin(i)-2*LAM/D) < 1e-12
    return dr.save('04_oblique_grating')


def resolving_power():
    dr = Drawing(1600, 820, '分辨双线：峰要分开，单个峰还要足够窄')
    dr.text(55, 104, '按理想均匀照明光栅计算强度。两图都取二级、钠黄双线；只改变被照亮的刻线数 N。', size=23, color=GRAY)
    wavelengths = [589.0, 589.6]
    theta0 = asin(2*589.3/D)
    gap = (asin(2*589.6/D)-asin(2*589.0/D))*180/pi*60
    for col, n in enumerate([300, 800]):
        xx, yy, ww, hh = 110+col*770, 260, 600, 340
        dr.text(xx+ww/2, 175, f'N = {n}，R = 2N = {2*n}', size=29, weight='bold', anchor='middle')
        dr.text(xx+ww/2, 220, '峰宽，两线重叠' if col == 0 else '峰窄，两线可分', size=26, anchor='middle', color=ORANGE if col == 0 else GREEN)
        def p(x, intensity): return (xx+(x+4)/8*ww, yy+hh-intensity/2*hh)
        dr.arrow(p(-4, 0), p(4.3, 0), INK, 2)
        dr.arrow(p(-4, 0), p(-4, 2.15), INK, 2)
        for tick in [-4, -2, 0, 2, 4]:
            dr.line(p(tick, 0), p(tick, -.035), INK, 2)
            dr.text(*p(tick, -.19), f'{tick}', size=21, anchor='middle')
        dr.text(xx+ww/2, yy+hh+70, '相对平均方向的角度（角分）', size=23, anchor='middle')
        dr.text(xx-40, yy+hh/2, '相对强度', size=23, anchor='middle', rotate=-90)
        xs = [-4+8*j/1000 for j in range(1001)]
        ys = []
        for lam in wavelengths:
            row = []
            for x in xs:
                t = theta0 + radians(x/60)
                beta = pi*D*sin(t)/lam
                denominator = sin(beta)
                amp = 1 if abs(denominator) < 1e-12 else sin(n*beta)/(n*denominator)
                row.append(amp*amp)
            ys.append(row)
        for row, color in zip(ys, [BLUE, ORANGE]):
            dr.path([p(x, value) for x, value in zip(xs, row)], color, 2.5)
        dr.path([p(x, ys[0][j]+ys[1][j]) for j, x in enumerate(xs)], INK, 4)
    dr.text(55, 745, f'蓝、橙：两条线各自的强度；黑色：实际叠加强度。二级峰间距约 {gap:.2f}′。', size=24)
    dr.text(55, 792, '增加 N 可使主峰变窄；提高级次 k 可增强分辨能力；实际谱线还会受到狭缝宽度与成像质量影响。', size=23)
    return dr.save('05_resolving_power')


if __name__ == '__main__':
    outputs = [autocollimation(), tilted_lines(), slit_width(), oblique_grating(), resolving_power()]
    summary = {
        'files': [p.name for p in outputs],
        'apex_deg': 60,
        'outward_normals_deg': 120,
        'green_oblique_incidence_deg': 10,
        'green_plus_two_deg': degrees(asin(sin(radians(10))+2*LAM/D)),
        'green_minus_two_deg': degrees(asin(sin(radians(10))-2*LAM/D)),
        'sodium_two_order_gap_arcmin': degrees(asin(2*589.6/D)-asin(2*589.0/D))*60,
        'checks': 'Equal-scale geometry; wavefront endpoints and grating equation verified.',
    }
    (OUT / 'geometry_checks.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=True))
