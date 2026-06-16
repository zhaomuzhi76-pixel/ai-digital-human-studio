import { useEffect, useRef, useState } from "react";

/**
 * 🎭 Runway / HeyGen 风格 DigitalHuman
 *
 * 支持：
 * - viseme（口型）
 * - video frame（AI生成帧）
 * - emotion（可扩展）
 * - blink / idle animation
 * - streaming avatar rendering
 */

export default function DigitalHuman({
  viseme,
  videoFrames = [],
  emotion = "neutral"
}) {

  const [currentFrame, setCurrentFrame] = useState(null);
  const [mouth, setMouth] = useState("neutral");
  const [blink, setBlink] = useState(false);

  const frameIndex = useRef(0);

  // =========================
  // 🎬 1. 视频帧流播放
  // =========================
  useEffect(() => {

    if (!videoFrames.length) return;

    const interval = setInterval(() => {

      setCurrentFrame(videoFrames[frameIndex.current]);

      frameIndex.current =
        (frameIndex.current + 1) % videoFrames.length;

    }, 80); // 12fps（Runway风格）

    return () => clearInterval(interval);

  }, [videoFrames]);

  // =========================
  // 👄 2. 口型驱动（viseme）
  // =========================
  useEffect(() => {

    if (!viseme) return;

    setMouth(viseme.mouth || "neutral");

  }, [viseme]);

  // =========================
  // 👁️ 3. 眨眼动画（idle motion）
  // =========================
  useEffect(() => {

    const interval = setInterval(() => {
      setBlink(true);

      setTimeout(() => setBlink(false), 120);

    }, 3000);

    return () => clearInterval(interval);

  }, []);

  // =========================
  // 🎨 4. mouth map（可扩展为3D blendshape）
  // =========================
  const mouthMap = {
    A: "😮",
    O: "😯",
    E: "🙂",
    U: "😗",
    neutral: "🙂"
  };

  // =========================
  // 🎬 UI Render
  // =========================
  return (
    <div style={styles.container}>

      {/* =========================
          🧠 AI Video Frame Layer
      ========================= */}
      <div style={styles.frameLayer}>
        {currentFrame ? (
          <img
            src={currentFrame}
            style={styles.frame}
          />
        ) : (
          <div style={styles.placeholder}>
            AI Avatar Loading...
          </div>
        )}
      </div>

      {/* =========================
          🎭 Face Overlay Layer
      ========================= */}
      <div style={styles.faceLayer}>

        {/* blink effect */}
        <div style={{
          ...styles.eyes,
          opacity: blink ? 0.2 : 1
        }}>
          👁️ 👁️
        </div>

        {/* mouth (viseme driven) */}
        <div style={styles.mouth}>
          {mouthMap[mouth]}
        </div>

        {/* emotion label */}
        <div style={styles.emotion}>
          {emotion}
        </div>

      </div>

    </div>
  );
}

/**
 * 🎨 Runway / HeyGen UI Style
 */
const styles = {

  container: {
    width: 320,
    height: 420,
    background: "#000",
    borderRadius: 16,
    overflow: "hidden",
    position: "relative",
    boxShadow: "0 0 30px rgba(0,255,204,0.15)"
  },

  frameLayer: {
    width: "100%",
    height: "100%",
    position: "absolute",
    top: 0,
    left: 0
  },

  frame: {
    width: "100%",
    height: "100%",
    objectFit: "cover"
  },

  placeholder: {
    width: "100%",
    height: "100%",
    color: "#666",
    display: "flex",
    alignItems: "center",
    justifyContent: "center"
  },

  faceLayer: {
    position: "absolute",
    bottom: 20,
    left: 0,
    right: 0,
    textAlign: "center",
    color: "#fff",
    fontSize: 28
  },

  eyes: {
    fontSize: 20,
    transition: "all 0.1s ease"
  },

  mouth: {
    fontSize: 30,
    marginTop: 10
  },

  emotion: {
    fontSize: 12,
    opacity: 0.6,
    marginTop: 6
  }
};
