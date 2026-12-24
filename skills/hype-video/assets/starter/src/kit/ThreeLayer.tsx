import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { AbsoluteFill, cancelRender, continueRender, delayRender, useCurrentFrame, useVideoConfig } from "remotion";
import * as THREE from "three";
import { H, W } from "./layout";

export type Stage = {
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera | THREE.OrthographicCamera;
  /** Puts everything in place for a fractional frame. It must depend on nothing else. */
  update: (frame: number) => void;
};
export type Size = { width: number; height: number; ratio: number };
/** Must be stable between renders: define it outside the component, or memoise it. */
export type CreateStage = (size: Size) => Stage | Promise<Stage>;

const VERTEX = "void main() { gl_Position = vec4(position.xy, 0., 1.); }";
/** Adds four pictures in one pass. */
const ADD = `uniform sampler2D a, b, c, d; uniform vec4 weight;
void main() { ivec2 p = ivec2(gl_FragCoord.xy);
  gl_FragColor = texelFetch(a, p, 0) * weight.x + texelFetch(b, p, 0) * weight.y + texelFetch(c, p, 0) * weight.z + texelFetch(d, p, 0) * weight.w; }`;
const SHOW = `uniform sampler2D map;
vec3 srgb(vec3 c) { return mix(c * 12.92, 1.055 * pow(max(c, 0.), vec3(1. / 2.4)) - .055, step(.0031308, c)); }
void main() { vec4 c = texelFetch(map, ivec2(gl_FragCoord.xy), 0); vec3 straight = c.a > 0. ? c.rgb / c.a : vec3(0.); gl_FragColor = vec4(srgb(straight) * c.a, c.a); }`;
/** Spreads any number of points evenly between 0 and 1. */
const radical = (i: number) => {
  let r = 0, b = 0.5;
  for (; i > 0; i >>= 1, b /= 2) if (i & 1) r += b;
  return r;
};

/**
 * A three.js layer as a pure function of the frame, made for machines without a graphics card. Every sample is drawn at its
 * own time and at its own place inside the pixel, so the same samples blur the movement and smooth the edges. (Multisampling
 * and half float pictures on top of that look the same and took eight times as long in software.)
 *
 * `samples`: 0 draws nothing, 1 is the exact frame with hard edges, 8 to 16 for things that move. Give a function to spend
 * them only where something moves. The shutter opens on the frame. The background is transparent, so page elements can sit
 * under and over it.
 */
export const ThreeLayer: React.FC<{ create: CreateStage; samples?: number | ((frame: number) => number); shutter?: number; style?: React.CSSProperties }> = ({ create, samples = 8, shutter = 0.5, style }) => {
  const ref = useRef<HTMLCanvasElement>(null);
  const empty = useRef(true);
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const ratio = typeof window === "undefined" ? 1 : window.devicePixelRatio;
  const [draw, setDraw] = useState<((frame: number, samples: number, shutter: number) => void) | null>(null);
  const [handle] = useState(() => delayRender("three.js stage", { timeoutInMilliseconds: 90000 }));

  useEffect(() => {
    let gone = false;
    let free = () => {};
    (async () => {
      const canvas = ref.current;
      if (!canvas) return;
      const w = Math.round(width * ratio), h = Math.round(height * ratio);
      const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: true, premultipliedAlpha: true, preserveDrawingBuffer: true });
      renderer.setPixelRatio(1);
      renderer.setSize(w, h, false);
      renderer.setClearColor(0x000000, 0);
      renderer.autoClear = false;
      const near = { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter } as const;
      const one = [0, 1, 2, 3].map(() => new THREE.WebGLRenderTarget(w, h, { colorSpace: THREE.SRGBColorSpace, ...near }));
      const sum = new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, depthBuffer: false, ...near });
      const flat = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
      const quad = new THREE.PlaneGeometry(2, 2);
      const weight = new THREE.Vector4();
      const add = new THREE.ShaderMaterial({ vertexShader: VERTEX, fragmentShader: ADD, uniforms: { a: { value: one[0]!.texture }, b: { value: one[1]!.texture }, c: { value: one[2]!.texture }, d: { value: one[3]!.texture }, weight: { value: weight } }, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneFactor, depthTest: false, depthWrite: false, transparent: true });
      const show = new THREE.ShaderMaterial({ vertexShader: VERTEX, fragmentShader: SHOW, uniforms: { map: { value: sum.texture } }, blending: THREE.NoBlending, depthTest: false, depthWrite: false });
      const addScene = new THREE.Scene().add(new THREE.Mesh(quad, add));
      const showScene = new THREE.Scene().add(new THREE.Mesh(quad, show));
      const stage = await create({ width, height, ratio });
      free = () => [...one, sum, quad, add, show, renderer].forEach((x) => x.dispose());
      if (gone) return free();
      setDraw(() => (f: number, n: number, open: number) => {
        renderer.setRenderTarget(sum);
        renderer.clear();
        for (let i = 0; i < n; i++) {
          stage.update(n === 1 ? f : f + ((i + 0.5) / n) * open);
          if (n === 1) stage.camera.clearViewOffset();
          else stage.camera.setViewOffset(w, h, radical(i + 1) - 0.5, ((i * 0.618034 + 0.5) % 1) - 0.5, w, h);
          renderer.setRenderTarget(one[i % 4]!);
          renderer.clear();
          renderer.render(stage.scene, stage.camera);
          if (i % 4 < 3 && i < n - 1) continue;
          const k = (i % 4) + 1;
          weight.set(1 / n, k > 1 ? 1 / n : 0, k > 2 ? 1 / n : 0, k > 3 ? 1 / n : 0);
          renderer.setRenderTarget(sum);
          renderer.render(addScene, flat);
        }
        renderer.setRenderTarget(null);
        renderer.clear();
        if (n > 0) renderer.render(showScene, flat);
      });
    })().catch((e) => cancelRender(e));
    return () => {
      gone = true;
      free();
    };
  }, [create, width, height, ratio]);

  const n = Math.max(0, Math.round(typeof samples === "function" ? samples(frame) : samples));
  useLayoutEffect(() => {
    if (!draw) return;
    if (n > 0 || !empty.current) draw(frame, n, shutter);
    empty.current = n === 0;
    continueRender(handle);
  }, [draw, frame, n, shutter, handle]);

  return (
    <AbsoluteFill style={style}>
      <canvas ref={ref} style={{ width, height }} />
    </AbsoluteFill>
  );
};

/**
 * A camera that shows the plane z = 0 exactly the way the page does: one unit is one pixel.
 * Put things at `new Vector3(...world(x, y, z))` with page coordinates, z towards the viewer.
 */
export const pageCamera = (width: number, height: number, fov = 30) => {
  const camera = new THREE.PerspectiveCamera(fov, width / height, 10, 20000);
  camera.position.set(0, 0, height / 2 / Math.tan(((fov / 2) * Math.PI) / 180));
  camera.lookAt(0, 0, 0);
  return camera;
};
export const world = (x: number, y: number, z = 0): [number, number, number] => [x - W / 2, H / 2 - y, z];

export const loadTexture = (url: string) =>
  new Promise<THREE.Texture>((resolve, reject) => {
    new THREE.TextureLoader().load(url, (t) => {
      t.colorSpace = THREE.SRGBColorSpace;
      resolve(t);
    }, undefined, () => reject(new Error(`Could not load ${url}`)));
  });
