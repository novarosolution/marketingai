"use client";

import { useEffect, useRef } from "react";
import * as THREE from "three";
import { cn } from "@/lib/cn";
import { usePrefersReducedMotion } from "@/hooks/use-prefers-reduced-motion";

const PARTICLE_COUNT = 48;
const CONNECT_DIST = 14;

/** Subtle Three.js ambient — intended for chrome (sidebar) only, not data areas. */
export function ParticleBackground({ className }: { className?: string }) {
  const containerRef = useRef<HTMLDivElement>(null);
  const reducedMotion = usePrefersReducedMotion();

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const w = container.clientWidth;
    const h = container.clientHeight;

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(60, w / h, 0.1, 1000);
    camera.position.z = 48;

    const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
    renderer.setSize(w, h);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setClearColor(0x000000, 0);
    container.appendChild(renderer.domElement);

    const positions = new Float32Array(PARTICLE_COUNT * 3);
    for (let i = 0; i < PARTICLE_COUNT * 3; i++) {
      positions[i] = (Math.random() - 0.5) * 80;
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));

    const material = new THREE.PointsMaterial({
      color: 0x8578f2,
      size: 0.28,
      transparent: true,
      opacity: 0.35,
    });
    const particles = new THREE.Points(geometry, material);
    scene.add(particles);

    const lineGeo = new THREE.BufferGeometry();
    const linePositions = new Float32Array(PARTICLE_COUNT * PARTICLE_COUNT * 3);
    lineGeo.setAttribute("position", new THREE.BufferAttribute(linePositions, 3));
    const lineMat = new THREE.LineBasicMaterial({
      color: 0x34d4f5,
      transparent: true,
      opacity: 0.035,
    });
    const lines = new THREE.LineSegments(lineGeo, lineMat);
    scene.add(lines);

    const icoGeo = new THREE.IcosahedronGeometry(6, 0);
    const icoMat = new THREE.MeshBasicMaterial({
      color: 0x34d4f5,
      wireframe: true,
      transparent: true,
      opacity: 0.06,
    });
    const icosahedron = new THREE.Mesh(icoGeo, icoMat);
    icosahedron.position.set(22, -8, -10);
    scene.add(icosahedron);

    let frameId = 0;
    const animate = () => {
      frameId = requestAnimationFrame(animate);
      if (!reducedMotion) {
        particles.rotation.y += 0.0003;
        particles.rotation.x += 0.0001;
        icosahedron.rotation.x += 0.003;
        icosahedron.rotation.y += 0.005;

        const pos = geometry.attributes.position.array as Float32Array;
        const lp = lineGeo.attributes.position.array as Float32Array;
        let idx = 0;
        for (let i = 0; i < PARTICLE_COUNT; i++) {
          for (let j = i + 1; j < PARTICLE_COUNT; j++) {
            const dx = pos[i * 3] - pos[j * 3];
            const dy = pos[i * 3 + 1] - pos[j * 3 + 1];
            const dz = pos[i * 3 + 2] - pos[j * 3 + 2];
            const dist = Math.sqrt(dx * dx + dy * dy + dz * dz);
            if (dist < CONNECT_DIST) {
              lp[idx++] = pos[i * 3];
              lp[idx++] = pos[i * 3 + 1];
              lp[idx++] = pos[i * 3 + 2];
              lp[idx++] = pos[j * 3];
              lp[idx++] = pos[j * 3 + 1];
              lp[idx++] = pos[j * 3 + 2];
            }
          }
        }
        lineGeo.setDrawRange(0, idx / 3);
        lineGeo.attributes.position.needsUpdate = true;
      }
      renderer.render(scene, camera);
    };
    animate();

    const onResize = () => {
      const nw = container.clientWidth;
      const nh = container.clientHeight;
      camera.aspect = nw / nh;
      camera.updateProjectionMatrix();
      renderer.setSize(nw, nh);
    };
    window.addEventListener("resize", onResize);

    return () => {
      cancelAnimationFrame(frameId);
      window.removeEventListener("resize", onResize);
      renderer.dispose();
      geometry.dispose();
      material.dispose();
      lineGeo.dispose();
      lineMat.dispose();
      icoGeo.dispose();
      icoMat.dispose();
      container.removeChild(renderer.domElement);
    };
  }, [reducedMotion]);

  return (
    <div
      ref={containerRef}
      className={cn("pointer-events-none absolute inset-0 overflow-hidden", className)}
      aria-hidden
    />
  );
}
