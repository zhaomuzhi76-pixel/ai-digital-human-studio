import { useEffect, useState } from "react";

/**
 * 🚀 Runway / K8s 风格 GPU 监控面板
 *
 * 支持：
 * - 多 GPU 实时状态
 * - util / memory / temperature
 * - task binding
 * - streaming update
 */

export default function GPUPanel({ gpus = [] }) {

  const [gpuList, setGpuList] = useState([]);

  // =========================
  // 🧠 1. 同步外部数据
  // =========================
  useEffect(() => {

    if (!gpus.length) return;

    setGpuList(gpus);

  }, [gpus]);

  // =========================
  // 🎨 2. util颜色映射
  // =========================
  const getColor = (util) => {

    if (util < 40) return "#00ffcc";
    if (util < 75) return "#ffaa00";
    return "#ff4d4f";

  };

  // =========================
  // 🎬 UI Render
  // =========================
  return (
    <div style={styles.container}>

      <div style={styles.title}>
        GPU Scheduler Panel
      </div>

      <div style={styles.grid}>

        {gpuList.map((gpu, i) => (
          <div key={i} style={styles.card}>

            {/* =========================
                🧠 GPU HEADER
            ========================= */}
            <div style={styles.header}>
              <span>GPU {gpu.id}</span>

              <span style={{
                color: getColor(gpu.util)
              }}>
                {gpu.util || 0}%
              </span>
            </div>

            {/* =========================
                📊 UTIL BAR
            ========================= */}
            <div style={styles.bar}>
              <div
                style={{
                  ...styles.fill,
                  width: (gpu.util || 0) + "%",
                  background: getColor(gpu.util)
                }}
              />
            </div>

            {/* =========================
                🧠 MEMORY
            ========================= */}
            <div style={styles.meta}>
              Memory: {gpu.memory || 0} GB
            </div>

            {/* =========================
                🌡 TEMPERATURE
            ========================= */}
            <div style={styles.meta}>
              Temp: {gpu.temp || 0}°C
            </div>

            {/* =========================
                📦 CURRENT TASK
            ========================= */}
            <div style={styles.task}>
              {gpu.task || "idle"}
            </div>

            {/* =========================
                🔥 running indicator
            ========================= */}
            {gpu.util > 0 && (
              <div style={styles.dot} />
            )}

          </div>
        ))}

      </div>

    </div>
  );
}

/**
 * 🎨 Runway / K8s Dashboard UI
 */
const styles = {

  container: {
    marginTop: 20,
    padding: 15,
    background: "#0a0a0a",
    borderRadius: 12,
    color: "#fff"
  },

  title: {
    fontSize: 14,
    marginBottom: 10,
    color: "#888"
  },

  grid: {
    display: "flex",
    gap: 12,
    flexWrap: "wrap"
  },

  card: {
    width: 180,
    padding: 12,
    background: "#111",
    borderRadius: 10,
    border: "1px solid #222",
    position: "relative",
    transition: "all 0.2s ease"
  },

  header: {
    display: "flex",
    justifyContent: "space-between",
    fontSize: 12,
    marginBottom: 6
  },

  bar: {
    height: 6,
    background: "#222",
    borderRadius: 3,
    overflow: "hidden"
  },

  fill: {
    height: "100%",
    transition: "width 0.3s ease"
  },

  meta: {
    fontSize: 11,
    marginTop: 6,
    color: "#aaa"
  },

  task: {
    fontSize: 11,
    marginTop: 8,
    color: "#00ffcc"
  },

  dot: {
    position: "absolute",
    top: 10,
    right: 10,
    width: 6,
    height: 6,
    borderRadius: "50%",
    background: "#00ffcc",
    boxShadow: "0 0 10px #00ffcc"
  }
};
