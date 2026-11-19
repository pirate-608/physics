"""Generate the report's two ray diagrams with no text inside the artwork."""
from pathlib import Path
from math import sin, cos, tan, asin, atan2, pi, radians, degrees
import subprocess

HERE = Path(__file__).resolve().parent
BLUE, ORANGE = '#2563eb', '#d97706'
INK, GRAY, PURPLE, TEAL = '#1f2937', '#94a3b8', '#7c3aed', '#0f766e'


def add(a, b): return (a[0]+b[0], a[1]+b[1])
def sub(a, b): return (a[0]-b[0], a[1]-b[1])
def mul(v, k): return (v[0]*k, v[1]*k)
def dot(a, b): return a[0]*b[0]+a[1]*b[1]
def unit(t): return (cos(t), sin(t))
def mix(a, b, t): return add(a, mul(sub(b, a), t))


class Figure:
    def __init__(self, width, height, bounds):
        self.width, self.height = width, height
        x0, x1, y0, y1 = bounds
        self.scale = min(width/(x1-x0), height/(y1-y0))
        self.left = (width-self.scale*(x1-x0))/2
        self.top = (height-self.scale*(y1-y0))/2
        self.x0, self.y1 = x0, y1
        self.parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">', '<rect width="100%" height="100%" fill="white"/>']

    def p(self, q):
        return (self.left+(q[0]-self.x0)*self.scale,
                self.top+(self.y1-q[1])*self.scale)

    def line(self, a, b, color=INK, width=3, dash=None):
        x, y = self.p(a); xx, yy = self.p(b)
        extra = f' stroke-dasharray="{dash}"' if dash else ''
        self.parts.append(f'<line x1="{x:.3f}" y1="{y:.3f}" x2="{xx:.3f}" y2="{yy:.3f}" stroke="{color}" stroke-width="{width}"{extra}/>')

    def poly(self, pts, color=INK, fill='none', width=3):
        coords = ' '.join(f'{x:.3f},{y:.3f}' for x, y in map(self.p, pts))
        self.parts.append(f'<polygon points="{coords}" stroke="{color}" fill="{fill}" stroke-width="{width}"/>')

    def path(self, pts, color=INK, width=3):
        coords = 'M'+' L'.join(f'{x:.3f},{y:.3f}' for x, y in map(self.p, pts))
        self.parts.append(f'<path d="{coords}" fill="none" stroke="{color}" stroke-width="{width}"/>')

    def arrow(self, a, b, color=INK, width=3, head=.10):
        self.line(a, b, color, width)
        u = unit(atan2(b[1]-a[1], b[0]-a[0])); v = (-u[1], u[0])
        base = sub(b, mul(u, head))
        self.poly([b, add(base, mul(v, .42*head)), sub(base, mul(v, .42*head))], color, color, 1)

    def ray(self, a, b, color, dashed=False, arrow_at=.5, width=3.5):
        self.line(a, b, color, width, '9 6' if dashed else None)
        self.arrow(mix(a, b, arrow_at-.065), mix(a, b, arrow_at+.065), color, width)

    def circle(self, q, radius=.04, color=INK):
        x, y = self.p(q)
        self.parts.append(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="{radius*self.scale:.3f}" fill="{color}"/>')

    def arc(self, center, r, start, end, color=INK, width=2.4):
        self.path([add(center, mul(unit(radians(start+(end-start)*j/80)), r)) for j in range(81)], color, width)

    def lens(self, center, u, half_height=.45):
        v = (-u[1], u[0])
        pts = [add(center, add(mul(u, .07*cos(2*pi*j/80)), mul(v, half_height*sin(2*pi*j/80)))) for j in range(81)]
        self.poly(pts, TEAL, '#e0f2fe', 2.6)

    def save(self, stem):
        svg = '\n'.join(self.parts+['</svg>'])
        assert '<text' not in svg and '<title' not in svg
        path = HERE / f'{stem}.svg'
        path.write_text(svg, encoding='utf-8')
        return path


def prism_autocollimation():
    f = Figure(1400, 700, (-4.65, 4.65, -3.55, 1.10))
    a, b, c = (0, 0), (-1.8, -1.8*3**.5), (1.8, -1.8*3**.5)
    f.poly([a, b, c], TEAL, '#f0fdf4', 4)
    o = (0, -1.8/3**.5*2)
    for mid, angle in [(mix(a, b, .5), 150), (mix(a, c, .5), 30)]:
        u = unit(radians(angle)); v = (-u[1], u[0])
        objective = add(mid, mul(u, 1.8))
        source = add(mid, mul(u, 3.25))
        rear = add(mid, mul(u, 3.48))
        assert abs(dot(sub(b, a) if angle == 150 else sub(c, a), u)) < 1e-10
        f.poly([add(objective, mul(v, .47)), add(rear, mul(v, .47)), sub(rear, mul(v, .47)), sub(objective, mul(v, .47))], INK, '#f8fafc', 2.5)
        f.line(o, rear, GRAY, 1.8, '8 7')
        f.lens(objective, u, .46)
        for h in [-.28, .28]:
            q = add(objective, mul(v, h))
            p = add(mid, mul(v, h))
            f.ray(source, q, BLUE, arrow_at=.45)
            f.ray(q, p, BLUE, arrow_at=.38)
            f.ray(p, q, ORANGE, dashed=True, arrow_at=.30, width=2.8)
            f.ray(q, source, ORANGE, dashed=True, arrow_at=.70, width=2.8)
        f.line(add(source, mul(u, -.08)), add(source, mul(u, .08)), PURPLE, 3)
        f.line(add(source, mul(v, -.08)), add(source, mul(v, .08)), PURPLE, 3)
    f.arc(a, .42, 240, 300, TEAL, 2.5)
    f.arc(o, .56, 30, 150, PURPLE, 2.5)
    return f.save('qa_prism_autocollimation')


def grating_oblique():
    f = Figure(1400, 740, (-3.30, 3.30, -2.80, 1.09))
    # Draw two rays between the same initial and final phase planes.
    i = radians(20)
    theta = asin(sin(i)+2*546.07/3332.94)
    ui, ut = unit(i), unit(theta)
    vi, vt = (-ui[1], ui[0]), (-ut[1], ut[0])
    a, b = (0, .5), (0, -1.5)
    c = sub(a, mul(ui, 2*sin(i)))
    d = add(b, mul(ut, 2*sin(theta)))
    # The slit pair and opaque grating plane are seen in cross section.
    f.line((0, -1.85), (0, -1.57), PURPLE, 7)
    f.line((0, -1.43), (0, .43), PURPLE, 7)
    f.line((0, .57), (0, .84), PURPLE, 7)
    f.line((-1.25, .5), (1.10, .5), GRAY, 1.8, '7 7')
    for p, out_length in [(a, .75), (b, 2.45)]:
        f.ray(sub(p, mul(ui, 2.9)), p, BLUE, arrow_at=.31, width=4)
        f.ray(p, add(p, mul(ut, out_length)), ORANGE, arrow_at=.75, width=4)
    f.line(add(b, mul(vi, -.22)), add(b, mul(vi, 2.28)), BLUE, 2.2, '8 7')
    f.line(add(a, mul(vt, -2.26)), add(a, mul(vt, .22)), ORANGE, 2.2, '8 7')
    f.line(c, a, BLUE, 7)
    f.line(b, d, ORANGE, 7)
    for p in [a, b, c, d]:
        f.circle(p, .035, INK)
    f.path([add(c, mul(ui, .11)), add(c, add(mul(ui, .11), mul(vi, -.11))), add(c, mul(vi, -.11))], INK, 1.7)
    f.path([add(d, mul(ut, -.11)), add(d, add(mul(ut, -.11), mul(vt, .11))), add(d, mul(vt, .11))], INK, 1.7)
    f.arc(a, .42, 180, 200, BLUE, 2.4)
    f.arc(a, .38, 0, degrees(theta), ORANGE, 2.4)
    assert abs(dot(sub(c, b), ui)) < 1e-10
    assert abs(dot(sub(d, a), ut)) < 1e-10
    assert abs(sin(theta)-sin(i)-2*546.07/3332.94) < 1e-12
    return f.save('qa_grating_oblique')


if __name__ == '__main__':
    paths = [prism_autocollimation(), grating_oblique()]
    node = 'node'
    sharp = 'sharp'
    js = "const sharp=require(process.argv[1]); sharp(process.argv[2],{density:150}).png().toFile(process.argv[3]).catch(e=>{console.error(e);process.exitCode=1;});"
    for path in paths:
        dest = path.with_suffix('.png')
        subprocess.run([str(node), '-e', js, sharp, str(path), str(dest)], check=True, cwd=Path(__file__).resolve().parent)
        print(dest.name)
