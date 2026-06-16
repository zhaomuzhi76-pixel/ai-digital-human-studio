// frontend-react/src/App.jsx
import React, { useState } from "react";

import ImageStudio from "./modules/ImageStudio";
import VideoStudio from "./modules/VideoStudio";
import AiVideoStudio from "./modules/AiVideoStudio";
import DigitalHumanStudio from "./modules/DigitalHumanStudio";
import VideoTranslator from "./modules/VideoTranslator";  // 🆕 视频翻译模块

import Sidebar from "./components/Sidebar";
import RightPanel from "./components/RightPanel";

export default function App() {
  const [tab, setTab] = useState("digitalHuman");

  return (
    <div style={styles.shell}>

      <Sidebar tab={tab} setTab={setTab} />

      <div style={styles.main}>

        {/* 🎨 AI修图模块 */}
        {tab === "image" && <ImageStudio />}

        {/* 🎬 AI视频模块（SadTalker 数字人视频） */}
        {tab === "video" && <VideoStudio />}

        {/* 🎬 AI视频生成模块（阿里云万相 - 文本/图片生成视频） */}
        {tab === "ai_video" && <AiVideoStudio />}

        {/* 🤖 AI数字人客服模块 */}
        {tab === "digitalHuman" && <DigitalHumanStudio />}

        {/* 🌐 AI视频翻译模块（语音识别 + 字幕翻译 + 配音） */}
        {tab === "video_translator" && <VideoTranslator />}

      </div>

      <RightPanel />

    </div>
  );
}

const styles = {
  shell: {
    display: "flex",
    height: "100vh",
    background: "#08111f",
    color: "#fff",
    fontFamily: "Inter, Arial, sans-serif"
  },

  main: {
    flex: 1,
    padding: 20,
    overflow: "auto"
  }
};
