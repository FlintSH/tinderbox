import * as THREE from "three";
import { clamp } from "../../ease";
import { H, W } from "../../kit/layout";
import { seeded } from "../../kit/random";
import type { CreateStage } from "../../kit/ThreeLayer";
import { toneOf } from "../../kit/tiles";
import { color } from "../../theme";
import { DIM } from "../Turn";
import { GONE, MAP, ME } from "../sample";

/**
 * Blocks that fall towards the camera, as a pure function of the frame: no physics engine, no state, every frame can be
 * drawn alone. If blocks should really hit each other, let a physics engine work it out once, write one pose a frame to
 * a file and read that here.
 */
export const FALLEN = 92;
/** At z = 0 one unit is one page pixel, whatever the lens. A wide one makes things grow fast as they come closer. */
const FOV = 50, EYE = H / 2 / Math.tan((FOV * Math.PI) / 360);

const VERTEX = /* glsl */ `
attribute vec3 tone; varying vec3 c;
void main() {
  mat3 m = mat3(instanceMatrix);
  vec3 n = normalize(m * (normal / vec3(dot(m[0], m[0]), dot(m[1], m[1]), dot(m[2], m[2]))));
  // One light and no gradient: a side that faces us keeps its exact colour.
  c = tone * (.12 + .88 * clamp(dot(n, vec3(-.28, .36, .89)) / .89, 0., 1.12));
  gl_Position = projectionMatrix * viewMatrix * modelMatrix * instanceMatrix * vec4(position, 1.);
}`;
const FRAGMENT = "varying vec3 c; void main() { gl_FragColor = vec4(c, 1.); }";

export const createFall: CreateStage = () => {
  const camera = new THREE.PerspectiveCamera(FOV, W / H, 10, 20000);
  camera.position.z = EYE;
  const geometry = new THREE.BoxGeometry(1, 1, 1);
  const dark = new THREE.Color(color.bg);
  const tones = GONE.map((_, i) => new THREE.Color(i === ME ? "#ffffff" : toneOf(color.beforeTones, i)));
  const tone = new THREE.InstancedBufferAttribute(new Float32Array(tones.length * 3), 3);
  geometry.setAttribute("tone", tone);
  const mesh = new THREE.InstancedMesh(geometry, new THREE.ShaderMaterial({ vertexShader: VERTEX, fragmentShader: FRAGMENT }), GONE.length);
  mesh.frustumCulled = false;
  const random = seeded(21);
  const paths = GONE.map((t, i) => {
    const weight = Math.sqrt(t.w * t.h), light = 1 / (1 + weight / 90);
    const mine = i === ME;
    return {
      x: MAP.x + t.x + t.w / 2 - W / 2,
      y: H / 2 - (MAP.y + t.y + t.h / 2),
      // It hangs for a moment before it goes, big ones a little longer.
      hold: 2 + random() * 3 + weight / 160,
      v: mine ? [-9, 17, 23] : [(random() - 0.5) * 16 * (0.4 + light), 3 + random() * 9 * light, 5 + random() * 17],
      g: mine ? 0.62 : 0.75 + 0.35 * random(),
      axis: new THREE.Vector3(random() - 0.5, random() - 0.5, (random() - 0.5) * 0.6).normalize(),
      spin: (random() < 0.5 ? -1 : 1) * (mine ? 0.05 : 0.012 + 0.11 * light * random()),
      depth: clamp(weight * 0.5, 8, 60),
    };
  });
  const p = new THREE.Vector3(), q = new THREE.Quaternion(), s = new THREE.Vector3(), m = new THREE.Matrix4(), c = new THREE.Color();
  return {
    scene: new THREE.Scene().add(mesh),
    camera,
    update: (frame) => {
      paths.forEach((a, i) => {
        const t = Math.max(0, frame - a.hold), z = a.v[2]! * t;
        p.set(a.x + a.v[0]! * t, a.y + a.v[1]! * t - (a.g * t * t) / 2, z);
        // Out of sight below, or already behind us.
        if (z > EYE + 200 || p.y < -2600) return mesh.setMatrixAt(i, m.makeScale(0, 0, 0));
        // Seen from the front a tile has no sides. They come out while it leaves the wall.
        const depth = a.depth * clamp(t / 7) + 0.01;
        p.z -= depth / 2;
        mesh.setMatrixAt(i, m.compose(p, q.setFromAxisAngle(a.axis, a.spin * t), s.set(GONE[i]!.w - 1, GONE[i]!.h - 1, depth)));
        // The dimming of the scene before lifts as they let go.
        c.copy(tones[i]!).lerp(dark, DIM * (1 - clamp(frame / 5)));
        tone.setXYZ(i, c.r, c.g, c.b);
      });
      mesh.instanceMatrix.needsUpdate = true;
      tone.needsUpdate = true;
    },
  };
};
