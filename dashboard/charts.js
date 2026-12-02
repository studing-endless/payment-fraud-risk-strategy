"use strict";

// 图表只绘制已发布汇总值。坐标、颜色和格式在这里统一。
const chartColors = {
  Train: "#718096", Valid: "#496EAF", OOT: "#137F83",
  blue: "#137F83", slate: "#718096", indigo: "#6959A1",
  Pass: "#21846A", Review: "#B7791F", Reject: "#BE4D4B"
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
  if (element.namespaceURI !== svgNS) element.title = label;
  else {
    element.setAttribute("role", "img");
    element.append(svgNode("title", {}, label));
  }
  element.setAttribute("aria-label", label);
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

function linePlot(label, categories, series, format, max, scaleFormat = format, {xValues, guide, area = false} = {}) {
  const {frame, tooltip} = plotFrame(label, series);
  const plot = svgNode("svg", {viewBox:"0 0 480 218", class:"line-plot"});
  const left = 61, right = 451, top = 19, bottom = 178;
  const x = i => left + (right - left) * (xValues ? xValues[i] / xValues.at(-1) : i / Math.max(categories.length - 1, 1));
  const y = value => bottom - value / max * (bottom - top);
  for (let i = 0; i <= 4; i++) {
    const value = max * i / 4, level = y(value);
    plot.append(svgNode("line", {x1:left, x2:right, y1:level, y2:level, class:"plot-grid"}),
      svgNode("text", {x:left - 9, y:level + 4, "text-anchor":"end"}, scaleFormat(value)));
  }
  categories.forEach((category, i) => {
    plot.append(svgNode("text", {x:x(i), y:bottom + 24, "text-anchor":"middle"}, category));
  });
  if (guide !== undefined) plot.append(svgNode("line", {x1:left,x2:right,y1:y(guide),y2:y(guide),class:"plot-guide"}));
  for (const {name, color, values, dashed} of series) {
    const points = values.map((value, i) => [x(i), y(value)]);
    if (area) plot.append(svgNode("polygon", {points:[[x(0),bottom],...points,[x(points.length - 1),bottom]]
      .map(point => point.join(",")).join(" "),fill:color,"fill-opacity":.12}));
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


// 每段宽度直接对应同一分母下的份额，细分组也能通过下方列表和键盘读取。
function distributionPlot(label, parts, format) {
  const {frame, tooltip} = plotFrame(label, []);
  frame.classList.add("distribution-plot");
  const plot = svgNode("svg",{viewBox:"0 0 100 10",preserveAspectRatio:"none",class:"distribution-track"});
  let offset = 0;
  for (const part of parts) {
    const width = part.value * 100;
    if (width > 0) {
      const mark = svgNode("rect",{x:offset,y:0,width,height:10,fill:part.color});
      plotMark(mark,part.name+" · "+format(part.value)+" · "+part.detail,frame,tooltip);
      plot.append(mark);
    }
    offset += width;
  }
  frame.append(plot);
  const list = document.createElement("div");
  list.className = "distribution-list";
  for (const part of parts) {
    const row = document.createElement("div"), swatch = document.createElement("i");
    const label = document.createElement("span"), detail = document.createElement("small"), value = document.createElement("strong");
    swatch.setAttribute("aria-hidden","true");
    swatch.style.background = part.color;
    label.textContent = part.name;
    detail.textContent = part.detail;
    value.textContent = format(part.value);
    row.append(swatch,label,value,detail);
    list.append(row);
  }
  frame.append(list);
  return frame;
}

// 仅绘制已观察到的 OOT 工作点，横轴 FPR、纵轴 Recall，不插值、不连成 ROC。
function scatterPlot(label, points) {
  const entries = points.some(point => point.kind === "模型")
    ? [{name:"传统组合规则",color:chartColors.slate},{name:"LGB-C",color:chartColors.blue}] : [];
  const {frame,tooltip} = plotFrame(label,entries);
  const axisTitle = document.createElement("p");
  axisTitle.className = "chart-axis-title";
  axisTitle.textContent = "欺诈召回率 Recall";
  frame.append(axisTitle);
  const svg = svgNode("svg",{viewBox:"0 0 480 264",class:"scatter-plot"});
  const left=65,right=444,top=20,bottom=200;
  const xMax=Math.max(.10,Math.ceil(Math.max(...points.map(p=>p.x))/.05)*.05);
  const yMax=Math.max(.2,Math.ceil(Math.max(...points.map(p=>p.y))/.10)*.10);
  const x=v=>left+v/xMax*(right-left), y=v=>bottom-v/yMax*(bottom-top);
  const tick = new Intl.NumberFormat("zh-CN",{style:"percent",maximumFractionDigits:1}).format;
  for (let i=0;i<=5;i++) {
    const v=xMax*i/5,px=x(v);
    svg.append(svgNode("line",{x1:px,x2:px,y1:top,y2:bottom,class:"plot-grid"}),svgNode("text",{x:px,y:bottom+23,"text-anchor":"middle"},tick(v)));
  }
  for(let i=0;i<=4;i++) {
    const v=yMax*i/4,py=y(v);
    svg.append(svgNode("line",{x1:left,x2:right,y1:py,y2:py,class:"plot-grid"}));
    // 左下角共用横轴的 0%，避免两个原点标注在窄屏相撞。
    if (i > 0) svg.append(svgNode("text",{x:left-8,y:py+4,"text-anchor":"end"},tick(v)));
  }
  svg.append(svgNode("text",{x:(left+right)/2,y:252,"text-anchor":"middle"},"正常交易误报率 FPR"));
  for (const point of points) {
    const cx = x(point.x), cy = y(point.y), model = point.kind === "模型";
    const color = model ? chartColors.blue : chartColors.slate;
    const dot=svgNode("circle",{cx,cy,r:model?6.5:4.8,fill:color,stroke:"#fff","stroke-width":1.5});
    plotMark(dot,point.name+" · FPR "+(point.x*100).toFixed(2)+"% · Recall "+(point.y*100).toFixed(2)+"%",frame,tooltip);
    const anchor=cx>right-45?"end":"start";
    const dx=anchor==="end"?-9:9;
    // 给召回接近的 S2/S3 以及左下角的 S1/S5 分配不同的标签位置。
    const dy = {S2:-16,S3:20,S5:16}[point.name] ?? -8;
    svg.append(dot,svgNode("text",{x:cx+dx,y:cy+dy,"text-anchor":anchor,class:model?"scatter-highlight":"scatter-label"},point.name));
  }
  frame.append(svg);
  return frame;
}

// 单组用棒棒糖比较大小，两组用连线标出差距。刻度从零开始，分组点用真实值定位。
function dotRows(label, categories, series, format, {max, min = 0, scaleFormat = format} = {}) {
  const {frame, tooltip} = plotFrame(label, series);
  frame.classList.add("dot-plot");
  const upper = max ?? Math.max(...series.flatMap(entry => entry.values).filter(Number.isFinite), .001);
  const position = value => (3 + 94 * (value - min) / (upper - min)) + "%";
  categories.forEach((category,index) => {
    const row = document.createElement("div"), heading = document.createElement("span");
    row.className = "dot-row";
    heading.className = "dot-label";
    heading.textContent = category;
    const plot = svgNode("svg",{class:"dot-track"});
    plot.append(svgNode("line",{x1:"3%",x2:"97%",y1:11,y2:11,class:"plot-grid"}));
    const values = series.map(entry => entry.values[index]).filter(Number.isFinite);
    if (values.length > 1) plot.append(svgNode("line",{x1:position(values[0]),x2:position(values[1]),y1:8,y2:14,class:"dot-link"}));
    if (values.length === 1 && series.length === 1) plot.append(svgNode("line",{
      x1:position(0),x2:position(values[0]),y1:11,y2:11,class:"dot-link"
    }));
    if (min < 0) plot.append(svgNode("line",{x1:position(0),x2:position(0),y1:0,y2:22,class:"plot-guide"}));
    const numbers = document.createElement("span");
    numbers.className = "dot-values";
    series.forEach(({name,color,colors,values},i) => {
      const value = values[index];
      const hue = colors?.[index] ?? color;
      const number = document.createElement("b");
      number.textContent = Number.isFinite(value) ? format(value) : "—";
      number.style.color = hue;
      numbers.append(number);
      if (!Number.isFinite(value)) return;
      // 两期重合时错开点位的垂直位置，保留各期的准确横坐标。
      const dot = svgNode("circle",{cx:position(value),cy:series.length > 1 ? 8 + i * 6 : 11,r:4,fill:hue});
      plotMark(dot,category + " · " + name + " · " + format(value),frame,tooltip);
      plot.append(dot);
    });
    row.append(heading,plot,numbers);
    frame.append(row);
  });
  const scale = document.createElement("div");
  scale.className = "plot-scale";
  scale.textContent = scaleFormat(min) + " – " + scaleFormat(upper);
  frame.append(scale);
  return frame;
}

function heatMatrix(label, rowNames, columns, values, format, {max, shade, threshold} = {}) {
  const {frame, tooltip} = plotFrame(label, []);
  frame.classList.add("heat-plot");
  const matrix = document.createElement("table");
  matrix.className = "heat-matrix";
  const head = matrix.createTHead().insertRow();
  for (const label of ["",...columns]) {
    const th = document.createElement("th");
    th.scope = "col";
    th.textContent = label;
    head.append(th);
  }
  const peak = max ?? Math.max(.00001,...values.flat().map(cell => cell?.value).filter(Number.isFinite));
  const body = matrix.createTBody();
  rowNames.forEach((name,i) => {
    const row = body.insertRow(), heading = document.createElement("th");
    heading.scope = "row";
    heading.textContent = name;
    row.append(heading);
    values[i].forEach((cell,j) => {
      const td = row.insertCell();
      td.className = "heat-cell";
      if (cell === undefined) {
        td.textContent = "—";
        return;
      }
      const value = format(cell.value);
      td.textContent = value;
      td.style.setProperty("--heat",Math.min(100,42 * cell.value / peak) + "%");
      if (shade) td.style.setProperty("--tone",shade);
      if (threshold !== undefined && cell.value >= threshold) td.classList.add("heat-alert");
      plotMark(td,[name,columns[j],value,cell.detail].filter(Boolean).join(" · "),frame,tooltip);
    });
  });
  frame.append(matrix);
  return frame;
}

function bubblePlot(label, rows, countFormat, percentFormat, amountFormat) {
  const {frame, tooltip} = plotFrame(label, []);
  const svg = svgNode("svg",{viewBox:"0 0 480 245",class:"bubble-plot"});
  const left = 57, right = 438, top = 23, bottom = 196;
  const countStep = Math.ceil(Math.max(...rows.map(r => r.transaction_count)) / 40000) * 10000;
  const rateStep = Math.ceil(Math.max(...rows.map(r => r.fraud_rate)) * 25) / 100;
  const amountMax = Math.max(...rows.map(r => r.fraud_amount));
  for (let i = 0; i <= 4; i++) {
    const x = left + i * (right-left) / 4, y = bottom - i * (bottom-top) / 4;
    svg.append(svgNode("line",{x1:x,x2:x,y1:top,y2:bottom,class:"plot-grid"}),
      svgNode("line",{x1:left,x2:right,y1:y,y2:y,class:"plot-grid"}),
      svgNode("text",{x,y:bottom+22,"text-anchor":"middle"},i * countStep / 10000 + "万"));
    if (i) svg.append(svgNode("text",{x:left-9,y:y+4,"text-anchor":"end"},percentFormat(i*rateStep,0)));
  }
  const colors = ["#287969","#617fa8","#77649e","#b08652","#397e9a"];
  [...rows].sort((a,b) => b.fraud_amount-a.fraud_amount).forEach(row => {
    const cx = left + row.transaction_count / (4*countStep) * (right-left);
    const cy = bottom - row.fraud_rate / (4*rateStep) * (bottom-top);
    const r = 22 * Math.sqrt(row.fraud_amount / amountMax), fill = colors[rows.indexOf(row)];
    const dot = svgNode("circle",{cx,cy,r,fill,"fill-opacity":.74,stroke:fill});
    plotMark(dot,row.group + " · " + countFormat(row.transaction_count) + " 笔 · 欺诈率 " + percentFormat(row.fraud_rate) +
      " · 欺诈金额 " + amountFormat(row.fraud_amount),frame,tooltip);
    svg.append(dot,svgNode("text",{x:cx+r+5,y:cy+5,class:"bubble-label"},row.group));
  });
  svg.append(svgNode("text",{x:(left+right)/2,y:242,"text-anchor":"middle"},"交易笔数"));
  frame.append(svg);
  return frame;
}
