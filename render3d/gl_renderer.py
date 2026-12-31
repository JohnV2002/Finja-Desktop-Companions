"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  render3d.gl_renderer
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Offscreen-OpenGL-Renderer: skinnt Finja auf der GPU und liefert ein QImage mit Alpha.

  New in v0.10.0:
    - Durchsichtige Props (Material mit alphaMode "BLEND", z. B. Seifenblasen).
    - Berechnete Shape Keys der Wangen (render3d.cheeks) duerfen auch negativ wirken.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Offscreen-OpenGL-Renderer: skinnt Finja auf der GPU und liefert ein QImage mit Alpha.

Laeuft im GUI-Thread (eigener QOpenGLContext + QOffscreenSurface), damit der VPet
das Bild wie ein Sprite-Frame in sein QLabel setzen kann.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import ctypes

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QOffscreenSurface, QOpenGLContext, QSurfaceFormat

from exceptions import DependencyUnavailableError, Render3DError
from render3d import cheeks

try:
    import OpenGL
    OpenGL.ERROR_CHECKING = True
    from OpenGL import GL
except ImportError as cause:  # pragma: no cover - abhaengig von der Installation
    GL = None
    _GL_IMPORT_ERROR = cause
else:
    _GL_IMPORT_ERROR = None

# Gelenk-Matrizen liegen in einem Uniform-Buffer: 256 x mat4 = 16 KB, das garantiert jede OpenGL-3.3-Karte
# (GL_MAX_UNIFORM_BLOCK_SIZE >= 16384). Ein einfaches uniform-Array war auf 64 begrenzt -- ab dem 65. Bone
# (Finger!) las der Shader Muell und die Hand wurde zu Stacheln bis zum Boden.
MAX_JOINTS = 256
EYE_FILL = (0.95, 0.93, 0.93)   # Augenweiss-Ton: fuellt die Augenoeffnung, wo das Augenweiss im Profil nicht hinreicht
# Meshy-Atlanten haben keinen Abstand zwischen den UV-Inseln: grobe Mip-Stufen mischen an den Naehten
# Nachbarfarben ein (blaue/graue Linien auf den Beinen). Die Inseln im Modell sind deshalb ein paar Texel
# eingerueckt; das reicht bis zur ersten Mip-Stufe. Die passende Texturgroesse waehlt die App ohnehin.
TEXTURE_MAX_LOD = 1.0

_VERTEX = """
#version 330 core
layout(location = 0) in vec3 a_pos;
layout(location = 1) in vec3 a_nrm;
layout(location = 2) in vec2 a_uv0;
layout(location = 3) in vec2 a_uv1;
layout(location = 4) in vec4 a_joints;
layout(location = 5) in vec4 a_weights;
layout(std140, row_major) uniform Joints { mat4 u_joints[%d]; };
uniform mat4 u_model;
uniform mat4 u_viewproj;
out vec3 v_nrm;
out vec2 v_uv0;
out vec2 v_uv1;
void main() {
    mat4 skin = a_weights.x * u_joints[int(a_joints.x)] + a_weights.y * u_joints[int(a_joints.y)]
              + a_weights.z * u_joints[int(a_joints.z)] + a_weights.w * u_joints[int(a_joints.w)];
    float total = a_weights.x + a_weights.y + a_weights.z + a_weights.w;
    if (total < 0.001) skin = mat4(1.0);
    mat4 world = u_model * skin;
    v_nrm = mat3(world) * a_nrm;
    v_uv0 = a_uv0;
    v_uv1 = a_uv1;
    gl_Position = u_viewproj * world * vec4(a_pos, 1.0);
}
""" % MAX_JOINTS

_FRAGMENT = """
#version 330 core
in vec3 v_nrm;
in vec2 v_uv0;
in vec2 v_uv1;
uniform sampler2D u_tex;
uniform int u_has_tex;
uniform int u_tex_coord;
uniform vec4 u_color;
uniform int u_mask;
uniform float u_cutoff;
uniform vec3 u_light;
uniform vec3 u_fill;
uniform int u_hard;
uniform int u_blend;
out vec4 frag;
void main() {
    vec4 c = u_color;
    if (u_has_tex == 1) c *= texture(u_tex, u_tex_coord == 1 ? v_uv1 : v_uv0);
    float alpha = 1.0;
    if (u_mask != 0) {
        // Weiche Maskenkante: Alpha-to-Coverage verteilt sie auf die MSAA-Samples.
        // u_mask 2 = invertiert: nur die freigestellte Oeffnung (Augen) behalten.
        float edge = (c.a - u_cutoff) / max(fwidth(c.a), 1e-4);
        alpha = clamp((u_mask == 2 ? -edge : edge) + 0.5, 0.0, 1.0);
        if (alpha <= 0.0) discard;
        if (u_hard == 1) {                 // Alpha-Durchgang: wo die Maske deckt, Alpha 1
            if (alpha < 0.5) discard;
            frag = vec4(0.0, 0.0, 0.0, 1.0);
            return;
        }
        if (u_mask == 2) c.rgb = u_fill;   // Augenoeffnung erst deckend fuellen (Augenweiss malt darueber)
    }
    if (u_blend == 2) {                    // durchsichtig ohne Licht (Seifenblase), vormultipliziert
        frag = vec4(c.rgb * c.a, c.a);
        return;
    }
    vec3 n = normalize(v_nrm);
    if (!gl_FrontFacing) n = -n;
    float diffuse = max(dot(n, u_light), 0.0);
    float rim = pow(1.0 - max(n.z, 0.0), 3.0) * 0.12;
    vec3 rgb = c.rgb * (0.66 + 0.40 * diffuse) + rim;
    if (u_blend == 1) alpha = c.a;         // durchsichtig mit Licht
    frag = vec4(min(rgb, vec3(1.0)) * (u_blend == 1 ? alpha : 1.0), alpha);
}
"""


def _ortho(left, right, bottom, top, near, far):
    m = np.eye(4)
    m[0, 0] = 2 / (right - left)
    m[1, 1] = 2 / (top - bottom)
    m[2, 2] = -2 / (far - near)
    m[0, 3] = -(right + left) / (right - left)
    m[1, 3] = -(top + bottom) / (top - bottom)
    m[2, 3] = -(far + near) / (far - near)
    return m


class _GpuPrimitive:
    def __init__(self, vao, buffers, count, material, layer=None, source=None):
        self.vao, self.buffers, self.count, self.material = vao, buffers, count, material
        self.layer = layer  # None oder ("mark"/"under"/"over", Stencil-Wert des Auges)
        self.source = source  # Primitive aus dem Modell (fuer Shape Keys); buffers[0/1] = Positionen/Normalen

    def sort_key(self):
        if self.layer is None:
            return (0, 0, 0)
        return (1, self.layer[1], ("mark", "under", "over").index(self.layer[0]))


class GlRenderer:
    """Besitzt Kontext, FBOs, Shader, Meshes und Texturen. Alles wird in close() freigegeben."""

    def __init__(self, model, max_texture=2048, samples=4, eye_layers=None, draw_model=True):
        """eye_layers = (Gesichts-Material mit Augenoeffnung, Augenweiss, Iris), pro Auge (Vorzeichen
        von x) getrennt. Die sichtbare Augenoeffnung wird im Stencil markiert (Haare davor verdecken
        sie), danach werden Augenweiss und Iris ohne Tiefentest genau in diese Oeffnung gemalt -- wie
        ein Anime-Augen-Aufkleber. So schneiden weder die Woelbung des Augenweiss noch die Wand der
        Augenhoehle die Iris an, wenn das Auge zur Seite rollt.

        Shape Keys (z. B. Blink) werden auf der CPU eingerechnet und nur dann neu hochgeladen,
        wenn sich ein Gewicht aendert -- und nur der Bereich der Vertices, die sich bewegen.

        Props (render3d.props3d) kommen mit add_prop() dazu und werden pro Bild mit eigener Matrix je Teil
        gezeichnet. draw_model=False: nur Props (Shop-Bilder)."""
        if GL is None:
            raise DependencyUnavailableError("PyOpenGL fehlt; das 3D-Modell kann nicht gezeichnet werden.",
                                             module="render3d.gl", cause=_GL_IMPORT_ERROR)
        self.model = model
        self.samples = samples
        self.size = (0, 0)
        self._fbo = self._msaa_fbo = None
        self._rb = []
        fmt = QSurfaceFormat()
        fmt.setVersion(3, 3)
        fmt.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
        fmt.setDepthBufferSize(24)
        fmt.setStencilBufferSize(8)
        fmt.setAlphaBufferSize(8)
        self.context = QOpenGLContext()
        self.context.setFormat(fmt)
        if not self.context.create():
            raise Render3DError("OpenGL-3.3-Kontext konnte nicht erstellt werden.")
        self.surface = QOffscreenSurface()
        self.surface.setFormat(self.context.format())
        self.surface.create()
        if not self.surface.isValid() or not self.context.makeCurrent(self.surface):
            raise Render3DError("OpenGL-Offscreen-Flaeche ist nicht verfuegbar.")
        try:
            self._program = self._build_program()
            joint_count = len(model.skin_joints)
            if joint_count > MAX_JOINTS:
                raise Render3DError(f"Modell hat {joint_count} Bones, der Renderer kann {MAX_JOINTS}.")
            GL.glUniformBlockBinding(self._program, GL.glGetUniformBlockIndex(self._program, "Joints"), 0)
            self._joint_ubo = GL.glGenBuffers(1)
            GL.glBindBuffer(GL.GL_UNIFORM_BUFFER, self._joint_ubo)
            GL.glBufferData(GL.GL_UNIFORM_BUFFER, MAX_JOINTS * 64, None, GL.GL_DYNAMIC_DRAW)
            GL.glBindBuffer(GL.GL_UNIFORM_BUFFER, 0)
            self._max_texture = max_texture
            self._props = {}               # Handle -> {"model", "parts": [[_GpuPrimitive]], "textures"}
            self._next_prop = 1
            if draw_model:
                used = sorted({mat.texture for mat in model.materials if mat.texture >= 0})
                self._textures = {index: self._upload_texture(*model.images[index], max_texture) for index in used}
                self._prims = self._upload_meshes(eye_layers or (None, None, None))
            else:
                self._textures, self._prims = {}, []
            self._prims.sort(key=_GpuPrimitive.sort_key)
            self._morphed = {}  # id(Primitive) -> (Primitive, [GPU-Kopien], zuletzt hochgeladene Gewichte)
            for gpu in self._prims:
                if gpu.source is not None and gpu.source.morph is not None:
                    entry = self._morphed.setdefault(id(gpu.source), (gpu.source, [], [None]))
                    entry[1].append(gpu)
            self._u = {name: GL.glGetUniformLocation(self._program, name) for name in (
                "u_model", "u_viewproj", "u_tex", "u_has_tex", "u_tex_coord",
                "u_color", "u_mask", "u_cutoff", "u_light", "u_fill", "u_hard", "u_blend")}
        except GL.GLError as cause:
            raise Render3DError("OpenGL-Ressourcen konnten nicht angelegt werden.", cause=cause) from cause
        finally:
            self.context.doneCurrent()

    # -- Aufbau --
    def _build_program(self):
        def compile_shader(src, kind):
            shader = GL.glCreateShader(kind)
            GL.glShaderSource(shader, src)
            GL.glCompileShader(shader)
            if not GL.glGetShaderiv(shader, GL.GL_COMPILE_STATUS):
                log = GL.glGetShaderInfoLog(shader).decode(errors="replace")
                raise Render3DError("Shader konnte nicht kompiliert werden.", shader_log=log[:400])
            return shader
        vs = compile_shader(_VERTEX, GL.GL_VERTEX_SHADER)
        fs = compile_shader(_FRAGMENT, GL.GL_FRAGMENT_SHADER)
        program = GL.glCreateProgram()
        GL.glAttachShader(program, vs)
        GL.glAttachShader(program, fs)
        GL.glLinkProgram(program)
        GL.glDeleteShader(vs)
        GL.glDeleteShader(fs)
        if not GL.glGetProgramiv(program, GL.GL_LINK_STATUS):
            log = GL.glGetProgramInfoLog(program).decode(errors="replace")
            raise Render3DError("Shader-Programm konnte nicht gelinkt werden.", shader_log=log[:400])
        return program

    def _upload_texture(self, mime, data, max_texture):
        image = QImage.fromData(data)
        if image.isNull():
            raise Render3DError("Eine Modelltextur konnte nicht dekodiert werden.", mime=mime)
        if max(image.width(), image.height()) > max_texture:
            image = image.scaled(max_texture, max_texture, Qt.AspectRatioMode.KeepAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation)
        image = image.convertToFormat(QImage.Format.Format_RGBA8888)
        pixels = np.frombuffer(image.constBits(), np.uint8, image.sizeInBytes()).reshape(image.height(), image.bytesPerLine())
        pixels = np.ascontiguousarray(pixels[:, :image.width() * 4])
        tex = GL.glGenTextures(1)
        GL.glBindTexture(GL.GL_TEXTURE_2D, tex)
        GL.glPixelStorei(GL.GL_UNPACK_ALIGNMENT, 1)
        GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA8, image.width(), image.height(), 0,
                        GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, pixels)
        GL.glGenerateMipmap(GL.GL_TEXTURE_2D)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR_MIPMAP_LINEAR)
        GL.glTexParameterf(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAX_LOD, TEXTURE_MAX_LOD)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, GL.GL_REPEAT)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, GL.GL_REPEAT)
        return tex

    def _upload_meshes(self, eye_layers):
        names = {index: mat.name for index, mat in enumerate(self.model.materials)}
        prims = []
        for node in self.model.nodes:
            if node.mesh < 0:
                continue
            for prim in self.model.meshes[node.mesh]:
                name = names.get(prim.material)
                kinds = dict(zip(eye_layers, ("mark", "under", "over")))
                kind = kinds.get(name) if name is not None else None
                if kind in (None, "mark"):
                    prims.append(self._upload(prim, prim.indices, None))
                if kind is None:
                    continue
                tris = prim.indices.reshape(-1, 3)
                left = prim.positions[tris].mean(axis=1)[:, 0] > 0  # Ruhepose: +x = Finjas linke Seite
                for stencil, chosen in ((1, left), (2, ~left)):
                    if chosen.any():
                        prims.append(self._upload(prim, tris[chosen].ravel(), (kind, stencil)))
        return prims

    def _upload(self, prim, indices, layer):
        vao = GL.glGenVertexArrays(1)
        GL.glBindVertexArray(vao)
        buffers = []
        for location, data in enumerate((prim.positions, prim.normals, prim.uv0, prim.uv1,
                                         prim.joints, prim.weights)):
            arr = np.ascontiguousarray(data, np.float32)
            vbo = GL.glGenBuffers(1)
            GL.glBindBuffer(GL.GL_ARRAY_BUFFER, vbo)
            usage = GL.GL_DYNAMIC_DRAW if prim.morph is not None and location < 2 else GL.GL_STATIC_DRAW
            GL.glBufferData(GL.GL_ARRAY_BUFFER, arr.nbytes, arr, usage)
            GL.glEnableVertexAttribArray(location)
            GL.glVertexAttribPointer(location, arr.shape[1], GL.GL_FLOAT, GL.GL_FALSE, 0, ctypes.c_void_p(0))
            buffers.append(vbo)
        ebo = GL.glGenBuffers(1)
        idx = np.ascontiguousarray(indices, np.uint32)
        GL.glBindBuffer(GL.GL_ELEMENT_ARRAY_BUFFER, ebo)
        GL.glBufferData(GL.GL_ELEMENT_ARRAY_BUFFER, idx.nbytes, idx, GL.GL_STATIC_DRAW)
        buffers.append(ebo)
        GL.glBindVertexArray(0)
        return _GpuPrimitive(vao, buffers, len(idx), prim.material, layer, prim)

    def add_prop(self, prop):
        """Prop (PropModel) hochladen; liefert ein Handle fuer render(props=...) und remove_prop."""
        if not self.context.makeCurrent(self.surface):
            raise Render3DError("OpenGL-Kontext konnte nicht aktiviert werden.")
        try:
            model = prop.model
            used = sorted({mat.texture for mat in model.materials if mat.texture >= 0})
            textures = {index: self._upload_texture(*model.images[index], self._max_texture) for index in used}
            parts = [[self._upload(p, p.indices, None) for p in model.meshes[model.nodes[part.node].mesh]]
                     for part in prop.parts]
        except GL.GLError as cause:
            raise Render3DError("Prop konnte nicht hochgeladen werden.", cause=cause) from cause
        finally:
            self.context.doneCurrent()
        handle = self._next_prop
        self._next_prop += 1
        self._props[handle] = {"model": model, "parts": parts, "textures": textures,
                               "blended": any(mat.alpha_blend for mat in model.materials)}
        return handle

    def remove_prop(self, handle):
        entry = self._props.pop(handle, None)
        if entry is None or not self.context.makeCurrent(self.surface):
            return
        try:
            self._free_prop(entry)
        except GL.GLError as cause:
            raise Render3DError("Prop konnte nicht freigegeben werden.", cause=cause) from cause
        finally:
            self.context.doneCurrent()

    @staticmethod
    def _free_prop(entry):
        for gpus in entry["parts"]:
            for gpu in gpus:
                GL.glDeleteVertexArrays(1, [gpu.vao])
                GL.glDeleteBuffers(len(gpu.buffers), gpu.buffers)
        if entry["textures"]:
            GL.glDeleteTextures(len(entry["textures"]), list(entry["textures"].values()))

    def _ensure_fbo(self, width, height):
        if self.size == (width, height):
            return
        self._free_fbo()
        self._msaa_fbo = GL.glGenFramebuffers(1)
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, self._msaa_fbo)
        color, depth = GL.glGenRenderbuffers(2)
        GL.glBindRenderbuffer(GL.GL_RENDERBUFFER, color)
        GL.glRenderbufferStorageMultisample(GL.GL_RENDERBUFFER, self.samples, GL.GL_RGBA8, width, height)
        GL.glFramebufferRenderbuffer(GL.GL_FRAMEBUFFER, GL.GL_COLOR_ATTACHMENT0, GL.GL_RENDERBUFFER, color)
        GL.glBindRenderbuffer(GL.GL_RENDERBUFFER, depth)
        GL.glRenderbufferStorageMultisample(GL.GL_RENDERBUFFER, self.samples, GL.GL_DEPTH24_STENCIL8, width, height)
        GL.glFramebufferRenderbuffer(GL.GL_FRAMEBUFFER, GL.GL_DEPTH_STENCIL_ATTACHMENT, GL.GL_RENDERBUFFER, depth)
        self._fbo = GL.glGenFramebuffers(1)
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, self._fbo)
        resolve = GL.glGenRenderbuffers(1)
        GL.glBindRenderbuffer(GL.GL_RENDERBUFFER, resolve)
        GL.glRenderbufferStorage(GL.GL_RENDERBUFFER, GL.GL_RGBA8, width, height)
        GL.glFramebufferRenderbuffer(GL.GL_FRAMEBUFFER, GL.GL_COLOR_ATTACHMENT0, GL.GL_RENDERBUFFER, resolve)
        self._rb = [color, depth, resolve]
        if GL.glCheckFramebufferStatus(GL.GL_FRAMEBUFFER) != GL.GL_FRAMEBUFFER_COMPLETE:
            raise Render3DError("Framebuffer ist unvollstaendig.", width=width, height=height)
        self.size = (width, height)

    def _free_fbo(self):
        if self._msaa_fbo:
            GL.glDeleteFramebuffers(2, [self._msaa_fbo, self._fbo])
            GL.glDeleteRenderbuffers(len(self._rb), self._rb)
        self._fbo = self._msaa_fbo = None
        self._rb = []
        self.size = (0, 0)

    # -- Zeichnen --
    def render(self, width, height, joint_matrices, model_matrix, view_box, light=(-0.35, 0.55, 0.75),
               morphs=None, props=(), draw_model=True):
        """view_box = (links, rechts, unten, oben) in Metern, morphs = {Shape-Key-Name: Gewicht 0..1}
        (fehlende Namen = 0), props = [(Handle, [(Teil-Index, 4x4 Teil -> Modellraum), ...]), ...].
        draw_model=False: dieses Bild nur die Props (Figur unsichtbar, z. B. noch im Ball).
        Liefert ein QImage (premultiplied RGBA)."""
        if not self.context.makeCurrent(self.surface):
            raise Render3DError("OpenGL-Kontext konnte nicht aktiviert werden.")
        try:
            self._ensure_fbo(width, height)
            self._apply_morphs(morphs or {})
            GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, self._msaa_fbo)
            GL.glViewport(0, 0, width, height)
            GL.glClearColor(0, 0, 0, 0)
            GL.glClearStencil(0)
            GL.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT | GL.GL_STENCIL_BUFFER_BIT)
            GL.glEnable(GL.GL_DEPTH_TEST)
            GL.glDisable(GL.GL_CULL_FACE)
            GL.glEnable(GL.GL_MULTISAMPLE)
            GL.glUseProgram(self._program)
            joints = np.ascontiguousarray(joint_matrices[:MAX_JOINTS], np.float32)
            GL.glBindBufferBase(GL.GL_UNIFORM_BUFFER, 0, self._joint_ubo)
            GL.glBufferSubData(GL.GL_UNIFORM_BUFFER, 0, joints.nbytes, joints)
            GL.glUniformMatrix4fv(self._u["u_model"], 1, GL.GL_TRUE, np.ascontiguousarray(model_matrix, np.float32))
            viewproj = _ortho(view_box[0], view_box[1], view_box[2], view_box[3], -10, 10)
            GL.glUniformMatrix4fv(self._u["u_viewproj"], 1, GL.GL_TRUE, np.ascontiguousarray(viewproj, np.float32))
            lvec = np.array(light, np.float64)
            GL.glUniform3f(self._u["u_light"], *(lvec / np.linalg.norm(lvec)))
            GL.glUniform3f(self._u["u_fill"], *EYE_FILL)
            GL.glUniform1i(self._u["u_tex"], 0)
            GL.glActiveTexture(GL.GL_TEXTURE0)
            props_done = False
            for prim in self._prims if draw_model else ():
                if prim.layer is not None and not props_done:
                    # Props vor den Augen-Ebenen: haelt sie etwas vors Gesicht, verdeckt es auch die Augen
                    self._draw_props(props, model_matrix)
                    props_done = True
                mat = self.model.materials[prim.material] if prim.material >= 0 else None
                tex = mat.texture if mat is not None else -1
                GL.glUniform4f(self._u["u_color"], *(mat.base_color if mat else (0.8, 0.8, 0.8, 1)))
                GL.glUniform1i(self._u["u_has_tex"], 1 if tex >= 0 else 0)
                GL.glUniform1i(self._u["u_tex_coord"], mat.tex_coord if mat else 0)
                mark = prim.layer is not None and prim.layer[0] == "mark"
                mask = mark or (mat is not None and mat.alpha_mask)
                GL.glUniform1i(self._u["u_mask"], 2 if mark else 1 if mask else 0)
                # Masken liegen vor Augenweiss/Koerper: Farbe weich per Alpha-to-Coverage, Alpha hier nicht
                # schreiben (sonst bekaeme der Koerper dahinter an der Kante Loecher). Das deckende Alpha setzt
                # danach _mask_alpha_pass -- im Profil liegt hinter Augenrand/Wange naemlich kein Koerper.
                (GL.glEnable if mask else GL.glDisable)(GL.GL_SAMPLE_ALPHA_TO_COVERAGE)
                GL.glColorMask(True, True, True, not mask)
                GL.glUniform1f(self._u["u_cutoff"], mat.alpha_cutoff if mat else 0.5)
                self._set_layer_state(prim.layer)
                if tex >= 0:
                    GL.glBindTexture(GL.GL_TEXTURE_2D, self._textures[tex])
                GL.glBindVertexArray(prim.vao)
                GL.glDrawElements(GL.GL_TRIANGLES, prim.count, GL.GL_UNSIGNED_INT, ctypes.c_void_p(0))
            GL.glDisable(GL.GL_SAMPLE_ALPHA_TO_COVERAGE)
            if not props_done:
                self._draw_props(props, model_matrix)
            GL.glUniformMatrix4fv(self._u["u_model"], 1, GL.GL_TRUE, np.ascontiguousarray(model_matrix, np.float32))
            if draw_model:
                self._mask_alpha_pass()
            self._draw_props(props, model_matrix, blended=True)     # Durchsichtiges zuletzt, ueber allem dahinter
            GL.glBindVertexArray(0)
            GL.glColorMask(True, True, True, True)
            self._set_layer_state(None)
            GL.glBindFramebuffer(GL.GL_READ_FRAMEBUFFER, self._msaa_fbo)
            GL.glBindFramebuffer(GL.GL_DRAW_FRAMEBUFFER, self._fbo)
            GL.glBlitFramebuffer(0, 0, width, height, 0, 0, width, height, GL.GL_COLOR_BUFFER_BIT, GL.GL_NEAREST)
            GL.glBindFramebuffer(GL.GL_READ_FRAMEBUFFER, self._fbo)
            GL.glPixelStorei(GL.GL_PACK_ALIGNMENT, 1)
            raw = GL.glReadPixels(0, 0, width, height, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE)
        except GL.GLError as cause:
            raise Render3DError("3D-Frame konnte nicht gezeichnet werden.", cause=cause, width=width, height=height) from cause
        finally:
            self.context.doneCurrent()
        pixels = np.frombuffer(raw, np.uint8).reshape(height, width, 4)[::-1]
        pixels = np.ascontiguousarray(pixels)
        image = QImage(pixels.data, width, height, width * 4, QImage.Format.Format_RGBA8888_Premultiplied)
        return image.copy()

    def _draw_props(self, props, model_matrix, blended=False):
        """Props zeichnen, je Teil mit eigener Matrix: erst alles Deckende, mit blended=True nur das Durchsichtige
        (hinter etwas Deckendem bleibt es verdeckt, untereinander in der Reihenfolge der Props).
        Gespiegelte Haltung (linke Hand) hat eine negative Determinante: dann ist die Vorderseite im
        Uhrzeigersinn, sonst wuerde das Licht invertiert."""
        if not props or (blended and not any(self._props[h]["blended"] for h, _ in props if h in self._props)):
            return
        self._set_layer_state(None)
        GL.glDisable(GL.GL_SAMPLE_ALPHA_TO_COVERAGE)
        GL.glColorMask(True, True, True, True)
        GL.glUniform1i(self._u["u_mask"], 0)
        if blended:
            GL.glEnable(GL.GL_BLEND)
            GL.glBlendFunc(GL.GL_ONE, GL.GL_ONE_MINUS_SRC_ALPHA)
            GL.glDepthMask(False)
        for handle, placements in props:
            entry = self._props.get(handle)
            if entry is None:
                continue
            materials = entry["model"].materials
            for part_index, matrix in placements:
                world = np.asarray(model_matrix, np.float64) @ np.asarray(matrix, np.float64)
                GL.glUniformMatrix4fv(self._u["u_model"], 1, GL.GL_TRUE, np.ascontiguousarray(world, np.float32))
                GL.glFrontFace(GL.GL_CW if np.linalg.det(world[:3, :3]) < 0 else GL.GL_CCW)
                for gpu in entry["parts"][part_index]:
                    mat = materials[gpu.material] if gpu.material >= 0 else None
                    if (mat is not None and mat.alpha_blend) != blended:
                        continue
                    if blended:
                        GL.glUniform1i(self._u["u_blend"], 2 if mat.unlit else 1)
                    tex = mat.texture if mat is not None else -1
                    GL.glUniform4f(self._u["u_color"], *(mat.base_color if mat else (0.8, 0.8, 0.8, 1)))
                    GL.glUniform1i(self._u["u_has_tex"], 1 if tex >= 0 else 0)
                    GL.glUniform1i(self._u["u_tex_coord"], mat.tex_coord if mat else 0)
                    if tex >= 0:
                        GL.glBindTexture(GL.GL_TEXTURE_2D, entry["textures"][tex])
                    GL.glBindVertexArray(gpu.vao)
                    GL.glDrawElements(GL.GL_TRIANGLES, gpu.count, GL.GL_UNSIGNED_INT, ctypes.c_void_p(0))
        if blended:
            GL.glUniform1i(self._u["u_blend"], 0)
            GL.glDisable(GL.GL_BLEND)
            GL.glDepthMask(True)
        GL.glFrontFace(GL.GL_CCW)
        GL.glUniformMatrix4fv(self._u["u_model"], 1, GL.GL_TRUE, np.ascontiguousarray(model_matrix, np.float32))

    def _mask_alpha_pass(self):
        """Wo eine Maske (Gesicht, Augenoeffnung, Iris) sichtbar deckt, Alpha auf 1 setzen -- nur Alpha.
        Ohne das blieb im Profil am Augenrand Alpha 0 unter voller Farbe: auf dem Desktop durchsichtige
        bzw. bunte Pixel (ungueltig vormultipliziert)."""
        GL.glColorMask(False, False, False, True)
        GL.glUniform1i(self._u["u_hard"], 1)
        for prim in self._prims:
            mat = self.model.materials[prim.material] if prim.material >= 0 else None
            mark = prim.layer is not None and prim.layer[0] == "mark"
            if not (mark or (mat is not None and mat.alpha_mask)):
                continue
            tex = mat.texture if mat is not None else -1
            GL.glUniform4f(self._u["u_color"], *(mat.base_color if mat else (0.8, 0.8, 0.8, 1)))
            GL.glUniform1i(self._u["u_has_tex"], 1 if tex >= 0 else 0)
            GL.glUniform1i(self._u["u_tex_coord"], mat.tex_coord if mat else 0)
            GL.glUniform1i(self._u["u_mask"], 2 if mark else 1)
            GL.glUniform1f(self._u["u_cutoff"], mat.alpha_cutoff if mat else 0.5)
            self._set_layer_state(prim.layer)
            if prim.layer is None:
                GL.glDepthFunc(GL.GL_LEQUAL)     # dieselbe Flaeche wie eben: gleiche Tiefe muss durch
                GL.glDepthMask(False)
            elif mark:
                GL.glStencilOp(GL.GL_KEEP, GL.GL_KEEP, GL.GL_KEEP)
            if tex >= 0:
                GL.glBindTexture(GL.GL_TEXTURE_2D, self._textures[tex])
            GL.glBindVertexArray(prim.vao)
            GL.glDrawElements(GL.GL_TRIANGLES, prim.count, GL.GL_UNSIGNED_INT, ctypes.c_void_p(0))
        GL.glUniform1i(self._u["u_hard"], 0)
        self._set_layer_state(None)

    def _apply_morphs(self, morphs):
        for source, gpus, last in self._morphed.values():
            morph = source.morph
            weights = tuple(min(1.0, max(-1.0 if name in cheeks.KEYS else 0.0, float(morphs.get(name, 0.0))))
                            for name in morph.names)
            if weights == last[0]:
                continue
            last[0] = weights
            rows = morph.rows
            low, high = int(rows[0]), int(rows[-1]) + 1
            positions = source.positions[low:high].copy()
            normals = source.normals[low:high].copy()
            w = np.array(weights, np.float32)
            active = np.nonzero(w)[0]   # beim Sprechen sind meist nur 1-3 von ~9 Keys aktiv
            if len(active):
                positions[rows - low] += np.tensordot(w[active], morph.positions[active], axes=1)
                bent = normals[rows - low] + np.tensordot(w[active], morph.normals[active], axes=1)
                normals[rows - low] = bent / np.maximum(np.linalg.norm(bent, axis=1, keepdims=True), 1e-8)
            positions = np.ascontiguousarray(positions, np.float32)
            normals = np.ascontiguousarray(normals, np.float32)
            for gpu in gpus:
                for vbo, data in ((gpu.buffers[0], positions), (gpu.buffers[1], normals)):
                    GL.glBindBuffer(GL.GL_ARRAY_BUFFER, vbo)
                    GL.glBufferSubData(GL.GL_ARRAY_BUFFER, low * 12, data.nbytes, data)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, 0)

    @staticmethod
    def _set_layer_state(layer):
        if layer is None:
            GL.glDisable(GL.GL_STENCIL_TEST)
            GL.glEnable(GL.GL_DEPTH_TEST)
            GL.glDepthFunc(GL.GL_LESS)
            GL.glDepthMask(True)
            return
        kind, stencil = layer
        GL.glEnable(GL.GL_STENCIL_TEST)
        if kind == "mark":
            GL.glStencilFunc(GL.GL_ALWAYS, stencil, 0xFF)
            GL.glStencilOp(GL.GL_KEEP, GL.GL_KEEP, GL.GL_REPLACE)
            GL.glEnable(GL.GL_DEPTH_TEST)
            GL.glDepthFunc(GL.GL_LEQUAL)
            GL.glDepthMask(False)
        else:
            GL.glStencilFunc(GL.GL_EQUAL, stencil, 0xFF)
            GL.glStencilOp(GL.GL_KEEP, GL.GL_KEEP, GL.GL_KEEP)
            GL.glDisable(GL.GL_DEPTH_TEST)
            GL.glDepthMask(False)

    def close(self):
        if not self.context.makeCurrent(self.surface):
            return
        try:
            self._free_fbo()
            for prim in self._prims:
                GL.glDeleteVertexArrays(1, [prim.vao])
                GL.glDeleteBuffers(len(prim.buffers), prim.buffers)
            if self._textures:
                GL.glDeleteTextures(len(self._textures), list(self._textures.values()))
            for entry in self._props.values():
                self._free_prop(entry)
            GL.glDeleteBuffers(1, [self._joint_ubo])
            GL.glDeleteProgram(self._program)
        except GL.GLError as cause:
            raise Render3DError("OpenGL-Ressourcen konnten nicht freigegeben werden.", cause=cause) from cause
        finally:
            self.context.doneCurrent()
        self._prims, self._textures, self._props = [], {}, {}

