// frontend-react/src/components/Sidebar.jsx
import React from "react";

export default function Sidebar({ tab, setTab }) {
  return (
    <div style={styles.side}>

      <div style={styles.logo}>AI STUDIO</div>

      {/* 🤖 AI数字人客服 */}
      <button
        onClick={() => setTab("digitalHuman")}
        style={tab === "digitalHuman" ? styles.activeDigital : styles.btn}
      >
        🤖 AI数字人客服
      </button>

      {/* 🎨 AI修图 */}
      <button
        onClick={() => setTab("image")}
        style={tab === "image" ? styles.active : styles.btn}
      >
        🎨 AI修图
      </button>

      {/* 🎬 AI视频 (SadTalker 数字人视频) */}
      <button
        onClick={() => setTab("video")}
        style={tab === "video" ? styles.activeVideo : styles.btn}
      >
        🎬 AI数字人视频
      </button>

      {/* ✨ AI视频生成 */}
      <button
        onClick={() => setTab("ai_video")}
        style={tab === "ai_video" ? styles.activeVideoAI : styles.btn}
      >
        ✨ AI视频生成
      </button>

      {/* 🌐 AI视频翻译 */}
      <button
        onClick={() => setTab("video_translator")}
        style={tab === "video_translator" ? styles.activeTranslator : styles.btn}
      >
        🌐 AI视频翻译
      </button>

      <div style={styles.status}>
        GPU: ONLINE<br />
        Worker: READY<br />
        Queue: ACTIVE
      </div>

    </div>
  );
}

const styles = {
  side: {
    width: 240,
    padding: 20,
    background: "#0f172a",
    borderRight: "1px solid #1e293b",
    display: "flex",
    flexDirection: "column",
    gap: "8px"
  },

  logo: {
    fontSize: 18,
    fontWeight: "bold",
    color: "#60a5fa",
    marginBottom: 20,
    textAlign: "center",
    letterSpacing: 1
  },

  btn: {
    width: "100%",
    padding: 12,
    background: "#1f2937",
    color: "#94a3b8",
    borderRadius: 10,
    border: "none",
    cursor: "pointer",
    transition: "all 0.2s",
    fontSize: 14,
    textAlign: "left",
    paddingLeft: 16
  },

  active: {
    width: "100%",
    padding: 12,
    background: "#2563eb",
    borderRadius: 10,
    color: "#fff",
    border: "none",
    fontSize: 14,
    textAlign: "left",
    paddingLeft: 16,
    boxShadow: "0 2px 8px rgba(37, 99, 235, 0.3)"
  },

  activeVideo: {
    width: "100%",
    padding: 12,
    background: "#f59e0b",
    borderRadius: 10,
    color: "#fff",
    border: "none",
    fontSize: 14,
    textAlign: "left",
    paddingLeft: 16,
    boxShadow: "0 2px 8px rgba(245, 158, 11, 0.3)"
  },

  activeVideoAI: {
    width: "100%",
    padding: 12,
    background: "#8b5cf6",
    borderRadius: 10,
    color: "#fff",
    border: "none",
    fontSize: 14,
    textAlign: "left",
    paddingLeft: 16,
    boxShadow: "0 0 10px rgba(139, 92, 246, 0.3)"
  },

  activeDigital: {
    width: "100%",
    padding: 12,
    background: "#ec4899",
    borderRadius: 10,
    color: "#fff",
    border: "none",
    fontSize: 14,
    textAlign: "left",
    paddingLeft: 16,
    boxShadow: "0 2px 8px rgba(236, 72, 153, 0.3)"
  },

  activeTranslator: {
    width: "100%",
    padding: 12,
    background: "#06b6d4",
    borderRadius: 10,
    color: "#fff",
    border: "none",
    fontSize: 14,
    textAlign: "left",
    paddingLeft: 16,
    boxShadow: "0 2px 8px rgba(6, 182, 212, 0.3)"
  },

  status: {
    marginTop: 30,
    fontSize: 11,
    color: "#475569",
    padding: "12px 8px",
    background: "#0a0f1a",
    borderRadius: 8,
    textAlign: "center",
    lineHeight: 1.6
  }
};
