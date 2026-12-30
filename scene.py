"""Сборка сцены: узлы геометрии, шейдеры, свет, тени фонарика, дождь, пыль, постобработка."""
import math
import random
from panda3d.core import (NodePath, Shader, Vec3, Vec4, Mat4, LMatrix4f, PTA_LVecBase4f, LVecBase4f, Texture,
                          GraphicsOutput, FrameBufferProperties, WindowProperties, GraphicsPipe, PerspectiveLens,
                          BitMask32, Camera, TransparencyAttrib, GeomVertexData, GeomVertexFormat, GeomVertexWriter,
                          Geom, GeomPoints, GeomTriangles, GeomNode, ColorBlendAttrib, DepthWriteAttrib, CullFaceAttrib,
                          RenderState, ShaderAttrib, ColorWriteAttrib, AntialiasAttrib, PandaNode, Filename)
from direct.filter.FilterManager import FilterManager
import shaders as SH
import house as HS
from meshbuilder import MeshBuilder

SHADOW_BIT = BitMask32.bit(2)
MAIN_BIT = BitMask32.bit(0)


def mk_shader(v, f):
    return Shader.make(Shader.SL_GLSL, v, f)


class Scene:
    def __init__(self, base, house, quality):
        self.base = base
        self.h = house
        self.q = quality
        self.root = base.render.attachNewNode('world')
        self.shader = mk_shader(SH.SCENE_VERT, SH.SCENE_FRAG)
        self.root.setShader(self.shader)
        self.root.setAttrib(CullFaceAttrib.make(CullFaceAttrib.MCullClockwise) if False else CullFaceAttrib.make_default())
        self.static = {}
        for key, mb in house.cells.items():
            if mb.empty():
                continue
            np = mb.build(key)
            np.reparentTo(self.root)
            self.static[key] = np
            if key == 'glass':
                np.setTransparency(TransparencyAttrib.M_alpha)
                np.setDepthWrite(False)
                np.hide(SHADOW_BIT)
                np.setBin('transparent', 10)
            np.setTwoSided(True)
        self.plights = PTA_LVecBase4f.empty_array(6)
        self.pcols = PTA_LVecBase4f.empty_array(6)
        self.pbmin = PTA_LVecBase4f.empty_array(6)
        self.pbmax = PTA_LVecBase4f.empty_array(6)
        self.wlights = PTA_LVecBase4f.empty_array(3)
        for i in range(6):
            self.plights[i] = LVecBase4f(0, 0, 0, 0)
            self.pcols[i] = LVecBase4f(0, 0, 0, 0)
            self.pbmin[i] = LVecBase4f(0, 0, 0, 0)
            self.pbmax[i] = LVecBase4f(0, 0, 0, 0)
        for i in range(3):
            self.wlights[i] = LVecBase4f(0, 0, 0, 0)
        r = self.root
        r.setShaderInput('plights', self.plights)
        r.setShaderInput('pcols', self.pcols)
        r.setShaderInput('pbmin', self.pbmin)
        r.setShaderInput('pbmax', self.pbmax)
        r.setShaderInput('wlights', self.wlights)
        r.setShaderInput('flash', 0.0)
        r.setShaderInput('time', 0.0)
        r.setShaderInput('camPos', Vec3(0, 0, 0))
        r.setShaderInput('fl_pos', Vec4(0, 0, 0, 1))
        r.setShaderInput('fl_dir', Vec4(0, 1, 0, 0.8))
        r.setShaderInput('fl_par', Vec4(1, 0.93, 0, 0))
        r.setShaderInput('fogp', Vec4(0.008, 0.01, 0.016, 0.03))
        r.setShaderInput('wetp', Vec4(0.5, 0, 0, 0))
        r.setShaderInput('wind', Vec4(1, 0, 0, 0))
        r.setShaderInput('quality', Vec4(1024, 4, 6, 1))
        r.setShaderInput('shadowMat', LMatrix4f.identMat())
        self.apply_quality(quality)
        self._init_shadow()
        self._init_rain()
        self._init_dust()
        base.setBackgroundColor(0.004, 0.005, 0.01)

    # ---------- качество ----------
    def apply_quality(self, q):
        self.q = q
        res = {0: 0, 1: 512, 2: 1024, 3: 2048}[q.get('shadows', 2)]
        self.shadow_res = res
        pcf = 1 if q.get('shadows', 2) >= 2 else 0
        oct = {0: 2, 1: 3, 2: 4, 3: 5}[q.get('textures', 2)]
        npl = {0: 2, 1: 3, 2: 4, 3: 6}[q.get('lighting', 2)]
        self.root.setShaderInput('quality', Vec4(res if res else 1, oct, npl, pcf))
        self.shadow_on = res > 0
        if hasattr(self, 'sbuf'):
            self._resize_shadow()
        if hasattr(self, 'rain_np'):
            pass

    # ---------- тени фонарика ----------
    def _init_shadow(self):
        self.shadow_tex = Texture('shadow')
        self.shadow_tex.setFormat(Texture.F_depth_component)
        self.shadow_tex.setMinfilter(Texture.FT_nearest)
        self.shadow_tex.setMagfilter(Texture.FT_nearest)
        self.shadow_tex.setWrapU(Texture.WM_clamp)
        self.shadow_tex.setWrapV(Texture.WM_clamp)
        self.sbuf = None
        self._make_shadow_buffer(max(self.shadow_res, 512))
        self.lens = PerspectiveLens()
        self.lens.setFov(62)
        self.lens.setNearFar(0.08, 30)
        self.lcam_np = self.base.render.attachNewNode(Camera('lightcam'))
        self.lcam_np.node().setLens(self.lens)
        self.lcam_np.node().setCameraMask(SHADOW_BIT)
        self.lcam_np.node().setInitialState(RenderState.make(
            ShaderAttrib.make(mk_shader(SH.SHADOW_VERT, SH.SHADOW_FRAG)), ColorWriteAttrib.make(ColorWriteAttrib.C_off)))
        self.lcam_np.node().setScene(self.root)
        self.sdr = self.sbuf.makeDisplayRegion()
        self.sdr.setCamera(self.lcam_np)
        self.root.setShaderInput('shadowTex', self.shadow_tex)
        self.base.cam.node().setCameraMask(MAIN_BIT)
        self.root.show(MAIN_BIT | SHADOW_BIT)
        self.sdr.setActive(self.shadow_on)

    def _make_shadow_buffer(self, size):
        fb = FrameBufferProperties()
        fb.setDepthBits(24)
        fb.setRgbColor(False)
        fb.setAlphaBits(0)
        wp = WindowProperties.size(size, size)
        flags = GraphicsPipe.BFRefuseWindow
        self.sbuf = self.base.graphicsEngine.makeOutput(self.base.pipe, 'shadowbuf', -5, fb, wp, flags,
                                                         self.base.win.getGsg(), self.base.win)
        if self.sbuf is None:
            raise RuntimeError('shadow buffer failed')
        self.sbuf.addRenderTexture(self.shadow_tex, GraphicsOutput.RTMBindOrCopy, GraphicsOutput.RTPDepth)
        self.sbuf.setClearColorActive(False)
        self.sbuf.setClearDepthActive(True)
        self.sbuf.setSort(-5)

    def _resize_shadow(self):
        size = max(self.shadow_res, 512)
        if self.sbuf and self.sbuf.getXSize() != size:
            old = self.sbuf
            self.base.graphicsEngine.removeWindow(old)
            self._make_shadow_buffer(size)
            self.sdr = self.sbuf.makeDisplayRegion()
            self.sdr.setCamera(self.lcam_np)
        self.sdr.setActive(self.shadow_on)

    def update_shadow(self, pos, dir_np):
        self.lcam_np.setPos(pos)
        self.lcam_np.setHpr(dir_np)
        if not self.shadow_on:
            return
        m = self.base.render.getMat(self.lcam_np)
        proj = self.lens.getProjectionMat()
        bias = LMatrix4f(0.5, 0, 0, 0, 0, 0.5, 0, 0, 0, 0, 0.5, 0, 0.5, 0.5, 0.5, 1)
        self.root.setShaderInput('shadowMat', m * proj * bias)

    # ---------- дождь ----------
    def _init_rain(self):
        n = 2600
        rnd = random.Random(5)
        fmt = GeomVertexFormat.get_v3c4()
        vd = GeomVertexData('rain', fmt, Geom.UH_static)
        vd.setNumRows(n * 2)
        vw = GeomVertexWriter(vd, 'vertex')
        cw = GeomVertexWriter(vd, 'color')
        prim = GeomLinesCls()
        for i in range(n):
            x, y, z = rnd.uniform(0, 28), rnd.uniform(0, 28), rnd.uniform(0, 26)
            r, g = rnd.random(), rnd.random()
            vw.addData3(x, y, z); cw.addData4(r, g, 0, 1)
            vw.addData3(x, y, z); cw.addData4(r, g, 0, 1)
            prim.addVertices(2 * i, 2 * i + 1)
        geom = Geom(vd)
        geom.addPrimitive(prim)
        node = GeomNode('rain')
        node.addGeom(geom)
        self.rain_np = self.base.render.attachNewNode(node)
        # w-координата передаётся через p3d_Vertex.w: перепишем геометрию с 4 компонентами
        self.rain_np.removeNode()
        fmt4 = GeomVertexFormat.get_v3c4()
        # используем текстурные координаты вместо w: проще — второй вершине сместим флаг в цвет.b
        vd = GeomVertexData('rain', fmt4, Geom.UH_static)
        vd.setNumRows(n * 2)
        vw = GeomVertexWriter(vd, 'vertex')
        cw = GeomVertexWriter(vd, 'color')
        prim = GeomLinesCls()
        rnd = random.Random(5)
        for i in range(n):
            x, y, z = rnd.uniform(0, 28), rnd.uniform(0, 28), rnd.uniform(0, 26)
            r, g = rnd.random(), rnd.random()
            vw.addData3(x, y, z); cw.addData4(r, g, 0, 1)
            vw.addData3(x, y, z); cw.addData4(r, g, 1, 1)
            prim.addVertices(2 * i, 2 * i + 1)
        geom = Geom(vd)
        geom.addPrimitive(prim)
        node = GeomNode('rain')
        node.addGeom(geom)
        node.setBounds(__import__('panda3d.core', fromlist=['OmniBoundingVolume']).OmniBoundingVolume())
        node.setFinal(True)
        self.rain_np = self.base.render.attachNewNode(node)
        rv = SH.RAIN_VERT.replace('p3d_Vertex.w', 'p3d_Color.b').replace('in vec4 p3d_Vertex;   // xyz: локальная позиция в коробке, w: 0 верх/1 низ капли', 'in vec4 p3d_Vertex;')
        self.rain_np.setShader(mk_shader(rv, SH.RAIN_FRAG))
        self.rain_np.setTransparency(TransparencyAttrib.M_alpha)
        self.rain_np.setDepthWrite(False)
        self.rain_np.setLightOff()
        self.rain_np.hide(SHADOW_BIT)
        self.rain_np.setBin('fixed', 40)
        self.rain_np.setShaderInput('rainp', Vec4(1, 0.3, 0.1, 0))
        self.rain_np.setShaderInput('flash', 0.0)
        self.rain_np.setShaderInput('time', 0.0)
        self.rain_np.setShaderInput('camPos', Vec3(0, 0, 0))

    # ---------- пыль ----------
    def _init_dust(self):
        n = 260
        rnd = random.Random(9)
        fmt = GeomVertexFormat.get_v3c4()
        vd = GeomVertexData('dust', fmt, Geom.UH_static)
        vd.setNumRows(n)
        vw = GeomVertexWriter(vd, 'vertex')
        cw = GeomVertexWriter(vd, 'color')
        prim = GeomPoints(Geom.UH_static)
        for i in range(n):
            vw.addData3(rnd.uniform(-4, 4), rnd.uniform(-4, 4), rnd.uniform(-1.5, 1.5))
            cw.addData4(rnd.random(), 0, 0, 1)
            prim.addVertex(i)
        geom = Geom(vd)
        geom.addPrimitive(prim)
        node = GeomNode('dust')
        node.addGeom(geom)
        node.setBounds(__import__('panda3d.core', fromlist=['OmniBoundingVolume']).OmniBoundingVolume())
        node.setFinal(True)
        self.dust_np = self.base.render.attachNewNode(node)
        self.dust_np.setShader(mk_shader(SH.DUST_VERT, SH.DUST_FRAG))
        self.dust_np.setTransparency(TransparencyAttrib.M_alpha)
        self.dust_np.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.M_add, ColorBlendAttrib.O_incoming_alpha, ColorBlendAttrib.O_one))
        self.dust_np.setDepthWrite(False)
        self.dust_np.setLightOff()
        self.dust_np.hide(SHADOW_BIT)
        self.dust_np.setBin('fixed', 41)
        self.dust_np.setRenderModeThickness(1)
        self.dust_np.setShaderInput('time', 0.0)
        self.dust_np.setShaderInput('camPos', Vec3(0, 0, 0))
        self.dust_np.setShaderInput('fl_pos', Vec4(0, 0, 0, 1))
        self.dust_np.setShaderInput('fl_dir', Vec4(0, 1, 0, .8))
        self.dust_np.setShaderInput('fl_par', Vec4(1, .93, 0, 0))
        from panda3d.core import ShaderAttrib
        self.dust_np.setAttrib(ShaderAttrib.make(mk_shader(SH.DUST_VERT, SH.DUST_FRAG)).setFlag(ShaderAttrib.F_shader_point_size, True) if False else self.dust_np.getAttrib(ShaderAttrib))
        sa = self.dust_np.getAttrib(ShaderAttrib)
        self.dust_np.setAttrib(sa.setFlag(ShaderAttrib.F_shader_point_size, True))

    # ---------- постобработка ----------
    def init_post(self):
        self.post_on = False
        self.fm = FilterManager(self.base.win, self.base.cam)
        self.scene_tex = Texture()
        self.bloom_a = Texture()
        self.bloom_b = Texture()
        quad = self.fm.renderSceneInto(colortex=self.scene_tex)
        q1 = self.fm.renderQuadInto(colortex=self.bloom_a, div=4)
        q2 = self.fm.renderQuadInto(colortex=self.bloom_b, div=4)
        for tex in (self.scene_tex, self.bloom_a, self.bloom_b):
            tex.setWrapU(Texture.WM_clamp); tex.setWrapV(Texture.WM_clamp)
            tex.setMinfilter(Texture.FT_linear); tex.setMagfilter(Texture.FT_linear)
        sh_blur = mk_shader(SH.POST_VERT, SH.BLUR_FRAG)
        q1.setShader(sh_blur)
        q1.setShaderInput('src', self.scene_tex)
        q1.setShaderInput('dir', Vec3(1.0 / self.base.win.getXSize() * 4, 0, 0))
        q1.setShaderInput('thresh', 0.62)
        q2.setShader(sh_blur)
        q2.setShaderInput('src', self.bloom_a)
        q2.setShaderInput('dir', Vec3(0, 1.0 / self.base.win.getYSize() * 4, 0))
        q2.setShaderInput('thresh', 0.0)
        quad.setShader(mk_shader(SH.POST_VERT, SH.POST_FRAG))
        quad.setShaderInput('scene', self.scene_tex)
        quad.setShaderInput('bloom', self.bloom_b)
        quad.setShaderInput('time', 0.0)
        quad.setShaderInput('pp', Vec4(0, 1, 1, 1))
        quad.setShaderInput('pp2', Vec4(0, 1, 0.5, 0))
        quad.setShaderInput('texel', Vec3(1.0 / self.base.win.getXSize(), 1.0 / self.base.win.getYSize(), 0))
        self.post_quad = quad
        self.post_q1, self.post_q2 = q1, q2
        self.post_on = True

    def set_post(self, lvl):
        self.post_level = lvl

    def post_params(self, fear, bloom, aa, grain, hit, fade, vig):
        if not getattr(self, 'post_on', False):
            return
        t = globalClockTime()
        self.post_quad.setShaderInput('time', t)
        self.post_quad.setShaderInput('pp', Vec4(fear, 1.0 if bloom else 0.0, 1.0 if aa else 0.0, grain))
        self.post_quad.setShaderInput('pp2', Vec4(hit, fade, vig, 0))

    def per_frame(self, t, cam_pos):
        self.root.setShaderInput('time', t)
        self.root.setShaderInput('camPos', cam_pos)
        self.rain_np.setShaderInput('time', t)
        self.rain_np.setShaderInput('camPos', cam_pos)
        self.dust_np.setShaderInput('time', t)
        self.dust_np.setShaderInput('camPos', cam_pos)


def GeomLinesCls():
    from panda3d.core import GeomLines
    return GeomLines(Geom.UH_static)


def globalClockTime():
    from panda3d.core import ClockObject
    return ClockObject.getGlobalClock().getFrameTime()
