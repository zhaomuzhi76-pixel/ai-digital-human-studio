// frontend-react/src/modules/DigitalHumanStudio.jsx
import { useEffect, useState, useRef } from "react";

// 客服形象配置
const SERVICE_STAFF = [
  { id: "xiaozhi", name: "小智", emoji: "🤖", desc: "专业干练", color: "#3b82f6" },
  { id: "xiaoya", name: "小雅", emoji: "🌸", desc: "温柔耐心", color: "#ec4899" },
  { id: "xiaolong", name: "小龙", emoji: "🐉", desc: "热情活力", color: "#f59e0b" },
  { id: "xiaomei", name: "小美", emoji: "💕", desc: "甜美亲切", color: "#22c55e" }
];

const AGENT_URL = "http://localhost:8004/api/chat";
const API = {
  tts: "http://localhost:8003/tts",
  videoBase: "http://localhost:8002/static/videos"
};

export default function DigitalHumanStudio() {
  const [staff, setStaff] = useState(SERVICE_STAFF[0]);
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [showList, setShowList] = useState(false);
  const [isMobile, setIsMobile] = useState(false);
  const [videoUrl, setVideoUrl] = useState("");
  const [audioPlaying, setAudioPlaying] = useState(false);
  const [isMuted, setIsMuted] = useState(false);

  const msgEndRef = useRef(null);
  const videoRef = useRef(null);
  const currentAudioRef = useRef(null);

  useEffect(() => {
    setVideoUrl(`${API.videoBase}/${staff.id}.mp4`);
  }, [staff.id]);

  useEffect(() => {
    const handleResize = () => setIsMobile(window.innerWidth <= 768);
    handleResize();
    window.addEventListener("resize", handleResize);
    return () => window.removeEventListener("resize", handleResize);
  }, []);

  useEffect(() => {
    msgEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const toggleMute = () => {
    setIsMuted(!isMuted);
    if (currentAudioRef.current) {
      currentAudioRef.current.pause();
      currentAudioRef.current = null;
      setAudioPlaying(false);
    }
  };

  const playAudio = (audioUrl) => {
    if (isMuted) return;
    if (currentAudioRef.current) {
      currentAudioRef.current.pause();
    }
    const audio = new Audio(audioUrl);
    currentAudioRef.current = audio;
    setAudioPlaying(true);
    audio.onended = () => {
      setAudioPlaying(false);
      currentAudioRef.current = null;
    };
    audio.play().catch(err => console.error("音频播放失败:", err));
  };

  const sendMessage = async () => {
    if (!input.trim() || loading) return;

    const userMsg = input.trim();
    setInput("");
    setLoading(true);
    setMessages(prev => [...prev, { role: "user", content: userMsg }]);

    try {
      const agentRes = await fetch(AGENT_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ digital_human_id: staff.id, message: userMsg })
      });
      const agentData = await agentRes.json();

      if (!agentData.success) throw new Error(agentData.error || "Agent 调用失败");

      const reply = agentData.result;
      const audioUrl = agentData.audio_url;

      setMessages(prev => [...prev, { role: "assistant", content: reply, staff: staff.name }]);

      if (audioUrl) playAudio(audioUrl);
    } catch (err) {
      console.error(err);
      setMessages(prev => [...prev, { role: "assistant", content: "网络开了小差，请稍后再试", staff: staff.name }]);
    }
    setLoading(false);
  };

  return (
    <div style={{ ...styles.container, ...(isMobile && styles.containerMobile) }}>

      {/* 顶部栏 */}
      <div style={styles.topBar}>
        <div style={styles.leftSection}>
          <button onClick={() => setShowList(!showList)} style={styles.staffBtn}>
            <span style={styles.staffEmoji}>{staff.emoji}</span>
            <span style={styles.staffName}>{staff.name}</span>
            <span style={styles.arrow}>▼</span>
          </button>
          {showList && (
            <div style={styles.dropdown}>
              {SERVICE_STAFF.map(s => (
                <div
                  key={s.id}
                  onClick={() => { setStaff(s); setShowList(false); }}
                  style={{ ...styles.dropdownItem, ...(staff.id === s.id ? styles.dropdownItemActive : {}) }}
                >
                  <span style={styles.dropdownEmoji}>{s.emoji}</span>
                  <div>
                    <div style={styles.dropdownName}>{s.name}</div>
                    <div style={styles.dropdownDesc}>{s.desc}</div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
        <button onClick={toggleMute} style={styles.muteBtn}>
          {isMuted ? "🔇 静音" : "🔊 有声"}
        </button>
      </div>

      {/* 视频区域 */}
      {videoUrl && (
        <div style={styles.videoContainer}>
          <video ref={videoRef} src={videoUrl} autoPlay muted loop playsInline style={styles.video} />
          {audioPlaying && <div style={styles.audioIndicator}>🔊 说话中...</div>}
        </div>
      )}

      {/* 对话记录 */}
      <div style={styles.chatArea}>
        <div style={styles.messages}>
          {messages.length === 0 && (
            <div style={styles.welcome}>
              <div style={styles.welcomeEmoji}>{staff.emoji}</div>
              <div>我是{staff.name}，{staff.desc}</div>
              <div style={styles.welcomeSmall}>有什么可以帮您？</div>
            </div>
          )}
          {messages.map((msg, idx) => (
            <div key={idx} style={{ ...styles.message, ...(msg.role === "user" ? styles.userMessage : styles.assistantMessage) }}>
              <div style={styles.messageRole}>{msg.role === "user" ? "我" : msg.staff || staff.name}</div>
              <div style={styles.messageContent}>{msg.content}</div>
            </div>
          ))}
          {loading && <div style={styles.typing}>{staff.name} 正在输入<span className="dot">...</span></div>}
          <div ref={msgEndRef} />
        </div>
      </div>

      {/* 输入框 */}
      <div style={styles.inputArea}>
        <input
          type="text"
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyPress={e => e.key === "Enter" && sendMessage()}
          placeholder={`问 ${staff.name} ...`}
          disabled={loading}
          style={styles.input}
        />
        <button onClick={sendMessage} disabled={loading || !input.trim()} style={styles.sendBtn}>
          {loading ? "⏳" : "发送"}
        </button>
      </div>

      <style>{`
        .dot { animation: dotFlash 1s infinite; }
        @keyframes dotFlash { 0%,100%{opacity:0.2} 50%{opacity:1} }
      `}</style>
    </div>
  );
}

const styles = {
  container: {
    display: "flex",
    flexDirection: "column",
    height: "100vh",
    background: "#0f0f0f",
    color: "#fff"
  },
  containerMobile: {},

  topBar: {
    padding: "12px 16px",
    background: "#111",
    borderBottom: "1px solid #222",
    display: "flex",
    alignItems: "center",
    justifyContent: "space-between"
  },
  leftSection: {
    position: "relative"
  },
  staffBtn: {
    display: "flex",
    alignItems: "center",
    gap: "8px",
    padding: "6px 12px",
    background: "#1a1a1a",
    border: "1px solid #333",
    borderRadius: "24px",
    color: "#fff",
    cursor: "pointer",
    fontSize: "14px"
  },
  staffEmoji: { fontSize: "20px" },
  staffName: { fontWeight: 500 },
  arrow: { fontSize: "10px", marginLeft: "4px", color: "#888" },

  dropdown: {
    position: "absolute",
    top: "44px",
    left: 0,
    background: "#1a1a1a",
    border: "1px solid #333",
    borderRadius: "12px",
    overflow: "hidden",
    zIndex: 200,
    minWidth: "160px"
  },
  dropdownItem: {
    display: "flex",
    alignItems: "center",
    gap: "10px",
    padding: "10px 14px",
    cursor: "pointer",
    transition: "background 0.2s"
  },
  dropdownItemActive: {
    borderLeft: "3px solid #ec4899",
    background: "#252525"
  },
  dropdownEmoji: { fontSize: "20px" },
  dropdownName: { fontSize: "14px", fontWeight: 500 },
  dropdownDesc: { fontSize: "10px", color: "#888" },

  muteBtn: {
    padding: "6px 12px",
    background: "#2a2a2a",
    border: "1px solid #444",
    borderRadius: "24px",
    color: "#fff",
    cursor: "pointer",
    fontSize: "12px"
  },

  videoContainer: {
    position: "relative",
    width: "100%",
    maxWidth: "500px",
    margin: "20px auto 10px auto",
    borderRadius: "16px",
    overflow: "hidden",
    background: "#000",
    aspectRatio: "16/9"
  },
  video: {
    width: "100%",
    height: "100%",
    objectFit: "cover"
  },
  audioIndicator: {
    position: "absolute",
    bottom: "10px",
    right: "10px",
    background: "rgba(0,0,0,0.6)",
    padding: "4px 8px",
    borderRadius: "20px",
    fontSize: "11px",
    color: "#fff"
  },

  chatArea: { flex: 1, overflow: "hidden", minHeight: 0 },
  messages: {
    height: "100%",
    overflowY: "auto",
    padding: "16px",
    display: "flex",
    flexDirection: "column",
    gap: "12px"
  },

  welcome: { textAlign: "center", padding: "30px 20px", color: "#666" },
  welcomeEmoji: { fontSize: "48px", marginBottom: "12px" },
  welcomeSmall: { fontSize: "12px", marginTop: "8px", opacity: 0.7 },

  message: { maxWidth: "80%", padding: "10px 14px", borderRadius: "16px" },
  userMessage: { alignSelf: "flex-end", background: "#3b82f6", borderRadius: "16px 4px 16px 16px" },
  assistantMessage: { alignSelf: "flex-start", background: "#1e1e1e", borderRadius: "4px 16px 16px 16px" },
  messageRole: { fontSize: "10px", opacity: 0.6, marginBottom: "4px" },
  messageContent: { fontSize: "14px", lineHeight: "1.4", wordBreak: "break-word" },

  typing: { alignSelf: "flex-start", background: "#1e1e1e", padding: "10px 16px", borderRadius: "16px", fontSize: "13px", color: "#aaa" },

  inputArea: {
    display: "flex",
    gap: "10px",
    padding: "12px 16px",
    background: "#111",
    borderTop: "1px solid #222"
  },
  input: {
    flex: 1,
    padding: "10px 14px",
    fontSize: "14px",
    borderRadius: "24px",
    border: "1px solid #333",
    background: "#1a1a1a",
    color: "#fff",
    outline: "none"
  },
  sendBtn: {
    padding: "10px 20px",
    fontSize: "14px",
    borderRadius: "24px",
    border: "none",
    background: "#3b82f6",
    color: "#fff",
    cursor: "pointer"
  }
};
