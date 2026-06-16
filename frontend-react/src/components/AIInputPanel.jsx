import { useState, useEffect } from "react";

/**
 * 🚀 AIInputPanel（Runway / HeyGen Command Bar）
 *
 * 特点：
 * - 永远可点击（fixed + z-index）
 * - 支持 Enter 发送
 * - 支持 ws / http fallback
 * - 支持多任务类型
 */

export default function AIInputPanel({ ws }) {

  const [text, setText] = useState("");
  const [taskType, setTaskType] = useState("llm");
  const [loading, setLoading] = useState(false);

  // =========================
  // 🚀 发送任务
  // =========================
  const sendTask = async () => {

    if (!text.trim()) return;

    setLoading(true);

    const task = {
      type: taskType,
      task_id: Date.now().toString(),
      payload: {
        prompt: text
      }
    };

    try {

      // =========================
      // 🌐 WebSocket优先
      // =========================
      if (ws && ws.readyState === 1) {
        ws.send(JSON.stringify(task));
      }

      // =========================
      // 🌐 HTTP fallback
      // =========================
      else {
        await fetch("/api/task", {
          method: "POST",
          headers: {
            "Content-Type": "application/json"
          },
          body: JSON.stringify(task)
        });
      }

    } catch (err) {
      console.error("send error:", err);
    }

    setText("");
    setLoading(false);
  };

  // =========================
  // ⌨️ Enter发送
  // =========================
  const onKeyDown = (e) => {
    if (e.key === "Enter") {
      sendTask();
    }
  };

  // =========================
  // 🎬 UI
  // =========================
  return (
    <div style={styles.wrapper}>

      <div style={styles.container}>

        {/* task selector */}
        <select
          value={taskType}
          onChange={(e) => setTaskType(e.target.value)}
          style={styles.select}
        >
          <option value="llm">LLM</option>
          <option value="tts">TTS</option>
          <option value="video">VIDEO</option>
          <option value="avatar">AVATAR</option>
        </select>

        {/* input */}
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder="输入AI指令，例如：生成一个数字人讲解视频"
          style={styles.input}
        />

        {/* send button */}
        <button
          onClick={sendTask}
          disabled={loading}
          style={{
            ...styles.button,
            opacity: loading ? 0.6 : 1
          }}
        >
          {loading ? "发送中..." : "发送"}
        </button>

      </div>

    </div>
  );
}

/**
 * 🎨 Runway级 UI（重点：fixed + z-index）
 */
const styles = {

  // ⭐ 最关键：防止被任何UI覆盖
  wrapper: {
    position: "fixed",
    bottom: 20,
    left: 20,
    right: 20,
    zIndex: 999999,          // 🚨 强制最顶层
    pointerEvents: "auto"    // 🚨 确保可点击
  },

  container: {
    display: "flex",
    gap: 10,
    padding: 10,
    borderRadius: 14,
    background: "rgba(10,15,26,0.95)",
    border: "1px solid #1e293b",
    backdropFilter: "blur(12px)",
    alignItems: "center"
  },

  select: {
    width: 110,
    padding: 8,
    borderRadius: 8,
    background: "#0f172a",
    color: "#fff",
    border: "1px solid #333",
    outline: "none",
    cursor: "pointer"
  },

  input: {
    flex: 1,
    padding: 12,
    borderRadius: 8,
    border: "1px solid #333",
    background: "#0f172a",
    color: "#fff",
    outline: "none",
    fontSize: 14,
    pointerEvents: "auto"
  },

  button: {
    padding: "10px 18px",
    borderRadius: 8,
    background: "#2563eb",
    color: "#fff",
    border: "none",
    cursor: "pointer",
    fontWeight: 500
  }
};
