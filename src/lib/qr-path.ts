/** QR quiet zone in modules; the QR specification requires four for reliable scanning. */
export const QR_QUIET_ZONE = 4;

/**
 * Converts the server's QR module rows ("1" dark, "0" light) into an SVG path and the
 * side length of the square viewBox including the quiet zone. Only "1" cells are drawn,
 * so nothing from the server is interpreted as markup.
 */
export function qrPath(modules: string[]): { size: number; path: string } {
  const size = modules.length + QR_QUIET_ZONE * 2;
  const path = modules.flatMap((row, y) => [...row].map((cell, x) =>
    cell === "1" ? `M${x + QR_QUIET_ZONE} ${y + QR_QUIET_ZONE}h1v1h-1z` : "")).join("");
  return { size, path };
}
