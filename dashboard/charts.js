"use strict";

// 图表只绘制已发布汇总值。坐标、颜色和格式在这里统一。
const chartColors = {
  Train: "#64748B", Valid: "#2563EB", OOT: "#734BC2",
  blue: "#2563EB", slate: "#64748B", indigo: "#5346A5",
  Pass: "#059669", Review: "#D97706", Reject: "#DC2626"
};
const svgNS = "http://www.w3.org/2000/svg";
function svgNode(tag, attributes = {}, content) {
  const element = document.createElementNS(svgNS, tag);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  if (content !== undefined) element.textContent = content;
  return element;
}
function plotFrame(label, series) {
  const frame = document.createElement("figure");
  frame.className = "plot";
  frame.setAttribute("aria-label", label);
  if (series.length > 1) {
    const legend = document.createElement("figcaption");
    legend.className = "legend";
    for (const {name, color, dashed} of series) {
      const item = document.createElement("span"), swatch = document.createElement("i");
      swatch.style.setProperty("--series", color);
      if (dashed) swatch.className = "dashed";
      item.append(swatch, name);
      legend.append(item);
    }
    frame.append(legend);
  }
  const tooltip = document.createElement("div");
  tooltip.className = "plot-tooltip";
  tooltip.setAttribute("role", "tooltip");
  tooltip.hidden = true;
  frame.append(tooltip);
  return {frame, tooltip};
}
function plotMark(element, label, frame, tooltip) {
  element.classList.add("plot-mark");
  element.setAttribute("tabindex", "0");
  element.setAttribute("role", "img");
  element.setAttribute("aria-label", label);
  element.append(svgNode("title", {}, label));
  function show() {
    const box = element.getBoundingClientRect(), parent = frame.getBoundingClientRect();
    tooltip.textContent = label;
    tooltip.hidden = false;
    const left = Math.max(4, Math.min(box.left + box.width / 2 - parent.left - tooltip.offsetWidth / 2,
      parent.width - tooltip.offsetWidth - 4));
    tooltip.style.left = left + "px";
    tooltip.style.top = Math.max(0, box.top - parent.top - tooltip.offsetHeight - 8) + "px";
  }
  element.addEventListener("pointerenter", show);
  element.addEventListener("pointerleave", () => { tooltip.hidden = true; });
  element.addEventListener("focus", show);
  element.addEventListener("blur", () => { tooltip.hidden = true; });
  element.addEventListener("keydown", event => { if (event.key === "Escape") tooltip.hidden = true; });
}

// 横向图使用可伸缩的单行 SVG，使长标签、数值和单位在窄屏仍可阅读。
function bars(label, categories, series, format, {max, min = 0, guide, guides, scaleFormat = format} = {}) {
  const {frame, tooltip} = plotFrame(label, series);
  frame.classList.add("bar-plot");
  const upper = max ?? Math.max(.00001, ...series.flatMap(item => item.values));
  const position = value => 100 * (value - min) / (upper - min);
  const zero = position(0);
  categories.forEach((category, index) => {
    const group = document.createElement("div");
    group.className = "bar-group";
    const title = document.createElement("span");
    title.className = "bar-label";
    title.textContent = category;
    group.append(title);
    const lines = document.createElement("div");
    lines.className = "bar-lines";
    for (const entry of series) {
      const value = entry.values[index];
      if (!Number.isFinite(value)) continue;
      const row = document.createElement("div"), number = document.createElement("strong");
      row.className = "bar-line";
      number.textContent = format(value);
      const plot = svgNode("svg", {viewBox:"0 0 100 12", preserveAspectRatio:"none", class:"bar-track"});
      const color = entry.colors?.[index] ?? entry.color;
      const mark = value === 0
        ? svgNode("line", {x1:zero, x2:zero, y1:0, y2:12, stroke:color, "stroke-width":2,
          "vector-effect":"non-scaling-stroke"})
        : svgNode("rect", {x:Math.min(zero, position(value)), y:0, height:12,
          width:Math.abs(position(value) - zero), fill:color});
      if (min < 0) plot.append(svgNode("line", {x1:zero, x2:zero, y1:0, y2:12, class:"plot-guide"}));
      plotMark(mark, [category, series.length > 1 ? entry.name : "", format(value)].filter(Boolean).join(" · "), frame, tooltip);
      plot.append(mark);
      const limit = guides?.[index] ?? guide;
      if (limit !== undefined) {
        const x = position(limit);
        plot.append(svgNode("line", {x1:x, x2:x, y1:0, y2:12, class:"plot-guide"}));
      }
      row.append(plot, number);
      lines.append(row);
    }
    group.append(lines);
    frame.append(group);
  });
  const scale = document.createElement("div");
  scale.className = "plot-scale";
  scale.textContent = [scaleFormat(min), scaleFormat(upper)].join(" – ");
  if (guide !== undefined) scale.textContent += " · 参考线 " + scaleFormat(guide);
  frame.append(scale);
  return frame;
}

function linePlot(label, categories, series, format, max, scaleFormat = format) {
  const {frame, tooltip} = plotFrame(label, series);
  const plot = svgNode("svg", {viewBox:"0 0 480 218", class:"line-plot"});
  const left = 61, right = 451, top = 19, bottom = 178;
  const x = i => left + (right - left) * i / Math.max(categories.length - 1, 1);
  const y = value => bottom - value / max * (bottom - top);
  for (let i = 0; i <= 4; i++) {
    const value = max * i / 4, level = y(value);
    plot.append(svgNode("line", {x1:left, x2:right, y1:level, y2:level, class:"plot-grid"}),
      svgNode("text", {x:left - 9, y:level + 4, "text-anchor":"end"}, scaleFormat(value)));
  }
  categories.forEach((category, i) => {
    plot.append(svgNode("text", {x:x(i), y:bottom + 24, "text-anchor":"middle"}, category));
  });
  for (const {name, color, values, dashed} of series) {
    const points = values.map((value, i) => [x(i), y(value)]);
    plot.append(svgNode("polyline", {points:points.map(point => point.join(",")).join(" "),
      fill:"none", stroke:color, "stroke-dasharray":dashed ? "5 5" : "", class:"plot-line"}));
    points.forEach(([cx, cy], index) => {
      const point = svgNode("circle", {cx, cy, r:5, fill:color});
      plotMark(point, categories[index] + " · " + name + " · " + format(values[index]), frame, tooltip);
      plot.append(point);
    });
  }
  frame.append(plot);
  return frame;
}
