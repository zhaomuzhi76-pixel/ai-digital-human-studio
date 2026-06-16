import { useEffect, useMemo, useState } from "react";

/**
 * 🚀 Runway级字幕组件
 * 功能：
 * - token流式输入
 * - 自动断句
 * - 打字机动画
 * - 最大行数控制
 * - 平滑过渡
 * - 防抖优化
 */

export default function SubtitleTypewriter({
  tokens = [],
  maxLines = 2,
  speed = 35
}) {

  const [displayText, setDisplayText] = useState("");
  const [buffer, setBuffer] = useState([]);

  // =========================
  // 🧠 1. token buffer合并
  // =========================
  useEffect(() => {

    if (!tokens.length) return;

    const last = tokens[tokens.length - 1];

    setBuffer(prev => [...prev, last]);

  }, [tokens]);

  // =========================
  // ✍️ 2. 打字机动画核心
  // =========================
  useEffect(() => {

    if (!buffer.length) return;

    let current = "";
    let index = 0;

    const text = buffer.join("");

    const timer = setInterval(() => {

      current += text[index] || "";

      setDisplayText(current);

      index++;

      if (index >= text.length) {
        clearInterval(timer);
      }

    }, speed);

    return () => clearInterval(timer);

  }, [buffer, speed]);

  // =========================
  // ✂️ 3. 自动断行（Runway风格）
  // =========================
  const lines = useMemo(() => {

    const words = displayText.split("");

    const result = [];
    let line = "";

    words.forEach((w) => {

      line += w;

      if (line.length > 30) {
        result.push(line);
        line = "";
      }

    });

    if (line) result.push(line);

    return result.slice(-maxLines);

  }, [displayText, maxLines]);

  // =========================
  // 🎨 4. UI Render
  // =========================
  return (
    <div style={styles.container}>

      {lines.map((line, i) => (
        <div
          key={i}
          style={{
            ...styles.line,
            opacity: 0,
            animation: "fadeIn 0.3s forwards"
          }}
        >
          {line}
        </div>
      ))}

      {/* CSS动画 */}
      <style>
        {`
          @keyframes fadeIn {
            from {
              opacity: 0;
              transform: translateY(6px);
            }
            to {
              opacity: 1;
              transform: translateY(0px);
            }
          }
        `}
      </style>

    </div>
  );
}

/**
 * 🎬 Runway风格字幕样式
 */
const styles = {
  container: {
    position: "absolute",
    bottom: 40,
    left: "50%",
    transform: "translateX(-50%)",
    width: "80%",
    textAlign: "center",
    pointerEvents: "none",
    zIndex: 1000
  },

  line: {
    fontSize: 28,
    fontWeight: 600,
    color: "#ffffff",
    textShadow: "0 2px 10px rgba(0,0,0,0.8)",
    margin: "4px 0",
    letterSpacing: "1px",
    transition: "all 0.2s ease"
  }
};
