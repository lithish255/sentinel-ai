import React, { useMemo, useState } from "react";
import { StatusBadge } from "./StatusBadge";

interface GraphNode {
  id: string;
  label: string;
  node_type: string;
  meta?: Record<string, any>;
}
interface GraphEdge {
  id: string;
  source: string;
  target: string;
  edge_type: string;
  label: string;
  strength?: number;
  review_status?: string;
  explanation?: string;
}

const NODE_COLORS: Record<string, { fill: string; stroke: string; text: string }> = {
  platform: { fill: "#0A1D37", stroke: "#0A1D37", text: "#FFFFFF" },
  account: { fill: "#1B4D89", stroke: "#0F3159", text: "#FFFFFF" },
  payment: { fill: "#FEF3C7", stroke: "#B45309", text: "#78350F" },
  phone: { fill: "#E6F6F4", stroke: "#0F766E", text: "#134E4A" },
  email: { fill: "#E8F0FA", stroke: "#1B4D89", text: "#102033" },
  domain: { fill: "#F1F5F9", stroke: "#475569", text: "#1E293B" },
  identifier: { fill: "#EEF2F6", stroke: "#64748B", text: "#1E293B" },
};

export function CorrelationGraph({
  nodes,
  edges,
}: {
  nodes: GraphNode[];
  edges: GraphEdge[];
}) {
  const [selected, setSelected] = useState<GraphNode | null>(null);

  const layout = useMemo(() => {
    const W = 920;
    const H = 460;
    const platforms = nodes.filter((n) => n.node_type === "platform");
    const accounts = nodes.filter((n) => n.node_type === "account");
    const ids = nodes.filter((n) => !["platform", "account"].includes(n.node_type));

    const pos: Record<string, { x: number; y: number }> = {};
    const placeColumn = (list: GraphNode[], x: number, yPad = 52) => {
      const span = H - yPad * 2;
      list.forEach((n, idx) => {
        const y = list.length === 1 ? H / 2 : yPad + (span * idx) / (list.length - 1);
        pos[n.id] = { x, y };
      });
    };
    placeColumn(platforms, 125, 75);
    placeColumn(accounts, 420, 65);
    placeColumn(ids, 745, 38);
    return { W, H, pos };
  }, [nodes]);

  if (!nodes.length) {
    return <div className="empty-state">No relationship graph entities available yet.</div>;
  }

  return (
    <div>
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          gap: 12,
          fontSize: 11.5,
          marginBottom: 10,
          color: "#475569",
        }}
      >
        <span><strong style={{ color: "#0A1D37" }}>■</strong> Platform</span>
        <span><strong style={{ color: "#1B4D89" }}>■</strong> Test/Subject Account</span>
        <span><strong style={{ color: "#B45309" }}>■</strong> Payment/UPI</span>
        <span><strong style={{ color: "#0F766E" }}>■</strong> Phone/WhatsApp</span>
        <span><strong style={{ color: "#475569" }}>■</strong> Domain/URL</span>
        <span style={{ marginLeft: "auto" }}>
          Solid dark line = <strong>Exact Match</strong> | Dashed amber = <strong>Weak Similarity</strong> | Dashed red = <strong>Conflict</strong>
        </span>
      </div>

      <div style={{ border: "1px solid #d7dfe9", borderRadius: 8, background: "#fbfcfe", overflowX: "auto" }}>
        <svg viewBox={`0 0 ${layout.W} ${layout.H}`} style={{ width: "100%", minWidth: 680, height: 430, display: "block" }}>
          {/* Edges */}
          {edges.map((e) => {
            const a = layout.pos[e.source];
            const b = layout.pos[e.target];
            if (!a || !b) return null;
            const isRel = ["exact_match", "weak_similarity", "conflict"].includes(e.edge_type);
            let stroke = "#cbd5e1";
            let dash = "";
            let width = 1.2;
            if (e.edge_type === "exact_match") {
              stroke = "#0A1D37";
              width = 2.4;
            } else if (e.edge_type === "weak_similarity") {
              stroke = "#d97706";
              dash = "5 4";
              width = 1.8;
            } else if (e.edge_type === "conflict") {
              stroke = "#b91c1c";
              dash = "3 3";
              width = 2.0;
            }
            if (isRel) {
              const cx = (a.x + b.x) / 2 - 58;
              const cy = (a.y + b.y) / 2;
              return (
                <g key={e.id}>
                  <path
                    d={`M ${a.x} ${a.y} Q ${cx} ${cy} ${b.x} ${b.y}`}
                    fill="none"
                    stroke={stroke}
                    strokeWidth={width}
                    strokeDasharray={dash}
                  />
                  <title>{e.explanation || e.label}</title>
                </g>
              );
            }
            return (
              <line
                key={e.id}
                x1={a.x}
                y1={a.y}
                x2={b.x}
                y2={b.y}
                stroke={stroke}
                strokeWidth={width}
              />
            );
          })}

          {/* Nodes */}
          {nodes.map((n) => {
            const p = layout.pos[n.id];
            if (!p) return null;
            const st = NODE_COLORS[n.node_type] || NODE_COLORS.identifier;
            const isSel = selected?.id === n.id;
            const boxW = n.node_type === "platform" ? 210 : n.node_type === "account" ? 174 : 210;
            const boxH = 30;
            return (
              <g
                key={n.id}
                transform={`translate(${p.x - boxW / 2}, ${p.y - boxH / 2})`}
                onClick={() => setSelected(n)}
                style={{ cursor: "pointer" }}
              >
                <rect
                  width={boxW}
                  height={boxH}
                  rx={5}
                  fill={st.fill}
                  stroke={isSel ? "#2563EB" : st.stroke}
                  strokeWidth={isSel ? 2.6 : 1.3}
                />
                <text
                  x={boxW / 2}
                  y={19}
                  textAnchor="middle"
                  fill={st.text}
                  fontSize="11"
                  fontWeight={n.node_type === "platform" || n.node_type === "account" ? "600" : "500"}
                  fontFamily="Inter, Segoe UI, sans-serif"
                >
                  {n.label.length > 31 ? n.label.slice(0, 30) + "…" : n.label}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {selected && (
        <div className="notice notice-info" style={{ marginTop: 12, marginBottom: 0, justifyContent: "space-between" }}>
          <div>
            <strong>Selected Node:</strong> {selected.label}{" "}
            <StatusBadge value={selected.node_type} />
            {selected.meta && (
              <div className="mono" style={{ marginTop: 4, fontSize: 11.2, color: "#334155" }}>
                {Object.entries(selected.meta)
                  .map(([k, v]) => `${k}: ${String(v)}`)
                  .join("  |  ")}
              </div>
            )}
          </div>
          <button className="btn btn-sm" onClick={() => setSelected(null)}>Close</button>
        </div>
      )}
    </div>
  );
}
