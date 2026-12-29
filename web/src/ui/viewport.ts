export interface ViewBox {
  x: number;
  y: number;
  w: number;
  h: number;
}

/**
 * Two-finger pinch to zoom, and pan with the same gesture, for touch screens.
 * Attach it before any other pointer listeners on the same element: while a pinch is in progress it swallows
 * the events so the drag handlers never see them.
 */
export function attachPinchZoom(root: SVGSVGElement, get: () => ViewBox, set: (v: ViewBox) => void, onStart: () => void): void {
  const pts = new Map<number, { x: number; y: number }>();
  let pinching = false;
  let swallow = false;
  let start: { dist: number; sceneX: number; sceneY: number; view: ViewBox } | null = null;

  const scale = (v: ViewBox, r: DOMRect): number => Math.max(v.w / r.width, v.h / r.height);
  const toScene = (cx: number, cy: number, v: ViewBox): [number, number] => {
    const r = root.getBoundingClientRect();
    const s = scale(v, r);
    const offX = (r.width - v.w / s) / 2;
    const offY = (r.height - v.h / s) / 2;
    return [v.x + (cx - r.left - offX) * s, v.y + (cy - r.top - offY) * s];
  };

  root.addEventListener('pointerdown', (e) => {
    if (e.pointerType !== 'touch') return;
    pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pts.size === 2) {
      onStart();
      pinching = true;
      swallow = true;
      const [a, b] = [...pts.values()] as [{ x: number; y: number }, { x: number; y: number }];
      const v = get();
      const [sx, sy] = toScene((a.x + b.x) / 2, (a.y + b.y) / 2, v);
      start = { dist: Math.max(1, Math.hypot(a.x - b.x, a.y - b.y)), sceneX: sx, sceneY: sy, view: v };
    }
    if (pinching || swallow) e.stopImmediatePropagation();
  });

  root.addEventListener('pointermove', (e) => {
    if (e.pointerType !== 'touch' || !pts.has(e.pointerId)) return;
    pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pinching && start && pts.size >= 2) {
      const [a, b] = [...pts.values()] as [{ x: number; y: number }, { x: number; y: number }];
      const dist = Math.max(1, Math.hypot(a.x - b.x, a.y - b.y));
      const k = Math.min(50, Math.max(0.02, start.dist / dist));
      const r = root.getBoundingClientRect();
      const w = start.view.w * k;
      const h = start.view.h * k;
      const s = Math.max(w / r.width, h / r.height);
      const offX = (r.width - w / s) / 2;
      const offY = (r.height - h / s) / 2;
      const mx = (a.x + b.x) / 2;
      const my = (a.y + b.y) / 2;
      set({ x: start.sceneX - (mx - r.left - offX) * s, y: start.sceneY - (my - r.top - offY) * s, w, h });
    }
    if (pinching || swallow) e.stopImmediatePropagation();
  });

  const lift = (e: PointerEvent): void => {
    if (e.pointerType !== 'touch') return;
    const wasSwallowing = pinching || swallow;
    pts.delete(e.pointerId);
    if (pts.size < 2) pinching = false;
    if (pts.size === 0) swallow = false;
    if (wasSwallowing) e.stopImmediatePropagation();
  };
  root.addEventListener('pointerup', lift);
  root.addEventListener('pointercancel', lift);
}
