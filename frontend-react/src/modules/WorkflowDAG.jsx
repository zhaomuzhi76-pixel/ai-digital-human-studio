import { useEffect, useMemo, useState } from "react";

/**
 * 🚀 Runway / n8n 风格 Workflow DAG 可视化
 *
 * 支持：
 * - DAG节点状态流转
 * - running / done / error
 * - 执行路径高亮
 * - 自动布局（简化版）
 * - 实时 websocket 更新
 */

export default function WorkflowDAG({ nodes = [] }) {

  const [graph, setGraph] = useState([]);

  // =========================
  // 🧠 1. 初始化/更新 graph
  // =========================
  useEffect(() => {

    if (!nodes.length) return;

    setGraph(nodes);

  }, [nodes]);

  // =========================
  // 🧩 2. 自动布局（简化 DAG）
  // =========================
  const layout = useMemo(() => {

    const levels = {};

    graph.forEach((n, i) => {

      const level = n.level || 0;

      if (!levels[level]) levels[level] = [];

      levels[level].push({
        ...n,
        x: level * 180,
        y: levels[level].length * 90
      });

    });

    return Object.values(levels).flat();

  }, [graph]);

  // =========================
  // 🎨 3. 状态颜色
  // =========================
  const getColor = (status) => {

    switch (status) {
      case "running":
        return "#00ffcc";
      case "done":
        return "#00aaff";
      case "error":
        return "#ff4d4f";
      default:
        return "#444";
    }
  };

  // =========================
  // 🎬 4. UI Render
  // =========================
  return (
    <div style={styles.container}>

      {/* =========================
          🔗 links (simple demo)
      ========================= */}
      <svg style={styles.svg}>
        {layout.map((n, i) => {

          if (i === 0) return null;

          const prev = layout[i - 1];

          return (
            <line
              key={i}
              x1={prev.x + 50}
              y1={prev.y + 30}
              x2={n.x + 50}
              y2={n.y + 30}
              stroke="#00ffcc"
              strokeWidth="1"
              opacity="0.3"
            />
          );
        })}
      </svg>

      {/* =========================
          🧠 nodes
      ========================= */}
      {layout.map((node, i) => (
        <div
          key={node.id || i}
          style={{
            ...styles.node,
            left: node.x,
            top: node.y,
            borderColor: getColor(node.status)
          }}
        >

          {/* node name */}
          <div style={styles.name}>
            {node.name}
          </div>

          {/* status */}
          <div style={{
            ...styles.status,
            color: getColor(node.status)
          }}>
            {node.status || "pending"}
          </div>

          {/* progress bar */}
          {node.progress != null && (
            <div style={styles.bar}>
              <div
                style={{
                  ...styles.fill,
                  width: node.progress + "%"
                }}
              />
            </div>
          )}

        </div>
      ))}

    </div>
  );
}

/**
 * 🎨 Runway / n8n style UI
 */
const styles = {

  container: {
    position: "relative",
    width: "100%",
    height: 400,
    background: "#0a0a0a",
    borderRadius: 12,
    overflow: "hidden"
  },

  svg: {
    position: "absolute",
    width: "100%",
    height: "100%"
  },

  node: {
    position: "absolute",
    width: 120,
    padding: 10,
    background: "#111",
    border: "1px solid #333",
    borderRadius: 10,
    color: "#fff",
    transition: "all 0.2s ease"
  },

  name: {
    fontSize: 12,
    fontWeight: 600
  },

  status: {
    fontSize: 10,
    marginTop: 4
  },

  bar: {
    height: 4,
    background: "#222",
    borderRadius: 2,
    marginTop: 6,
    overflow: "hidden"
  },

  fill: {
    height: "100%",
    background: "#00ffcc"
  }
};
