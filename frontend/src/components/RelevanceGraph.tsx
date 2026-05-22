import { useEffect, useRef } from "react";
import * as echarts from "echarts/core";
import { GraphChart } from "echarts/charts";
import {
  GridComponent,
  LegendComponent,
  TooltipComponent,
} from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { KnowledgeGraph } from "../types";

echarts.use([
  GraphChart,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  CanvasRenderer,
]);

const TYPE_COLORS: Record<string, string> = {
  direction: "#6366f1",
  paper: "#0ea5e9",
  keyword: "#10b981",
};

const CATEGORY_INDEX: Record<string, number> = {
  direction: 0,
  paper: 1,
  keyword: 2,
};

interface Props {
  graph: KnowledgeGraph;
  onNodeClick?: (nodeId: string) => void;
}

export default function RelevanceGraph({ graph, onNodeClick }: Props) {
  const chartRef = useRef<HTMLDivElement>(null);
  const instanceRef = useRef<echarts.ECharts | null>(null);

  useEffect(() => {
    const el = chartRef.current;
    if (!el || graph.nodes.length === 0) return;

    const chart =
      instanceRef.current ??
      echarts.init(el, undefined, { renderer: "canvas" });
    instanceRef.current = chart;

    const nodes = graph.nodes.map((n) => ({
      id: n.id,
      name: n.label || n.id,
      symbolSize: Math.max(n.size, 12),
      category: CATEGORY_INDEX[n.type] ?? 1,
      value: n.type === "paper" ? (n.meta.relevance_score as number) : 1,
      meta: n.meta,
      itemStyle: {
        color: TYPE_COLORS[n.type] || "#94a3b8",
        borderColor: "#fff",
        borderWidth: 1,
      },
      label: {
        show: n.type === "direction" || n.size > 20,
        fontSize: n.type === "direction" ? 12 : 9,
      },
    }));

    const nodeIds = new Set(graph.nodes.map((n) => n.id));
    const links = graph.edges
      .filter((e) => nodeIds.has(e.source) && nodeIds.has(e.target))
      .map((e) => ({
        source: e.source,
        target: e.target,
        value: e.weight,
        lineStyle: {
          width: 1 + e.weight * 4,
          curveness: 0.12,
          opacity: 0.5 + e.weight * 0.4,
          color: e.source === "direction_root" ? "#818cf8" : "#94a3b8",
        },
        label: {
          show: e.weight >= 0.65,
          formatter: e.label || `${Math.round(e.weight * 100)}%`,
          fontSize: 9,
          color: "#64748b",
        },
      }));

    chart.setOption(
      {
        backgroundColor: "transparent",
        animationDuration: 800,
        animationEasingUpdate: "quinticInOut",
        tooltip: {
          trigger: "item",
          formatter: (params: unknown) => {
            const p = params as {
              dataType?: string;
              data?: Record<string, unknown>;
            };
            if (p.dataType === "edge") {
              const d = p.data as { value?: number };
              return `相关度: ${Math.round((Number(d.value) || 0) * 100)}%`;
            }
            const d = p.data as {
              name?: string;
              category?: number;
              meta?: Record<string, unknown>;
            };
            const types = ["研究方向", "论文", "关键词"];
            const typeName = types[d.category ?? 1] ?? "节点";
            if (d.meta?.relevance_score != null) {
              const title = (d.meta.title as string) || d.name;
              const score = d.meta.relevance_score as number;
              const label = d.meta.relevance_label as string;
              const year = d.meta.year as number | undefined;
              return [
                `<b>${title}</b>`,
                year ? `年份: ${year}` : "",
                `相关度: ${Math.round(score * 100)}% (${label})`,
              ]
                .filter(Boolean)
                .join("<br/>");
            }
            return `<b>${d.name}</b><br/>类型: ${typeName}`;
          },
        },
        legend: {
          data: ["研究方向", "论文", "关键词"],
          bottom: 4,
          textStyle: { color: "#475569" },
        },
        series: [
          {
            type: "graph",
            layout: "force",
            roam: true,
            draggable: true,
            data: nodes,
            links,
            categories: [
              { name: "研究方向", itemStyle: { color: TYPE_COLORS.direction } },
              { name: "论文", itemStyle: { color: TYPE_COLORS.paper } },
              { name: "关键词", itemStyle: { color: TYPE_COLORS.keyword } },
            ],
            force: {
              initLayout: "circular",
              repulsion: 320,
              edgeLength: [60, 160],
              gravity: 0.12,
              friction: 0.6,
            },
            emphasis: {
              focus: "adjacency",
              lineStyle: { width: 5 },
            },
          },
        ],
      },
      { notMerge: true }
    );

    const resize = () => chart.resize();
    requestAnimationFrame(resize);
    const t1 = window.setTimeout(resize, 100);
    const t2 = window.setTimeout(resize, 400);

    const ro =
      typeof ResizeObserver !== "undefined"
        ? new ResizeObserver(resize)
        : null;
    ro?.observe(el);

    const onClick = (params: unknown) => {
      const p = params as { dataType?: string; data?: { id?: string } };
      if (p.dataType === "node" && p.data?.id && onNodeClick) {
        onNodeClick(p.data.id);
      }
    };
    chart.off("click");
    chart.on("click", onClick);

    window.addEventListener("resize", resize);

    return () => {
      window.clearTimeout(t1);
      window.clearTimeout(t2);
      window.removeEventListener("resize", resize);
      ro?.disconnect();
      chart.off("click", onClick);
    };
  }, [graph, onNodeClick]);

  useEffect(() => {
    return () => {
      instanceRef.current?.dispose();
      instanceRef.current = null;
    };
  }, []);

  if (graph.nodes.length === 0) {
    return (
      <div className="graph-wrap">
        <p className="graph-empty">暂无图谱数据</p>
      </div>
    );
  }

  return (
    <div className="graph-wrap">
      <p className="graph-hint">
        拖拽节点探索关系；边越粗表示相关度越高；点击论文节点可在右侧查看详情
      </p>
      <div ref={chartRef} className="graph-canvas" />
    </div>
  );
}
