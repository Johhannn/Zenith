"""
OpenGL Video Renderer — ModernGL QOpenGLWidget with YUV→RGB shader.
Follows SRS Section 10.1-10.2: OpenGL rendering pipeline with BT.709 YUV conversion.
Supports SRS Section 4.5 video filter uniforms (brightness, contrast, saturation, hue).
Implements SRS Section 4.6 aspect ratio maintenance with letterboxing/pillarboxing.
"""
import moderngl
import numpy as np
from PyQt6.QtOpenGLWidgets import QOpenGLWidget
from PyQt6.QtCore import pyqtSlot
from PyQt6.QtGui import QImage


# YUV→RGB + Video Filters fragment shader (SRS 10.2 + FR-034 to FR-037)
VERTEX_SHADER = '''
#version 330
in vec2 in_vert;
in vec2 in_texcoord;
out vec2 v_texcoord;
void main() {
    gl_Position = vec4(in_vert, 0.0, 1.0);
    v_texcoord = in_texcoord;
}
'''

FRAGMENT_SHADER = '''
#version 330
uniform sampler2D y_tex;
uniform sampler2D u_tex;
uniform sampler2D v_tex;

// Video filter uniforms (SRS FR-034 to FR-037)
uniform float u_brightness;  // default 0.0
uniform float u_contrast;    // default 1.0
uniform float u_saturation;  // default 1.0
uniform float u_hue;         // default 0.0 (radians)

in vec2 v_texcoord;
out vec4 fragColor;

void main() {
    // BT.709 YUV to RGB conversion (SRS 10.2)
    float y = texture(y_tex, v_texcoord).r;
    float u = texture(u_tex, v_texcoord).r - 0.5;
    float v = texture(v_tex, v_texcoord).r - 0.5;
    
    vec3 yuv = vec3(y, u, v);
    vec3 rgb = mat3(
        1.0,  0.0,    1.5748,
        1.0, -0.1873, -0.4681,
        1.0,  1.8556,  0.0
    ) * yuv;
    
    // Apply brightness (FR-034)
    rgb += u_brightness;
    
    // Apply contrast (FR-035)
    rgb = (rgb - 0.5) * u_contrast + 0.5;
    
    // Convert to HSV for saturation and hue (FR-036, FR-037)
    float cmax = max(rgb.r, max(rgb.g, rgb.b));
    float cmin = min(rgb.r, min(rgb.g, rgb.b));
    float delta = cmax - cmin;
    
    float h = 0.0;
    float s = (cmax > 0.0) ? delta / cmax : 0.0;
    float val = cmax;
    
    if (delta > 0.001) {
        if (cmax == rgb.r) h = mod((rgb.g - rgb.b) / delta, 6.0);
        else if (cmax == rgb.g) h = (rgb.b - rgb.r) / delta + 2.0;
        else h = (rgb.r - rgb.g) / delta + 4.0;
        h /= 6.0;
    }
    
    // Apply hue rotation
    h = mod(h + u_hue / 6.2832, 1.0);
    
    // Apply saturation
    s = clamp(s * u_saturation, 0.0, 1.0);
    
    // HSV back to RGB
    float hh = h * 6.0;
    int hi = int(floor(hh));
    float f = hh - float(hi);
    float p = val * (1.0 - s);
    float q = val * (1.0 - s * f);
    float t = val * (1.0 - s * (1.0 - f));
    
    if (hi == 0) rgb = vec3(val, t, p);
    else if (hi == 1) rgb = vec3(q, val, p);
    else if (hi == 2) rgb = vec3(p, val, t);
    else if (hi == 3) rgb = vec3(p, q, val);
    else if (hi == 4) rgb = vec3(t, p, val);
    else rgb = vec3(val, p, q);
    
    fragColor = vec4(clamp(rgb, 0.0, 1.0), 1.0);
}
'''


class VideoRenderer(QOpenGLWidget):
    """ModernGL-based video renderer embedded in a PyQt6 window."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ctx = None
        self.prog = None
        self.vbo = None
        self.vao = None
        self.textures = {}
        self.frame_data = None
        self.video_width = 0
        self.video_height = 0

        # Video filter values (SRS FR-034 to FR-037)
        self.brightness = 0.0
        self.contrast = 1.0
        self.saturation = 1.0
        self.hue = 0.0

        # Aspect ratio mode (SRS FR-040)
        self.aspect_mode = "original"  # original, 16:9, 4:3, 21:9, stretch

    def initializeGL(self):
        self.ctx = moderngl.create_context()

        self.prog = self.ctx.program(
            vertex_shader=VERTEX_SHADER,
            fragment_shader=FRAGMENT_SHADER,
        )

        # Set default uniform values
        self.prog['u_brightness'].value = 0.0
        self.prog['u_contrast'].value = 1.0
        self.prog['u_saturation'].value = 1.0
        self.prog['u_hue'].value = 0.0

        # Full-screen quad
        vertices = np.array([
            -1.0, -1.0,  0.0, 1.0,
             1.0, -1.0,  1.0, 1.0,
            -1.0,  1.0,  0.0, 0.0,
             1.0,  1.0,  1.0, 0.0,
        ], dtype='f4')

        self.vbo = self.ctx.buffer(vertices)
        self.vao = self.ctx.simple_vertex_array(self.prog, self.vbo, 'in_vert', 'in_texcoord')

        # Create placeholder 1x1 textures
        for name in ['y_tex', 'u_tex', 'v_tex']:
            self.textures[name] = self.ctx.texture((1, 1), 1)
            self.textures[name].filter = (moderngl.LINEAR, moderngl.LINEAR)

    def paintGL(self):
        if not self.ctx:
            return

        self.ctx.clear(0.0, 0.0, 0.0)

        # Calculate viewport for aspect ratio (SRS FR-040, Section 6.4)
        win_w, win_h = self.width(), self.height()
        if win_h == 0:
            return

        target_ratio = self._get_target_ratio()

        if win_w / win_h > target_ratio:
            vw = int(win_h * target_ratio)
            vh = win_h
            vx = (win_w - vw) // 2
            vy = 0
        else:
            vw = win_w
            vh = int(win_w / target_ratio)
            vx = 0
            vy = (win_h - vh) // 2

        self.ctx.viewport = (vx, vy, vw, vh)

        if self.frame_data:
            y, u, v = self.frame_data
            self._update_textures(y, u, v)

            # Bind textures
            self.textures['y_tex'].use(location=0)
            self.textures['u_tex'].use(location=1)
            self.textures['v_tex'].use(location=2)
            self.prog['y_tex'].value = 0
            self.prog['u_tex'].value = 1
            self.prog['v_tex'].value = 2

            # Set filter uniforms
            self.prog['u_brightness'].value = self.brightness
            self.prog['u_contrast'].value = self.contrast
            self.prog['u_saturation'].value = self.saturation
            self.prog['u_hue'].value = self.hue

            self.vao.render(moderngl.TRIANGLE_STRIP)

    def _get_target_ratio(self):
        """Return the target display aspect ratio."""
        if self.aspect_mode == "16:9":
            return 16 / 9
        elif self.aspect_mode == "4:3":
            return 4 / 3
        elif self.aspect_mode == "21:9":
            return 21 / 9
        elif self.aspect_mode == "stretch":
            return self.width() / max(self.height(), 1)
        else:  # "original"
            if self.video_width > 0 and self.video_height > 0:
                return self.video_width / self.video_height
            return 16 / 9

    def _update_textures(self, y, u, v):
        height, width = y.shape
        uv_height, uv_width = u.shape

        if self.textures['y_tex'].size != (width, height):
            for old_tex in self.textures.values():
                old_tex.release()
            self.textures['y_tex'] = self.ctx.texture((width, height), 1)
            self.textures['u_tex'] = self.ctx.texture((uv_width, uv_height), 1)
            self.textures['v_tex'] = self.ctx.texture((uv_width, uv_height), 1)
            for tex in self.textures.values():
                tex.filter = (moderngl.LINEAR, moderngl.LINEAR)

        self.textures['y_tex'].write(y.tobytes())
        self.textures['u_tex'].write(u.tobytes())
        self.textures['v_tex'].write(v.tobytes())

    @pyqtSlot(object, object, object, int, int, float)
    def on_frame_ready(self, y, u, v, width, height, pts):
        """Slot connected to VideoDecoder.frame_ready signal."""
        self.video_width = width
        self.video_height = height
        self.frame_data = (y, u, v)
        self.update()  # Schedule a repaint

    def capture_screenshot(self):
        """Capture the current frame as a QImage (SRS FR-039)."""
        if not self.ctx or not self.frame_data:
            return QImage()
        self.makeCurrent()
        data = self.ctx.fbo.read(components=3)
        image = QImage(data, self.width(), self.height(), QImage.Format.Format_RGB888)
        return image.mirrored(False, True)  # OpenGL is bottom-up

    def set_aspect_ratio(self, mode):
        """Set aspect ratio mode (SRS FR-040)."""
        self.aspect_mode = mode
        self.update()

    def set_brightness(self, value):
        self.brightness = value
        self.update()

    def set_contrast(self, value):
        self.contrast = value
        self.update()

    def set_saturation(self, value):
        self.saturation = value
        self.update()

    def set_hue(self, value):
        self.hue = value
        self.update()

    def resizeGL(self, width, height):
        if self.ctx:
            self.ctx.viewport = (0, 0, width, height)
