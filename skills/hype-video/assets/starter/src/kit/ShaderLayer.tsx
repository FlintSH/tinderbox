import { useLayoutEffect, useMemo, useRef } from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";

const VERTEX = "attribute vec2 p; void main() { gl_Position = vec4(p, 0., 1.); }";
const HEAD = /* glsl */ `
precision highp float;
uniform float time;      // seconds
uniform vec2 resolution; // drawing pixels
float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
`;
/** Breaks up 8-bit steps in dark gradients. */
const TAIL = /* glsl */ `
void main() {
  vec2 uv = gl_FragCoord.xy / resolution;
  vec3 c = shade(uv);
  c += (hash(gl_FragCoord.xy + time) + hash(gl_FragCoord.xy - time - 7.) - 1.) / 255.;
  gl_FragColor = vec4(c, 1.);
}`;

/**
 * Full-frame fragment shader. Pass GLSL that defines `vec3 shade(vec2 uv)`.
 * It runs on the CPU here, so soft images should use `divide` 2 or 4: they are
 * drawn smaller and scaled up, which costs a fraction of the time.
 */
export const ShaderLayer: React.FC<{ glsl: string; divide?: 1 | 2 | 4; style?: React.CSSProperties }> = ({ glsl, divide = 2, style }) => {
  const ref = useRef<HTMLCanvasElement>(null);
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const ratio = (typeof window === "undefined" ? 1 : window.devicePixelRatio) / divide;

  const setup = useMemo(
    () => (canvas: HTMLCanvasElement) => {
      const gl = canvas.getContext("webgl", { preserveDrawingBuffer: true, antialias: false, alpha: false });
      if (!gl) throw new Error("No WebGL. Render with --gl unset, swangle, angle-egl or vulkan.");
      const program = gl.createProgram();
      const compile = (type: number, source: string) => {
        const shader = gl.createShader(type);
        if (!shader) throw new Error("No shader");
        gl.shaderSource(shader, source);
        gl.compileShader(shader);
        if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(shader) ?? "Shader error");
        gl.attachShader(program, shader);
      };
      compile(gl.VERTEX_SHADER, VERTEX);
      compile(gl.FRAGMENT_SHADER, HEAD + glsl + TAIL);
      gl.linkProgram(program);
      gl.useProgram(program);
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
      const position = gl.getAttribLocation(program, "p");
      gl.enableVertexAttribArray(position);
      gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);
      const time = gl.getUniformLocation(program, "time");
      const resolution = gl.getUniformLocation(program, "resolution");
      return (seconds: number) => {
        gl.viewport(0, 0, canvas.width, canvas.height);
        gl.uniform1f(time, seconds);
        gl.uniform2f(resolution, canvas.width, canvas.height);
        gl.drawArrays(gl.TRIANGLES, 0, 3);
      };
    },
    [glsl],
  );

  const paint = useRef<{ setup: typeof setup; draw: (seconds: number) => void } | null>(null);
  useLayoutEffect(() => {
    if (!ref.current) return;
    if (paint.current?.setup !== setup) paint.current = { setup, draw: setup(ref.current) };
    paint.current.draw(frame / fps);
  }, [setup, frame, fps]);

  return (
    <AbsoluteFill style={style}>
      <canvas ref={ref} width={Math.round(width * ratio)} height={Math.round(height * ratio)} style={{ width, height }} />
    </AbsoluteFill>
  );
};
