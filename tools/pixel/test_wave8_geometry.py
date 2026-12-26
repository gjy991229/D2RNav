"""Exercise each isolated Wave8 edge with the real vertex math in D3D11."""

from itertools import product
from math import floor
import sys
import unittest

from tools.pixel import profiles


def edges():
    # x, y0, y1, u, v, screen width/height, clip-space projection.
    screens = ((2240, 1400), (1280, 800), (1920, 1080), (1280, 720), (1600, 900),
               (1280, 768), (1024, 768), (1920, 800), (2639, 883), (3440, 1440))
    atlases = ((68, 34/36, 1), (68, 1, 1), (34, 15/18, .9375),
               (34, 1, .9375), (68, 34/36, .9375), (34, 15/18, 1))
    for (w, h), view, (part, v, pitch), snap_x, clip, direction in product(
            screens, range(3), atlases, (False, True), (False, True), (-1, 1)):
        unit = h / 1080
        size = pitch * unit * (.5 if view else 1)
        cx = w * (.5, 1/6, 5/6)[view] + 2 * unit
        cy = h * (.5, 1/6, 1/6)[view] + (-7, 44, 35)[view] * unit
        x = cx + direction * 17 * size
        u = (68/560 if part == 68 else 34/288) if direction > 0 else 0
        anchors = [(x, cy)]
        if clip and snap_x:
            if view:
                anchors.append((x, h/6 - 4*unit))
            if v == 15/18:
                anchors.append((x - 2*unit, h * (1/6 if view else .5)))
        for edge_x, middle in anchors:
            y0, y1 = (floor(middle + sign * 9 * v * size + .5) for sign in (-1, 1))
            yield (floor(edge_x + .5) if snap_x else edge_x, y0, y1, u, v, w, h, int(clip)), True

    # A nearby moving icon can have the same edge as a control even
    # with a projection. test_center_control_alias checks final coverage.
    for clip, v in product((0, 1), (1, 34/36)):
        yield (944, 525, 541, 0, v, 1920, 1080, clip), True
        yield (784, 435, 451, 0, v, 1600, 900, clip), True
        for x, y0, y1 in ((944, 530, 546), (944, 527, 539), (944, 514, 552),
                          (962, 525, 541), (900, 525, 541)):
            yield (x, y0, y1, 0, v, 1920, 1080, clip), False
        yield (944, 525, 541, 0, .91, 1920, 1080, clip), False
        yield (944, 525, 541, .03, v, 1920, 1080, clip), False
        # The left edge alone cannot distinguish a cropped low atlas from
        # a control. A right edge can reject mismatched atlas endpoints.
        yield (944, 523, 543, 0, 15/18, 1920, 1080, clip), True
        yield (979, 523, 543, 68/560, 15/18, 1920, 1080, clip), False
        yield (979, 523, 543, 34/288, 34/36, 1920, 1080, clip), False
        yield (936, 525, 541, 0, v, 1920, 1080, 0), False
    # Away from a map anchor only the original strict heights qualify.
    for u in (0, 68/560):
        yield (820, 540, 558, u, 1, 1920, 1080, 1), True
        yield (820, 540, 559, u, 1, 1920, 1080, 1), False


def fixed_icons():
    # Client-relative centres measured in the four WaveProbe captures.
    for w, h, x, y in ((1280, 800, 1067.5, 157.5), (1920, 1080, 1601.5, 215.5),
                       (1280, 720, 1068.5, 142.5), (1280, 768, 1067.5, 152.5)):
        for clip, sign in product((0, 1), (-1, 1)):
            yield (x+sign*8.5, y-4.5, y+4.5, 0 if sign < 0 else 68/560, 1, w, h, clip), True
    for (w, h), east, clip, sign in product(
            ((960, 720), (1024, 768), (1366, 768), (1536, 864), (1600, 900),
             (1920, 800), (2639, 883), (3440, 1440), (5120, 1440), (3840, 2160)),
            (False, True), (0, 1), (-1, 1)):
        x = w*(5 if east else 1)/6 + 2*h/1080 + sign*8.5
        for offset in (-4, 35 if east else 44):
            y = (180+offset)*h/1080
            for edge in (x, floor(x+.5)):
                yield (edge, y-4.5, y+4.5, 0 if sign < 0 else 68/560, 1, w, h, clip), True


@unittest.skipUnless(sys.platform == "win32", "Requires D3D11 or WARP")
class Wave8Geometry(unittest.TestCase):
    def test_single_vertical_edges(self):
        self.check_edges(list(edges()))

    def test_fixed_pixel_icons(self):
        self.check_edges(list(fixed_icons()))

    def test_independent_center(self):
        cases = []
        for (w, h, iw, ih), v, clip, sign, motion in product(
                ((1280, 720, 26, 14), (1366, 768, 26, 14), (1600, 900, 34, 18),
                 (1680, 1050, 34, 18), (1231, 811, 25, 13), (2513, 915, 34, 18),
                 (3440, 1440, 51, 27), (3977, 1765, 68, 36)),
                (1, 34/36, 15/18), (0, 1), (-1, 1), (-2, -1, -.25, 0, .25, 1, 2)):
            x = round(w/2 + 2*h/1080) + motion + sign*iw/2
            y = round(533*h/1080) + motion
            u = 34/288 if v == 15/18 else 68/560
            for height in (ih, ih*v):
                cases.append(((x, y-height/2, y+height/2, 0 if sign < 0 else u,
                               v, w, h, clip), True))
        self.check_edges(cases)

    def test_center_projection(self):
        """Use production map coordinates and tile intervals measured on the wall."""
        from tools.display import d3dcompile, render

        cases = []
        for (w, h, iw, ih, tile), v, edge, motion in product(
                ((1280, 720, 26, 14, 12), (1366, 768, 26, 14, 12),
                 (1280, 720, 25, 13, 12), (1366, 768, 25.5, 13.5, 12),
                 (1366, 768, 25.501, 13.5, 12), (1600, 900, 32.3, 17.1, 15.2),
                 (1600, 900, 34, 18, 16), (1680, 1050, 34, 18, 16),
                 (2513, 915, 34, 18, 16), (3440, 1440, 51, 27, 24),
                 (1920, 1080, 31.875, 16.875, 16),
                 (1600, 900, 31.875*5/6, 16.875*5/6, 16*5/6)),
                (1, 34/36, 15/18), (0, 1), (-2, -1, -.25, 0, .25, 1, 2)):
            x, y = round(w/2 + 2*h/1080), round(533*h/1080)
            for height in (ih, ih*v):
                cases.append((w, h, iw, height, x, y, motion, v, edge, tile/16, 0, 0))
        data = ",".join("float4(%s)" % ",".join(map(str, row[i:i+4]))
                        for row in cases for i in (0, 4, 8))
        src = profiles.read(profiles.UI / "overlay.hlsl")
        projection = (src[src.index("float scale=screen.y"):src.index("bool haveField=p3HasField")]
                      + src[src.index("pitch=lerp"):src.index("mapPixelsPerUnit=original")])
        shader = """
        static const float4 samples[] = {""" + data + """};
        float4 main(float4 pos:SV_Position):SV_Target{
            uint k=uint(pos.x)+640u*uint(pos.y);
            if(k>=""" + str(len(cases)) + """u)return 0;
            float4 a=samples[3*k],b=samples[3*k+1],c=samples[3*k+2];
            float2 screen=a.xy;
            float4 box=float4((b.xy+b.z)/screen,a.zw/screen);
            bool corner=false,low=b.w<.94,roundedEdge=c.x>0.;
            uint w=low?288:560,h=low?18:36;
            float4 frame=float4(0,0,low?34./288.:68./560.,b.w);
            float2 target=float2(300.,-180.);
            float4 position=float4(b.xy+target*c.y,0,1);
        """ + projection + """
            return float4(abs(mapPx-target)*c.y<.05,!mini,1);
        }
        """
        image = render.render_rgb(d3dcompile.compile_resolve(shader), "edge", "boss", 640, 480)
        for k, row in enumerate(cases):
            self.assertEqual(image.getpixel((k % 640, k // 640)), (255, 255, 255), row)

    def test_rounded_center_edges(self):
        # Both axes snap to pixels. One or both sides may coincide with
        # integer subdivisions of the viewport. Exercise adjacent widths
        # as well so a size-specific workaround cannot pass the suite.
        cases = []
        widths = sorted(set(range(1428, 2549, 14)) | set(range(1440, 2549, 18)))
        for w, scale, (u, v), side in product(
                widths, (1, 2), ((34/288, 1), (68/560, 34/36)), (-1, 1)):
            x = floor((w/2 + 2 + side*17*.9375)*scale + .5)
            y0, y1 = (floor((533 + s*9*v*.9375)*scale + .5) for s in (-1, 1))
            cases.append(((x, y0, y1, u if side > 0 else 0, v, w*scale, 1080*scale, 1), True))
        self.check_edges(cases)

    def test_center_control_alias(self):
        """Single-edge and double-edge candidates on non-unit textures."""
        for dual in (False, True):
            with self.subTest(dual=dual):
                self.check_center_control(dual)

    def check_center_control(self, dual):
        from tools.display import d3dcompile, render

        prefix = "#define DUAL_TEXTURE_UI 1\n" if dual else ""
        shader = prefix + profiles.read(profiles.UI / "restore.hlsli") + """
        float4 main(float4 pos:SV_Position):SV_Target{
            // Simulate the 1920x1080 viewport near the control only.
            bool both=pos.y>=240.;
            float2 image=float2(1920,1080);
            float2 p=pos.xy+float2(640,both?173:413);
            float2 screen=p/image;
            float weight=both?1.:1.-p.x/976.;
            float2 extent=both?float2(68./560.,34./36.):float2(.5,1.);
            float2 uv=both?screen*extent:float2((1.-weight)*extent.x,(p.y-525.)/16.);
            float4 box=float4(944./1920.,533./1080.,-3.,16./1080.);
            float x=both?lerp(944.,976.,screen.x):944.;
            float4 frame=weight*float4(x/1920.,box.w,extent.y,-1.);
            if(!both && p.x>=976.)discard;
            return float4(nativeUV(float4(uv,screen),box,frame),1,1);
        }
        """
        image = render.render_rgb(d3dcompile.compile_resolve(shader), "edge", "boss",
                                  640, 480, background="flat")
        for y0, u, v in ((112, .5, 1), (352, 68/560, 34/36)):
            for y in range(y0-1, y0+17):
                for x in range(303, 337):
                    r, g, b = image.getpixel((x, y))
                    self.assertEqual(b == 255, 304 <= x < 336 and y0 <= y < y0+16, (x, y))
                    if b == 255:
                        self.assertAlmostEqual(r, 255*u*(x-303.5)/32, delta=1)
                        self.assertAlmostEqual(g, 255*v*(y-y0+.5)/16, delta=1)

    def test_native_control_coverage(self):
        """A snapped 17 x 9 control must keep the left/top pixel only at ties."""
        from tools.display import d3dcompile, render

        # Four disjoint bands simulate moving the left, right, both or
        # neither edge independently. The last uses a full-quad expansion.
        shader = profiles.read(profiles.UI / "restore.hlsli") + """
        float4 main(float4 pos:SV_Position):SV_Target{
            float2 image=float2(640,480);
            uint k=(uint)pos.y/120;
            float2 mid=float2(300,60+120*k);
            float2 span=float2(17,9);
            float2 lo=mid-span*.5, hi=mid+span*.5;
            float2 pixel=pos.xy;
            float uMax=68./560.;
            float2 uv=pixel/image*float2(uMax,1.);
            float4 box=float4(lo.x/image.x,mid.y/image.y,-3.,span.y/image.y);
            float4 frame=float4(lerp(lo.x,hi.x,pixel.x/image.x)/image.x,box.w,1.,-1.);
            if(k<2){
                bool left=k==0;
                float moved=left?lo.x:hi.x;
                float weight=left?1.-pixel.x/hi.x:(pixel.x-lo.x)/(image.x-lo.x);
                frame=weight*float4(moved/image.x,box.w,1.,-1.);
                if(!left)box=float4(lo/image,0,0);
                uv=float2(left?1.-weight:lerp(.03,uMax,weight),(pixel.y-lo.y)/span.y);
            }else if(k==3){
                box=float4(mid/image,span/image);
                frame=float4(0,0,uMax,1.);
            }
            float2 restored=nativeUV(float4(uv,pixel/image),box,frame);
            // On a mixed triangle the stationary edge is raster-clipped.
            if((k==0 && pixel.x>=hi.x)||(k==1 && pixel.x<lo.x))discard;
            if(k==1 && pixel.x==lo.x && (pixel.y<lo.y||pixel.y>=hi.y))discard;
            return float4(restored,1,1);
        }
        """
        image = render.render_rgb(d3dcompile.compile_resolve(shader), "edge", "boss",
                                  640, 480, background="flat")
        for band in range(4):
            top = 55 + 120*band
            for y in range(top-1, top+10):
                for x in range(290, 309):
                    r, g, b = image.getpixel((x, y))
                    self.assertEqual(b == 255, 291 <= x < 308 and top <= y < top+9, (band, x, y))
                    if b == 255:
                        u0, u1 = (.03 if band == 1 else 0), (1 if band == 0 else 68/560)
                        self.assertAlmostEqual(r, 255*(u0+(x-291)*(u1-u0)/17), delta=1)
                        self.assertAlmostEqual(g, 255*(y-top)/9, delta=1)

    def check_edges(self, cases):
        from tools.display import d3dcompile, render

        data = ",".join("float4(%s)" % ",".join(map(str, row[i:i+4]))
                        for row, _ in cases for i in (0, 4))
        # Simulate a wave containing just the two vertices of one edge.
        # Run the bottom vertex so its V must pass the production UV
        # check. Only the top endpoint (V=0) is implicit in this wave.
        code = profiles.read(profiles.UI / "geometry.hlsl")
        code = code.replace("cbuffer Projection:register(b0){float4 rows[4];}", "static float4 rows[4];")
        source = """
        static float top;
        #define main vertex
        uint WaveGetLaneCount(){return 8u;}
        #define WaveActiveAnyTrue(x) (x)
        #define WaveActiveAllTrue(x) (x)
        #define WaveActiveMin(v) float4((v).x,top,(v).z,0.)
        #define WaveActiveMax(v) (v)
        #define WaveActiveBitOr(v) ((v)|((v)>>2))
        """ + code + """
        #undef main
        static const float4 xyuv[] = {""" + data + """};
        float4 main(float4 pos:SV_Position):SV_Target{
            uint k=uint(pos.x)+640u*uint(pos.y);
            if(k>=""" + str(len(cases)) + """u)return 0;
            float4 a=xyuv[2*k],b=xyuv[2*k+1];
            bool clip=b.w!=0;
            rows[0]=float4(clip?1.:2./b.y,0,0,0);
            rows[1]=float4(0,clip?1.:2./b.z,0,0);
            rows[2]=float4(0,0,1,0);
            rows[3]=float4(clip?0.:-1.,clip?0.:-1.,0,1);
            top=a.y/b.z;
            float4 p,plane,box,frame;
            vertex(float3(clip?a.xz*2./b.yz-1.:a.xz,0),float2(a.w,b.x),p,plane,box,frame);
            return float4(box.z<0.&&frame.w<0.,0,0,1);
        }
        """
        image = render.render_rgb(d3dcompile.compile_resolve(source), "edge", "boss", 640, 480)
        for k, (row, expected) in enumerate(cases):
            self.assertEqual(image.getpixel((k % 640, k // 640))[0], 255 if expected else 0, row)
