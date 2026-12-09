import sys, hashlib, base64
sys.path.insert(0, "skills/video-basic/scripts")
import parallel
from playwright.sync_api import sync_playwright
BB = r"""async ([a,b]) => { const L=async u=>{const i=new Image();i.src=u;await i.decode();const c=document.createElement('canvas');c.width=i.width;c.height=i.height;const x=c.getContext('2d');x.drawImage(i,0,0);return x.getImageData(0,0,i.width,i.height).data};
const A=await L(a),B=await L(b);const w=1920;let x0=1e9,y0=1e9,x1=-1,y1=-1,n=0;
for(let k=0;k<A.length;k+=4){if(Math.abs(A[k]-B[k])>8||Math.abs(A[k+1]-B[k+1])>8||Math.abs(A[k+2]-B[k+2])>8){n++;const p=k/4,x=p%w,y=(p/w)|0;x0=Math.min(x0,x);x1=Math.max(x1,x);y0=Math.min(y0,y);y1=Math.max(y1,y);}}
return [n,x0,y0,x1,y1];}"""
u = lambda p: "data:image/png;base64," + base64.b64encode(p).decode()
with sync_playwright() as p:
    b = parallel.launch(p)
    pg = parallel.open_page(b, "skills/video-basic/templates/overlays/index.html", 1920, 1080, 1.0, False, 18.6)
    pg.evaluate("render(0.1)"); pg.screenshot()
    for i in range(2):
        pg.evaluate("render(18.6)"); pg.screenshot(); pg.evaluate("render(1.16)"); a = pg.screenshot(type="png")
        pg.evaluate("render(0.66)"); pg.screenshot(); pg.evaluate("render(1.66)"); pg.screenshot()
        pg.evaluate("render(1.16)"); c = pg.screenshot(type="png")
        r = pg.evaluate(BB, [u(a), u(c)])
        print(i, r, flush=True)
        if r[0] and i == 0:
            pg.evaluate("render(18.6)"); pg.screenshot(); pg.evaluate("render(1.16)")
            for nm, im in (("A", a), ("C", c)):
                pg.evaluate("render(18.6)"); pg.screenshot()
                print("IMG", nm, base64.b64encode(im).decode(), flush=True)
                break
    print(pg.evaluate('''()=>{render(1.16);return [...document.querySelectorAll(".ov-ti, .ov-ti *")].map(e=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);return [e.className||e.tagName,Math.round(r.x),Math.round(r.y),Math.round(r.width),Math.round(r.height),c.opacity,c.filter,c.transform,c.clipPath].join(" | ")})}'''))
    b.close()
