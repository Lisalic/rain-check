// The map projection the bundled shapes were drawn with: Albers equal-area conic, scale 1300, on 975 by 610.
const rad = Math.PI / 180, s1 = Math.sin(29.5 * rad), n = (s1 + Math.sin(45.5 * rad)) / 2, c = 1 + s1 * (2 * n - s1), r0 = Math.sqrt(c) / n;
const raw = (lon: number, lat: number) => { const r = Math.sqrt(c - 2 * n * Math.sin(lat * rad)) / n, a = n * lon * rad; return [r * Math.sin(a), r0 - r * Math.cos(a)]; };
const [cx, cy] = raw(-0.6, 38.7);
export const project = (lat: number, lon: number): [number, number] => { const [x, y] = raw(lon + 96, lat); return [487.5 + 1300 * (x - cx), 305 - 1300 * (y - cy)]; };
export const unproject = (X: number, Y: number): [number, number] => {
  const x = (X - 487.5) / 1300 + cx, y = r0 - (cy - (Y - 305) / 1300);
  return [Math.asin((c - (x * x + y * y) * n * n) / (2 * n)) / rad, Math.atan2(x, y) / n / rad - 96];
};
