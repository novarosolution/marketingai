/** Download tabular chart data as CSV. */
export function downloadChartCsv(
  rows: { label: string; value: number | string }[],
  filename: string
) {
  const header = "Label,Value\n";
  const body = rows
    .map((r) => `"${String(r.label).replace(/"/g, '""')}",${r.value}`)
    .join("\n");
  const blob = new Blob([header + body], { type: "text/csv;charset=utf-8" });
  triggerDownload(blob, filename.endsWith(".csv") ? filename : `${filename}.csv`);
}

/** Export SVG inside a chart container as PNG. */
export function downloadChartPng(container: HTMLElement | null, filename: string) {
  if (!container) return;
  const svg = container.querySelector("svg");
  if (!svg) return;

  const clone = svg.cloneNode(true) as SVGSVGElement;
  const bbox = svg.getBoundingClientRect();
  clone.setAttribute("width", String(bbox.width));
  clone.setAttribute("height", String(bbox.height));

  const svgData = new XMLSerializer().serializeToString(clone);
  const svgBlob = new Blob([svgData], { type: "image/svg+xml;charset=utf-8" });
  const url = URL.createObjectURL(svgBlob);
  const img = new Image();

  img.onload = () => {
    const scale = 2;
    const canvas = document.createElement("canvas");
    canvas.width = bbox.width * scale;
    canvas.height = bbox.height * scale;
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      URL.revokeObjectURL(url);
      return;
    }
    ctx.fillStyle = getComputedStyle(document.documentElement)
      .getPropertyValue("--surface-card")
      .trim() || "#0A1222";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.scale(scale, scale);
    ctx.drawImage(img, 0, 0);
    canvas.toBlob((blob) => {
      if (blob) triggerDownload(blob, filename.endsWith(".png") ? filename : `${filename}.png`);
      URL.revokeObjectURL(url);
    });
  };
  img.onerror = () => URL.revokeObjectURL(url);
  img.src = url;
}

function triggerDownload(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

/** Align prior-period series to current dates by index for overlay charts. */
export function alignPriorSeries(
  current: { date: string; value: number }[],
  prior: { date: string; value: number }[]
): { date: string; value: number }[] {
  return current.map((point, i) => ({
    date: point.date,
    value: prior[i]?.value ?? 0,
  }));
}
