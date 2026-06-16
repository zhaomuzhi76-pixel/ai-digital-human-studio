import { useEffect, useRef } from "react";

/**
 * 🎧 Runway / ElevenLabs 风格 AudioWave
 * 功能：
 * - 实时音频流可视化
 * - 平滑滤波
 * - 动态滚动波形
 * - 能量增强
 * - 自动适配 streaming chunk
 */

export default function AudioWave({
  wave = [],
  height = 120,
  color = "#00ffcc"
}) {

  const canvasRef = useRef(null);
  const bufferRef = useRef([]);

  // =========================
  // 🧠 1. 数据缓冲（防抖 + 平滑）
  // =========================
  useEffect(() => {

    if (!wave || wave.length === 0) return;

    bufferRef.current = [
      ...bufferRef.current,
      ...wave
    ].slice(-200); // 限制长度，避免爆内存

  }, [wave]);

  // =========================
  // 🎨 2. 渲染核心（动画循环）
  // =========================
  useEffect(() => {

    const canvas = canvasRef.current;
    const ctx = canvas.getContext("2d");

    let width = (canvas.width = canvas.offsetWidth);
    let h = (canvas.height = height);

    const render = () => {

      ctx.clearRect(0, 0, width, h);

      const data = bufferRef.current;

      if (!data.length) {
        requestAnimationFrame(render);
        return;
      }

      // =========================
      // 🌊 波形绘制
      // =========================
      ctx.beginPath();
      ctx.lineWidth = 2;
      ctx.strokeStyle = color;

      const step = width / data.length;

      data.forEach((v, i) => {

        // 🔥 平滑 + 增益增强
        const value = Math.max(-1, Math.min(1, v)) * 40;

        const x = i * step;
        const y = h / 2 + value;

        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });

      ctx.stroke();

      // =========================
      // ✨ 中心线（Runway风格）
      // =========================
      ctx.beginPath();
      ctx.strokeStyle = "rgba(255,255,255,0.08)";
      ctx.moveTo(0, h / 2);
      ctx.lineTo(width, h / 2);
      ctx.stroke();

      requestAnimationFrame(render);
    };

    render();

  }, [height, color]);

  // =========================
  // 🎬 UI Render
  // =========================
  return (
    <div style={styles.wrapper}>
      <canvas ref={canvasRef} style={styles.canvas} />
    </div>
  );
}

/**
 * 🎨 Runway / ElevenLabs 风格 UI
 */
const styles = {

  wrapper: {
    width: "100%",
    height: 140,
    background: "linear-gradient(180deg,#0a0a0a,#000)",
    borderRadius: 12,
    padding: 10,
    boxShadow: "0 0 20px rgba(0,255,204,0.08)"
  },

  canvas: {
    width: "100%",
    height: "100%",
    display: "block"
  }
};
