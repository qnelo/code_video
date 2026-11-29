/**
 * Plantilla de video generado por código con Three.js (WebGL).
 *
 * Copia esta carpeta a proyectos/<nombre> y edita setup() / draw(). Se renderiza con:
 *   ./preview.sh proyectos/<nombre>                   -> vista previa en vivo
 *   ./render.sh proyectos/<nombre> --cuadro 0,45,90   -> render/cuadro-0.png, ...
 *   ./render.sh proyectos/<nombre>                    -> render/video.mp4
 */
import * as THREE from "three";

export const CONFIG = {
  modo: "three" as const,
  fps: 30,
  segundos: 4,
  ancho: 1920,
  alto: 1080,
  formato: "mp4" as const,
  fondo: "#090d16",
};

interface ContextoSetup {
  renderer: THREE.WebGLRenderer;
  ancho: number;
  alto: number;
}

interface EstadoEscena {
  renderer: THREE.WebGLRenderer;
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  cubo: THREE.Mesh;
}

export function setup({ renderer, ancho, alto }: ContextoSetup): EstadoEscena {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(CONFIG.fondo);

  const camera = new THREE.PerspectiveCamera(45, ancho / alto, 0.1, 100);
  camera.position.set(0, 1.4, 5.2);
  camera.lookAt(0, 0, 0);

  const luzSol = new THREE.DirectionalLight(0xffffff, 2.8);
  luzSol.position.set(4, 6, 5);
  scene.add(luzSol);
  scene.add(new THREE.AmbientLight(0x64748b, 0.8));

  const cubo = new THREE.Mesh(
    new THREE.BoxGeometry(1.8, 1.8, 1.8),
    new THREE.MeshStandardMaterial({
      color: 0x38bdf8,
      roughness: 0.28,
      metalness: 0.15,
    }),
  );
  scene.add(cubo);

  return { renderer, scene, camera, cubo };
}

export function draw(
  estado: EstadoEscena,
  _frameNumber: number,
  progress: number,
) {
  const angulo = progress * Math.PI * 2;
  estado.cubo.rotation.set(0.35, angulo, 0.25);
  estado.renderer.render(estado.scene, estado.camera);
}
