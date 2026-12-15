import ctypes

import numpy as np
from OpenGL import GL
from OpenGL.GL import shaders
from pyqtgraph.opengl.GLGraphicsItem import GLGraphicsItem

# The graphics card moves a flat grid to the heights, which are a texture: while the simulation plays only the rows that
# changed are sent to it. Each vertex is (column, row, level), level 1 on the surface, 0 on the bottom of the stock. The
# surface is one strip of triangles between two rows of points, drawn once per row (gl_InstanceID).
VERTEX_SHADER = """#version 140
uniform mat4 u_mvp;
uniform sampler2D u_heights;
uniform vec3 u_low;
uniform vec2 u_cell;
in vec3 a_node;
out vec3 v_position;
out float v_height;
void main() {
    ivec2 node = ivec2(int(a_node.x), int(a_node.y) + gl_InstanceID);
    v_height = texelFetch(u_heights, node, 0).r;
    v_position = vec3(u_low.xy + vec2(node) * u_cell, mix(u_low.z, v_height, a_node.z));
    gl_Position = u_mvp * vec4(v_position, 1.0);
}
"""
# lit like the mesh of the finished shapes (view3D.mesh_arrays). The walls of the height map are stairs along the grid:
# their direction comes from the heights around them, so that round walls look round
FRAGMENT_SHADER = """#version 140
uniform sampler2D u_heights;
uniform vec3 u_low;
uniform vec2 u_cell;
uniform float u_top;
uniform int u_part; // 0 the surface, 1 the bottom, 2 the sides
uniform vec2 u_high;
uniform vec3 u_light;
uniform float u_ambient;
uniform vec3 u_color_top;
uniform vec3 u_color_deep;
in vec3 v_position;
in float v_height;
out vec4 color;
void main() {
    if (v_height <= u_low.z + 1e-4) discard; // cut through
    vec3 normal = vec3(0.0, 0.0, -1.0);
    float depth = 0.0;
    if (u_part == 2) {
        // the side that is nearest
        vec2 low = v_position.xy - u_low.xy, high = u_high - v_position.xy;
        float nearest = min(min(low.x, low.y), min(high.x, high.y));
        normal = nearest == low.x ? vec3(-1.0, 0.0, 0.0) : nearest == high.x ? vec3(1.0, 0.0, 0.0)
               : nearest == low.y ? vec3(0.0, -1.0, 0.0) : vec3(0.0, 1.0, 0.0);
    }
    if (u_part == 0) {
        normal = cross(dFdx(v_position), dFdy(v_position));
        normal = dot(normal, normal) > 0.0 ? normalize(normal) : vec3(0.0, 0.0, 1.0);
        depth = clamp((u_top - v_position.z) / (u_top - u_low.z), 0.0, 1.0);
        if (normal.z < 0.8) {
            ivec2 size = textureSize(u_heights, 0);
            ivec2 node = ivec2((v_position.xy - u_low.xy) / u_cell + 0.5);
            vec2 slope = vec2(0.0);
            for (int j = -3; j <= 3; j++)
                for (int i = -3; i <= 3; i++)
                    slope += vec2(i, j) * texelFetch(u_heights, clamp(node + ivec2(i, j), ivec2(0), size - 1), 0).r;
            if (length(slope) > 1e-6)
                normal = vec3(-normalize(slope) * sqrt(max(1.0 - normal.z * normal.z, 0.0)), normal.z);
        }
    }
    float shade = u_ambient + (1.0 - u_ambient) * (0.5 + 0.5 * dot(normal, u_light));
    color = vec4(mix(u_color_top, u_color_deep, depth) * shade, 1.0);
}
"""


class HeightMapItem(GLGraphicsItem):
    """The stock with the surface of a MaterialRemoval (Backend/materialRemoval.py) in the 3D view."""

    def __init__(self, light, ambient, color_top, color_deep, options):
        super().__init__()
        self.setGLOptions(options)
        self.look = {"u_light": light / np.linalg.norm(light), "u_color_top": color_top, "u_color_deep": color_deep}
        self.ambient = ambient
        self.removal = None
        self.new_grid = False # the texture and the vertices have to be made for another grid
        self.program = self.texture = self.buffer = None
        self.strip = self.walls = 0 # number of vertices of a row of the surface, and of the sides

    def set_removal(self, removal):
        self.removal = removal
        self.new_grid = True
        self.update()

    def prepare(self):
        # on the graphics card, called while painting: only then its context is active
        if self.program is None:
            vertex = shaders.compileShader(VERTEX_SHADER, GL.GL_VERTEX_SHADER)
            fragment = shaders.compileShader(FRAGMENT_SHADER, GL.GL_FRAGMENT_SHADER)
            self.program = GL.glCreateProgram()
            for shader in (vertex, fragment):
                GL.glAttachShader(self.program, shader)
            GL.glBindAttribLocation(self.program, 0, "a_node")
            GL.glLinkProgram(self.program)
            if not GL.glGetProgramiv(self.program, GL.GL_LINK_STATUS):
                raise RuntimeError(GL.glGetProgramInfoLog(self.program))
            self.texture = GL.glGenTextures(1)
            self.buffer = GL.glGenBuffers(1)
        GL.glActiveTexture(GL.GL_TEXTURE0)
        GL.glBindTexture(GL.GL_TEXTURE_2D, self.texture)
        GL.glPixelStorei(GL.GL_UNPACK_ALIGNMENT, 4)
        heights = self.removal.heights
        rows, columns = heights.shape
        changed = self.removal.take_changed()
        if self.new_grid:
            self.new_grid = False
            for name in (GL.GL_TEXTURE_MIN_FILTER, GL.GL_TEXTURE_MAG_FILTER):
                GL.glTexParameteri(GL.GL_TEXTURE_2D, name, GL.GL_NEAREST)
            GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_R32F, columns, rows, 0, GL.GL_RED, GL.GL_FLOAT, heights)
            vertices = self.vertices(rows, columns)
            GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self.buffer)
            GL.glBufferData(GL.GL_ARRAY_BUFFER, vertices.nbytes, vertices, GL.GL_STATIC_DRAW)
            GL.glBindBuffer(GL.GL_ARRAY_BUFFER, 0)
        elif changed is not None:
            first, last = changed
            GL.glTexSubImage2D(GL.GL_TEXTURE_2D, 0, 0, first, columns, last - first, GL.GL_RED, GL.GL_FLOAT,
                               np.ascontiguousarray(heights[first:last]))

    def vertices(self, rows, columns):
        # the strip of the surface, the same one on the bottom, and the four sides as one strip around the stock
        index = np.arange(columns)
        strip = np.zeros((2 * columns, 3), dtype=np.float32)
        strip[0::2, 0] = strip[1::2, 0] = index
        strip[0::2, 1] = 1
        strip[:, 2] = 1
        bottom = strip * (1, 1, 0)
        up, right, left = np.arange(rows), columns - 1, np.zeros
        around = np.vstack((np.column_stack((index, left(columns))), np.column_stack((np.full(rows, right), up)),
                            np.column_stack((index[::-1], np.full(columns, rows - 1))), np.column_stack((left(rows), up[::-1]))))
        walls = np.ones((2 * len(around), 3), dtype=np.float32)
        walls[0::2, :2] = walls[1::2, :2] = around
        walls[1::2, 2] = 0
        self.strip, self.walls = len(strip), len(walls)
        return np.vstack((strip, bottom, walls)).astype(np.float32)

    def paint(self):
        if self.removal is None:
            return
        self.prepare()
        self.setupGLState()
        removal = self.removal
        xs, ys = removal.xs, removal.ys
        GL.glUseProgram(self.program)
        place = lambda name: GL.glGetUniformLocation(self.program, name)
        GL.glUniformMatrix4fv(place("u_mvp"), 1, False, np.array(self.mvpMatrix().data(), dtype=np.float32))
        GL.glUniform1i(place("u_heights"), 0)
        GL.glUniform3f(place("u_low"), float(xs[0]), float(ys[0]), removal.bottom)
        GL.glUniform2f(place("u_cell"), float(xs[-1] - xs[0]) / (len(xs) - 1), float(ys[-1] - ys[0]) / (len(ys) - 1))
        GL.glUniform2f(place("u_high"), float(xs[-1]), float(ys[-1]))
        GL.glUniform1f(place("u_top"), removal.top)
        GL.glUniform1f(place("u_ambient"), self.ambient)
        for name, value in self.look.items():
            GL.glUniform3f(place(name), *map(float, value))
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self.buffer)
        GL.glVertexAttribPointer(0, 3, GL.GL_FLOAT, False, 0, ctypes.c_void_p(0))
        GL.glEnableVertexAttribArray(0)
        GL.glUniform1i(place("u_part"), 0)
        GL.glDrawArraysInstanced(GL.GL_TRIANGLE_STRIP, 0, self.strip, len(ys) - 1)
        GL.glUniform1i(place("u_part"), 1)
        GL.glDrawArraysInstanced(GL.GL_TRIANGLE_STRIP, self.strip, self.strip, len(ys) - 1)
        GL.glUniform1i(place("u_part"), 2)
        GL.glDrawArrays(GL.GL_TRIANGLE_STRIP, 2 * self.strip, self.walls)
        GL.glDisableVertexAttribArray(0)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, 0)
        GL.glBindTexture(GL.GL_TEXTURE_2D, 0)
        GL.glUseProgram(0)
