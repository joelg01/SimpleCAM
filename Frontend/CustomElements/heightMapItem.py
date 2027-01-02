import ctypes

import numpy as np
from OpenGL import GL
from OpenGL.GL import shaders
from PySide6.QtGui import QMatrix4x4, QOpenGLContext
from pyqtgraph.opengl.GLGraphicsItem import GLGraphicsItem

# The graphics card moves flat grids to the heights of the maps, which are textures: while the simulation plays only the
# rows that changed are sent to it. The part is what all maps leave standing: the surface of each map and the outside of
# the stock (MaterialRemoval.surface(): the block or cylinder, without the finished shapes of the runs that have no map)
# are drawn, every pixel that a map has cut is left out.
# A vertex of a surface is (column, row), one strip of triangles between two rows drawn once per row (gl_InstanceID). A
# vertex of the stock is its point in the part, with its normal.
VERTEX_SHADER = """#version 140
uniform mat4 u_mvp;
uniform bool u_block; // the outside of the stock, else the surface of a map
uniform sampler2D u_heights;
uniform mat3 u_rotation; // from the map to the part
uniform vec2 u_origin;
uniform vec2 u_cell;
in vec3 a_node;
in vec3 a_normal;
out vec3 v_part;
out vec3 v_normal;
out vec2 v_place;
out float v_height;
void main() {
    v_place = vec2(0.0);
    v_height = 0.0;
    v_normal = a_normal;
    if (u_block) {
        v_part = a_node;
    } else {
        ivec2 node = ivec2(int(a_node.x), int(a_node.y) + gl_InstanceID);
        v_place = vec2(node);
        v_height = texelFetch(u_heights, node, 0).r;
        v_part = u_rotation * vec3(u_origin + v_place * u_cell, v_height);
    }
    gl_Position = u_mvp * vec4(v_part, 1.0);
}
"""
# @COUNT@ maps, @CUT@: the calls of cut_by() for each of them (GLSL 1.40 can't choose a texture in a loop).
# Lit like the mesh of the finished shapes (view3D.mesh_arrays). The walls of a map are stairs along its grid: their
# direction comes from the heights around them, so that round walls look round
FRAGMENT_SHADER = """#version 140
uniform bool u_block;
uniform vec3 u_low;
uniform vec3 u_high;
uniform int u_axis;    // of a cylinder, -1 for a block
uniform ivec2 u_across; // the axes across it
uniform vec2 u_center; // its middle and radii along them
uniform vec2 u_radii;
uniform int u_map;     // the map of the surface, -1 for the stock
uniform sampler2D u_heights;
uniform mat3 u_rotation;
uniform float u_top;
uniform float u_bottom;
uniform sampler2D u_maps[@COUNT@];
uniform mat3 u_rotations[@COUNT@];
uniform vec4 u_grids[@COUNT@]; // origin and cell of each map
uniform vec3 u_light;
uniform float u_ambient;
uniform vec3 u_color_top;
uniform vec3 u_color_deep;
in vec3 v_part;
in vec3 v_normal;
in vec2 v_place;
in float v_height;
out vec4 color;

const float SURFACE = 1e-3; // mm, a point this little above a surface still lies on it

bool cut_by(sampler2D heights, mat3 rotation, vec4 grid) {
    // the height between the points exactly as the triangles of the surface have it, so that no gaps show
    vec3 point = v_part * rotation;
    ivec2 last = textureSize(heights, 0) - 1;
    vec2 place = clamp((point.xy - grid.xy) / grid.zw, vec2(0.0), vec2(last));
    ivec2 node = min(ivec2(place), last - 1);
    vec2 f = place - vec2(node);
    float h00 = texelFetch(heights, node, 0).r;
    float h11 = texelFetch(heights, node + ivec2(1, 1), 0).r;
    float height;
    if (f.x > f.y) {
        float h10 = texelFetch(heights, node + ivec2(1, 0), 0).r;
        height = h00 + f.x * (h10 - h00) + f.y * (h11 - h10);
    } else {
        float h01 = texelFetch(heights, node + ivec2(0, 1), 0).r;
        height = h00 + f.y * (h01 - h00) + f.x * (h11 - h01);
    }
    return point.z > height + SURFACE;
}

void main() {
    vec3 normal = normalize(v_normal);
    float depth = 0.0;
    if (!u_block) {
        // not cut yet, cut through, or beside the stock
        if (v_height >= u_top - SURFACE || v_height <= u_bottom + SURFACE) discard;
        if (any(lessThan(v_part, u_low - SURFACE)) || any(greaterThan(v_part, u_high + SURFACE))) discard;
        if (u_axis >= 0) {
            vec2 across = (vec2(v_part[u_across.x], v_part[u_across.y]) - u_center) / (u_radii + SURFACE);
            if (dot(across, across) > 1.0) discard;
        }
    }
@CUT@
    if (!u_block) {
        normal = cross(dFdx(v_part), dFdy(v_part)) * u_rotation; // in the coordinates of the map
        normal = dot(normal, normal) > 0.0 ? normalize(normal) : vec3(0.0, 0.0, 1.0);
        if (normal.z < 0.8) {
            ivec2 last = textureSize(u_heights, 0) - 1;
            ivec2 node = ivec2(v_place + 0.5);
            vec2 slope = vec2(0.0);
            for (int j = -3; j <= 3; j++)
                for (int i = -3; i <= 3; i++)
                    slope += vec2(i, j) * texelFetch(u_heights, clamp(node + ivec2(i, j), ivec2(0), last), 0).r;
            if (length(slope) > 1e-6)
                normal = vec3(-normalize(slope) * sqrt(max(1.0 - normal.z * normal.z, 0.0)), normal.z);
        }
        normal = u_rotation * normal;
        // how deep below the box of the stock along the tool, like view3D.depth_along
        vec3 axis = u_rotation[2];
        float distance = 1e9;
        for (int i = 0; i < 3; i++)
            if (abs(axis[i]) > 1e-6)
                distance = min(distance, ((axis[i] > 0.0 ? u_high[i] : u_low[i]) - v_part[i]) / axis[i]);
        depth = clamp(distance / dot(abs(axis), u_high - u_low), 0.0, 1.0);
    }
    float shade = u_ambient + (1.0 - u_ambient) * (0.5 + 0.5 * dot(normal, u_light));
    color = vec4(mix(u_color_top, u_color_deep, depth) * shade, 1.0);
}
"""


COVER_BACK = 0.3 # mm the milled surfaces lie further back when they cover the finished part, so that it shows where both are
# at the same place


def pushed_back(item, distance):
    # the matrix of an item of a 3D view moved away from the camera
    back = QMatrix4x4()
    back.translate(0, 0, -distance)
    return item.projectionMatrix() * back * item.modelViewMatrix()


class HeightMapItem(GLGraphicsItem):
    """The stock cut by a MaterialRemoval (Backend/materialRemoval.py) in the 3D view."""

    def __init__(self, light, ambient, color_top, color_deep, options):
        super().__init__()
        self.setGLOptions(options)
        self.look = {"u_light": light / np.linalg.norm(light), "u_color_top": color_top, "u_color_deep": color_deep}
        self.ambient = ambient
        self.removal = None
        self.new_grids = False # the textures and the vertices have to be made for other maps
        self.programs = {} # number of maps: shader program and the places of its uniforms
        self.textures = []
        self.buffer = None # the rows of the surfaces of the maps
        self.strips = [] # per map the first vertex and the number of vertices of a row of its surface
        self.stock_buffer = None # the outside of the stock
        self.surface_count = 0 # its vertices
        self.surface_key = None # the number of finished shapes it was made with

    def set_colors(self, color_top, color_deep):
        self.look.update(u_color_top=color_top, u_color_deep=color_deep)
        self.update()

    def set_removal(self, removal):
        self.removal = removal
        self.new_grids = True
        self.update()

    def program(self, count):
        if count not in self.programs:
            cut = "\n".join(f"    if (u_map != {k} && cut_by(u_maps[{k}], u_rotations[{k}], u_grids[{k}])) discard;"
                            for k in range(count))
            source = FRAGMENT_SHADER.replace("@COUNT@", str(max(count, 1))).replace("@CUT@", cut) # GLSL has no empty arrays
            program = GL.glCreateProgram()
            for text, kind in ((VERTEX_SHADER, GL.GL_VERTEX_SHADER), (source, GL.GL_FRAGMENT_SHADER)):
                GL.glAttachShader(program, shaders.compileShader(text, kind))
            GL.glBindAttribLocation(program, 0, "a_node")
            GL.glBindAttribLocation(program, 1, "a_normal")
            GL.glLinkProgram(program)
            if not GL.glGetProgramiv(program, GL.GL_LINK_STATUS):
                raise RuntimeError(GL.glGetProgramInfoLog(program))
            self.programs[count] = program, {}
        return self.programs[count]

    def prepare(self):
        # the heights on the graphics card, called while painting: only then its context is active
        maps = self.removal.maps
        if self.buffer is None:
            self.buffer, self.stock_buffer = GL.glGenBuffers(2)
        while len(self.textures) < len(maps):
            self.textures.append(GL.glGenTextures(1))
        GL.glPixelStorei(GL.GL_UNPACK_ALIGNMENT, 4)
        for unit, (texture, height_map) in enumerate(zip(self.textures, maps)):
            GL.glActiveTexture(GL.GL_TEXTURE0 + unit)
            GL.glBindTexture(GL.GL_TEXTURE_2D, texture)
            heights = height_map.heights
            rows, columns = heights.shape
            changed = height_map.take_changed()
            if self.new_grids:
                for name in (GL.GL_TEXTURE_MIN_FILTER, GL.GL_TEXTURE_MAG_FILTER):
                    GL.glTexParameteri(GL.GL_TEXTURE_2D, name, GL.GL_NEAREST)
                GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_R32F, columns, rows, 0, GL.GL_RED, GL.GL_FLOAT, heights)
            elif changed is not None:
                first, last = changed
                GL.glTexSubImage2D(GL.GL_TEXTURE_2D, 0, 0, first, columns, last - first, GL.GL_RED, GL.GL_FLOAT,
                                   np.ascontiguousarray(heights[first:last]))
        triangles, normals, key = self.removal.surface()
        if self.new_grids or key != self.surface_key:
            self.surface_key = key
            # per vertex its point and its normal
            vertices = np.hstack((triangles.reshape(-1, 3), normals.reshape(-1, 3))).astype(np.float32)
            self.surface_count = len(vertices)
            GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self.stock_buffer)
            GL.glBufferData(GL.GL_ARRAY_BUFFER, vertices.nbytes, vertices, GL.GL_DYNAMIC_DRAW)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self.buffer)
        if self.new_grids:
            self.new_grids = False
            vertices = [np.zeros((0, 6), dtype=np.float32)]
            self.strips = []
            first = 0
            for height_map in maps:
                columns = len(height_map.xs)
                strip = np.zeros((2 * columns, 6), dtype=np.float32)
                strip[0::2, 0] = strip[1::2, 0] = np.arange(columns)
                strip[0::2, 1] = 1
                vertices.append(strip)
                self.strips.append((first, len(strip)))
                first += len(strip)
            vertices = np.vstack(vertices)
            if len(vertices): # only the finished shapes, no map
                GL.glBufferData(GL.GL_ARRAY_BUFFER, vertices.nbytes, vertices, GL.GL_STATIC_DRAW)

    def paint_cover(self):
        # the milled surfaces alone, their sides towards the camera, a little further back
        cells = [max(np.ptp(m.xs) / (len(m.xs) - 1), np.ptp(m.ys) / (len(m.ys) - 1)) for m in self.removal.maps]
        self.paint(max(COVER_BACK, 1.5 * float(max(cells, default=0)))) # their walls are stairs of this size

    def paint(self, cover = None):
        # cover: only what paint_cover() needs, this far back
        if self.removal is None:
            return
        removal, maps = self.removal, self.removal.maps
        program, places = self.program(len(maps))
        self.prepare()
        self.setupGLState()
        GL.glUseProgram(program)

        def place(name):
            if name not in places:
                places[name] = GL.glGetUniformLocation(program, name)
            return places[name]

        GL.glUniformMatrix4fv(place("u_mvp"), 1, False, np.array((self.mvpMatrix() if cover is None else pushed_back(self, cover)).data(), dtype=np.float32))
        GL.glUniform3f(place("u_low"), *removal.low.tolist())
        GL.glUniform3f(place("u_high"), *removal.high.tolist())
        stock = removal.stock
        if stock.axis() is None:
            GL.glUniform1i(place("u_axis"), -1)
        else:
            axis, across, center, radii = stock.ellipse()
            GL.glUniform1i(place("u_axis"), axis)
            GL.glUniform2i(place("u_across"), *across)
            GL.glUniform2f(place("u_center"), *map(float, center))
            GL.glUniform2f(place("u_radii"), *map(float, radii))
        GL.glUniform1f(place("u_ambient"), self.ambient)
        for name, value in self.look.items():
            GL.glUniform3f(place(name), *map(float, value))
        grids = []
        for k, height_map in enumerate(maps):
            xs, ys = height_map.xs, height_map.ys
            grids.append((float(xs[0]), float(ys[0]), float(xs[-1] - xs[0]) / (len(xs) - 1), float(ys[-1] - ys[0]) / (len(ys) - 1)))
            GL.glUniform1i(place(f"u_maps[{k}]"), k)
            GL.glUniformMatrix3fv(place(f"u_rotations[{k}]"), 1, True, height_map.rotation.astype(np.float32))
            GL.glUniform4f(place(f"u_grids[{k}]"), *grids[-1])
        def attributes(buffer):
            GL.glBindBuffer(GL.GL_ARRAY_BUFFER, buffer)
            GL.glVertexAttribPointer(0, 3, GL.GL_FLOAT, False, 24, ctypes.c_void_p(0))
            GL.glVertexAttribPointer(1, 3, GL.GL_FLOAT, False, 24, ctypes.c_void_p(12))
        GL.glEnableVertexAttribArray(0)
        GL.glEnableVertexAttribArray(1)
        # the edges between the maps come from the pixels left out: checked per sample, else they would be jagged
        smooth = cover is None and QOpenGLContext.currentContext().format().version() >= (4, 0)
        if cover is not None:
            GL.glEnable(GL.GL_CULL_FACE)
        if smooth:
            GL.glEnable(GL.GL_SAMPLE_SHADING)
            GL.glMinSampleShading(1.0)
        # the outside of the stock
        GL.glUniform1i(place("u_block"), 1)
        GL.glUniform1i(place("u_map"), -1)
        GL.glUniform1i(place("u_heights"), 0)
        attributes(self.stock_buffer)
        if cover is None:
            GL.glDrawArrays(GL.GL_TRIANGLES, 0, self.surface_count)
        attributes(self.buffer)
        # the surface of each map
        GL.glUniform1i(place("u_block"), 0)
        for k, height_map in enumerate(maps):
            if height_map.untouched():
                continue
            GL.glUniform1i(place("u_map"), k)
            GL.glUniform1i(place("u_heights"), k)
            GL.glUniformMatrix3fv(place("u_rotation"), 1, True, height_map.rotation.astype(np.float32))
            GL.glUniform2f(place("u_origin"), *grids[k][:2])
            GL.glUniform2f(place("u_cell"), *grids[k][2:])
            GL.glUniform1f(place("u_top"), height_map.top)
            GL.glUniform1f(place("u_bottom"), height_map.bottom)
            GL.glDrawArraysInstanced(GL.GL_TRIANGLE_STRIP, *self.strips[k], len(height_map.ys) - 1)
        if smooth:
            GL.glDisable(GL.GL_SAMPLE_SHADING)
        if cover is not None:
            GL.glDisable(GL.GL_CULL_FACE)
        GL.glDisableVertexAttribArray(0)
        GL.glDisableVertexAttribArray(1)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, 0)
        for unit in reversed(range(len(maps))):
            GL.glActiveTexture(GL.GL_TEXTURE0 + unit)
            GL.glBindTexture(GL.GL_TEXTURE_2D, 0)
        GL.glUseProgram(0)
