import React, { useState, useRef, useEffect } from "react";

// API 基础地址配置

export default function VideoStudio() {
  const [imageFile, setImageFile] = useState(null);
  const [audioFile, setAudioFile] = useState(null);
  const [imagePreview, setImagePreview] = useState(null);
  const [audioPreview, setAudioPreview] = useState(null);
  const [videoUrl, setVideoUrl] = useState(null);
  const [videoProgress, setVideoProgress] = useState(0);
  const [videoStatus, setVideoStatus] = useState("待命");
  const [taskId, setTaskId] = useState(null);
  const [generatedVideoUrl, setGeneratedVideoUrl] = useState(null);
  const [showConfirm, setShowConfirm] = useState(false);
  
  // 录音相关状态
  const [isRecording, setIsRecording] = useState(false);
  const [mediaRecorder, setMediaRecorder] = useState(null);
  const [audioChunks, setAudioChunks] = useState([]);
  const [audioBlob, setAudioBlob] = useState(null);
  const [audioLevel, setAudioLevel] = useState(0);
  const [recordingTime, setRecordingTime] = useState(0);
  
  // 引用
  const imageInputRef = useRef(null);
  const audioInputRef = useRef(null);
  const audioContextRef = useRef(null);
  const sourceRef = useRef(null);
  const analyserRef = useRef(null);
  const animationRef = useRef(null);
  const recordingTimerRef = useRef(null);
  const streamRef = useRef(null);

  // =========================
  // 录音相关函数
  // =========================
  const startRecording = async () => {
    if (!imagePreview) {
      alert("请先上传图片");
      return;
    }
    
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      
      // 设置音频可视化
      audioContextRef.current = new (window.AudioContext || window.webkitAudioContext)();
      analyserRef.current = audioContextRef.current.createAnalyser();
      analyserRef.current.fftSize = 256;
      sourceRef.current = audioContextRef.current.createMediaStreamSource(stream);
      sourceRef.current.connect(analyserRef.current);
      
      const dataArray = new Uint8Array(analyserRef.current.frequencyBinCount);
      
      const updateLevel = () => {
        if (!analyserRef.current) return;
        analyserRef.current.getByteFrequencyData(dataArray);
        const average = dataArray.reduce((a, b) => a + b, 0) / dataArray.length;
        setAudioLevel(average / 255);
        animationRef.current = requestAnimationFrame(updateLevel);
      };
      updateLevel();
      
      // 开始录音
      const recorder = new MediaRecorder(stream);
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          setAudioChunks(prev => [...prev, event.data]);
        }
      };
      
      recorder.onstop = () => {
        const blob = new Blob(audioChunks, { type: 'audio/wav' });
        const url = URL.createObjectURL(blob);
        setAudioBlob(blob);
        setAudioPreview(url);
        
        // 创建 File 对象用于上传
        const file = new File([blob], `recording_${Date.now()}.wav`, { type: 'audio/wav' });
        setAudioFile(file);
        
        // 清理可视化
        if (animationRef.current) {
          cancelAnimationFrame(animationRef.current);
        }
        if (audioContextRef.current) {
          audioContextRef.current.close();
        }
        setAudioLevel(0);
      };
      
      recorder.start(100);
      setMediaRecorder(recorder);
      setIsRecording(true);
      
      // 计时
      recordingTimerRef.current = setInterval(() => {
        setRecordingTime(prev => prev + 1);
      }, 1000);
      
    } catch (error) {
      console.error("录音失败:", error);
      alert("无法访问麦克风，请检查权限");
    }
  };
  
  const stopRecording = () => {
    if (mediaRecorder && isRecording) {
      mediaRecorder.stop();
      setIsRecording(false);
      if (recordingTimerRef.current) {
        clearInterval(recordingTimerRef.current);
      }
      if (streamRef.current) {
        streamRef.current.getTracks().forEach(track => track.stop());
      }
    }
  };
  
  const cancelRecording = () => {
    if (mediaRecorder && isRecording) {
      mediaRecorder.onstop = null;
      mediaRecorder.stop();
      setIsRecording(false);
      setAudioChunks([]);
      setAudioBlob(null);
      setRecordingTime(0);
      if (recordingTimerRef.current) {
        clearInterval(recordingTimerRef.current);
      }
      if (streamRef.current) {
        streamRef.current.getTracks().forEach(track => track.stop());
      }
      if (animationRef.current) {
        cancelAnimationFrame(animationRef.current);
      }
      if (audioContextRef.current) {
        audioContextRef.current.close();
      }
      setAudioLevel(0);
    }
  };
  
  const formatTime = (seconds) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  };
  
  // =========================
  // 图片上传
  // =========================
  const uploadImage = (e) => {
    const f = e.target.files[0];
    if (!f) return;

    if (!f.type.startsWith("image/")) {
      alert("请上传正确的图片");
      if (imageInputRef.current) {
        imageInputRef.current.value = "";
      }
      return;
    }

    setImageFile(f);
    setImagePreview(URL.createObjectURL(f));
    setVideoUrl(null);
    setGeneratedVideoUrl(null);
    setVideoStatus("待命");
    setVideoProgress(0);
    setTaskId(null);
    setShowConfirm(false);
  };

  const removeImage = () => {
    setImageFile(null);
    setImagePreview(null);
    if (imageInputRef.current) {
      imageInputRef.current.value = "";
    }
    removeAudio();
    setVideoUrl(null);
    setGeneratedVideoUrl(null);
    setTaskId(null);
    setVideoStatus("待命");
    setVideoProgress(0);
    setShowConfirm(false);
  };

  // =========================
  // 音频上传
  // =========================
  const uploadAudio = (e) => {
    const f = e.target.files[0];
    if (!f) return;

    if (!imagePreview) {
      alert("请先上传图片");
      if (audioInputRef.current) {
        audioInputRef.current.value = "";
      }
      return;
    }

    if (!f.type.startsWith("audio/")) {
      alert("请上传正确的语音格式");
      if (audioInputRef.current) {
        audioInputRef.current.value = "";
      }
      return;
    }

    setAudioFile(f);
    setAudioPreview(URL.createObjectURL(f));
    setVideoUrl(null);
    setGeneratedVideoUrl(null);
    setVideoStatus("待命");
    setVideoProgress(0);
    setTaskId(null);
    setShowConfirm(false);
    setAudioBlob(null);
  };

  const removeAudio = () => {
    setAudioFile(null);
    setAudioPreview(null);
    setAudioBlob(null);
    if (audioInputRef.current) {
      audioInputRef.current.value = "";
    }
    setVideoUrl(null);
    setGeneratedVideoUrl(null);
    setTaskId(null);
    setVideoStatus("待命");
    setVideoProgress(0);
    setShowConfirm(false);
  };

  // =========================
  // 轮询任务状态
  // =========================
  const pollStatus = async (taskId) => {
    const interval = setInterval(async () => {
      try {
        const res = await fetch(`/api/task/video/status/${taskId}`);
        const data = await res.json();
        
        console.log("任务状态:", data);
        
        if (data.status === 'completed') {
          setVideoProgress(100);
          setVideoStatus("生成完成");
          if (data.video_url) {
            setVideoUrl(data.video_url);
          }
          setShowConfirm(true);
          clearInterval(interval);
        } else if (data.status === 'failed') {
          setVideoStatus("失败");
          alert("视频生成失败: " + (data.error || "未知错误"));
          clearInterval(interval);
        } else if (data.status === 'processing') {
          setVideoProgress(50);
          setVideoStatus("处理中");
        } else if (data.status === 'queued') {
          setVideoProgress(20);
          setVideoStatus("排队中");
        }
      } catch (error) {
        console.error("查询状态失败:", error);
      }
    }, 2000);
  };

  // =========================
  // 生成视频
  // =========================
  const generateVideo = async () => {
    console.log("开始生成视频...");
    console.log("imageFile:", imageFile);
    console.log("audioFile:", audioFile);
    console.log("audioBlob:", audioBlob);
    
    if (!imageFile) {
      alert("请先上传图片");
      return;
    }

    if (!audioFile && !audioBlob) {
      alert("请先上传语音或录制语音");
      return;
    }

    const finalAudioFile = audioFile || new File([audioBlob], `recording_${Date.now()}.wav`, { type: 'audio/wav' });
    if (!audioFile && audioBlob) {
      setAudioFile(finalAudioFile);
    }

    setVideoStatus("提交中");
    setVideoProgress(10);
    setVideoUrl(null);
    setGeneratedVideoUrl(null);
    setShowConfirm(false);

    const formData = new FormData();
    formData.append('client_id', 'web_user');
    formData.append('workflow_id', 'video_generation');
    formData.append('image_file', imageFile);
    formData.append('audio_file', finalAudioFile);
    formData.append('mode', 'audio_sync_avatar');

    try {
      console.log("发送请求到:", `/api/task/video`);
      const res = await fetch(`/api/task/video`, {
        method: 'POST',
        body: formData
      });
      
      const data = await res.json();
      console.log("提交响应:", data);
      
      if (data.status === 'queued' && data.task_id) {
        setTaskId(data.task_id);
        setVideoStatus("排队中");
        setVideoProgress(20);
        pollStatus(data.task_id);
      } else {
        setVideoStatus("失败");
        alert("提交失败: " + JSON.stringify(data));
      }
    } catch (error) {
      console.error("提交失败:", error);
      setVideoStatus("失败");
      alert("提交失败: " + error.message);
    }
  };

  // =========================
  // 确认使用生成的视频
  // =========================
  const confirmVideo = () => {
    setGeneratedVideoUrl(videoUrl);
    setShowConfirm(false);
    setVideoStatus("已确认");
  };

  // =========================
  // 重新生成
  // =========================
  const regenerateVideo = () => {
    setVideoUrl(null);
    setGeneratedVideoUrl(null);
    setShowConfirm(false);
    setVideoStatus("待命");
    setVideoProgress(0);
    generateVideo();
  };

  // =========================
  // 重新选择素材
  // =========================
  const reselectMaterials = () => {
    setVideoUrl(null);
    setGeneratedVideoUrl(null);
    setShowConfirm(false);
    setVideoStatus("待命");
    setVideoProgress(0);
    setTaskId(null);
  };

  // =========================
  // 下载视频
  // =========================
  const downloadVideo = () => {
    const finalVideo = generatedVideoUrl || videoUrl;
    if (finalVideo) {
      const link = document.createElement('a');
      link.href = finalVideo;
      link.download = `ai_video_${Date.now()}.mp4`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    }
  };

  // 清理录音资源
  useEffect(() => {
    return () => {
      if (animationRef.current) {
        cancelAnimationFrame(animationRef.current);
      }
      if (recordingTimerRef.current) {
        clearInterval(recordingTimerRef.current);
      }
      if (streamRef.current) {
        streamRef.current.getTracks().forEach(track => track.stop());
      }
      if (audioContextRef.current) {
        audioContextRef.current.close();
      }
    };
  }, []);

  return (
    <div style={styles.panel}>
      <div style={styles.headerRow}>
        <h2 style={styles.title}>AI 视频工作台</h2>
        <div style={styles.badge}>{videoStatus}</div>
      </div>

      <div style={styles.grid}>
        {/* 输入区 */}
        <div style={styles.card}>
          <h3 style={styles.cardTitle}>素材输入</h3>

          <div style={styles.section}>
            <div style={styles.label}>① 上传图片</div>
            <input
              ref={imageInputRef}
              type="file"
              accept="image/*"
              onChange={uploadImage}
              style={styles.fileInput}
            />
            {imagePreview && (
              <div style={styles.previewContainer}>
                <img src={imagePreview} style={styles.preview} alt="preview" />
                <button onClick={removeImage} style={styles.btnSmall}>删除图片</button>
              </div>
            )}
          </div>

          <div style={styles.section}>
            <div style={styles.label}>② 上传语音 或 录制语音</div>
            
            {/* 录音区域 */}
            {!audioPreview && imagePreview && (
              <div style={styles.recordingContainer}>
                {!isRecording ? (
                  <button onClick={startRecording} style={styles.recordBtn}>
                    🎙️ 开始录音
                  </button>
                ) : (
                  <div style={styles.recordingActive}>
                    <div style={styles.waveformContainer}>
                      <div style={{ ...styles.waveformBar, height: `${audioLevel * 100}%` }} />
                      <div style={{ ...styles.waveformBar, height: `${audioLevel * 80}%` }} />
                      <div style={{ ...styles.waveformBar, height: `${audioLevel * 60}%` }} />
                      <div style={{ ...styles.waveformBar, height: `${audioLevel * 100}%` }} />
                      <div style={{ ...styles.waveformBar, height: `${audioLevel * 70}%` }} />
                      <div style={{ ...styles.waveformBar, height: `${audioLevel * 90}%` }} />
                    </div>
                    <div style={styles.recordingInfo}>
                      <span style={styles.recordingDot}></span>
                      <span>录音中 {formatTime(recordingTime)}</span>
                    </div>
                    <div style={styles.recordingActions}>
                      <button onClick={stopRecording} style={styles.stopBtn}>⏹️ 停止</button>
                      <button onClick={cancelRecording} style={styles.cancelBtn}>❌ 取消</button>
                    </div>
                  </div>
                )}
              </div>
            )}
            
            {/* 文件上传 */}
            <input
              ref={audioInputRef}
              type="file"
              accept="audio/*"
              onChange={uploadAudio}
              style={styles.fileInput}
              disabled={!imagePreview}
            />
            
            {audioPreview && (
              <div style={styles.previewContainer}>
                <audio controls src={audioPreview} style={styles.audio} />
                <button onClick={removeAudio} style={styles.btnSmall}>删除语音</button>
              </div>
            )}
          </div>

          <button onClick={generateVideo} style={styles.generateBtn} disabled={!imagePreview || (!audioFile && !audioBlob)}>
            🎬 开始生成视频
          </button>
          
          {(videoUrl || generatedVideoUrl) && (
            <button onClick={reselectMaterials} style={styles.reselectBtn}>
              🔄 重新选择素材
            </button>
          )}
        </div>

        {/* 输出区 */}
        <div style={styles.card}>
          <h3 style={styles.cardTitle}>视频结果</h3>

          <div style={styles.progressContainer}>
            <span>进度</span>
            <span>{videoProgress}%</span>
          </div>
          <div style={styles.barBg}>
            <div style={{ ...styles.bar, width: `${videoProgress}%` }} />
          </div>

          {!videoUrl && !generatedVideoUrl && (
            <div style={styles.empty}>视频结果将在这里显示</div>
          )}

          {/* 待确认的视频 */}
          {videoUrl && showConfirm && !generatedVideoUrl && (
            <div style={styles.resultContainer}>
              <video controls src={videoUrl} style={styles.video} />
              <div style={styles.confirmContainer}>
                <p style={styles.confirmText}>视频已生成，请确认效果</p>
                <div style={styles.confirmBtns}>
                  <button onClick={regenerateVideo} style={styles.regenBtn}>🔄 重新生成</button>
                  <button onClick={confirmVideo} style={styles.confirmBtn}>✅ 确认使用</button>
                </div>
              </div>
            </div>
          )}

          {/* 已确认的视频 */}
          {generatedVideoUrl && (
            <div style={styles.resultContainer}>
              <video controls src={generatedVideoUrl} style={styles.video} />
              <div style={styles.btnGroup}>
                <button onClick={regenerateVideo} style={styles.reBtn}>🔄 重新生成</button>
                <button onClick={downloadVideo} style={styles.downloadBtn}>⬇ 下载视频</button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

// ================= 响应式样式 =================
const styles = {
  panel: {
    background: "#111827",
    padding: "20px",
    borderRadius: "16px",
    color: "#fff",
    minHeight: "100vh",
    boxSizing: "border-box"
  },
  headerRow: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    marginBottom: "20px",
    flexWrap: "wrap",
    gap: "10px"
  },
  title: {
    fontSize: "clamp(18px, 5vw, 24px)",
    margin: 0
  },
  badge: {
    background: "#1e3a8a",
    padding: "6px 12px",
    borderRadius: "10px",
    fontSize: "clamp(12px, 4vw, 14px)",
    whiteSpace: "nowrap"
  },
  grid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))",
    gap: "20px"
  },
  card: {
    background: "#0f172a",
    padding: "20px",
    borderRadius: "16px"
  },
  cardTitle: {
    marginTop: 0,
    marginBottom: "16px",
    fontSize: "clamp(16px, 5vw, 18px)"
  },
  section: {
    marginBottom: "20px"
  },
  label: {
    color: "#93c5fd",
    fontSize: "clamp(12px, 4vw, 14px)",
    marginBottom: "8px"
  },
  fileInput: {
    width: "100%",
    padding: "10px",
    background: "#1f2937",
    border: "1px solid #374151",
    borderRadius: "8px",
    color: "#fff",
    cursor: "pointer",
    fontSize: "clamp(12px, 4vw, 14px)",
    boxSizing: "border-box",
    marginBottom: "10px"
  },
  previewContainer: {
    marginTop: "12px"
  },
  preview: {
    width: "100%",
    maxHeight: "200px",
    objectFit: "contain",
    borderRadius: "8px",
    marginBottom: "8px"
  },
  audio: {
    width: "100%",
    marginBottom: "8px"
  },
  btnSmall: {
    width: "100%",
    padding: "8px",
    background: "#1f2937",
    color: "#fff",
    border: "none",
    borderRadius: "8px",
    cursor: "pointer",
    fontSize: "clamp(12px, 4vw, 14px)"
  },
  recordingContainer: {
    marginBottom: "15px"
  },
  recordBtn: {
    width: "100%",
    padding: "12px",
    background: "#dc2626",
    color: "#fff",
    border: "none",
    borderRadius: "8px",
    cursor: "pointer",
    fontSize: "clamp(14px, 5vw, 16px)",
    fontWeight: "bold"
  },
  recordingActive: {
    background: "#1f2937",
    padding: "15px",
    borderRadius: "8px",
    textAlign: "center"
  },
  waveformContainer: {
    display: "flex",
    justifyContent: "center",
    alignItems: "center",
    gap: "8px",
    height: "60px",
    marginBottom: "10px"
  },
  waveformBar: {
    width: "8px",
    background: "#3b82f6",
    borderRadius: "4px",
    transition: "height 0.1s ease",
    minHeight: "5px"
  },
  recordingInfo: {
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    gap: "10px",
    marginBottom: "10px"
  },
  recordingDot: {
    width: "12px",
    height: "12px",
    background: "#ef4444",
    borderRadius: "50%",
    animation: "pulse 1s infinite"
  },
  recordingActions: {
    display: "flex",
    gap: "10px"
  },
  stopBtn: {
    flex: 1,
    padding: "10px",
    background: "#16a34a",
    color: "#fff",
    border: "none",
    borderRadius: "8px",
    cursor: "pointer"
  },
  cancelBtn: {
    flex: 1,
    padding: "10px",
    background: "#6b7280",
    color: "#fff",
    border: "none",
    borderRadius: "8px",
    cursor: "pointer"
  },
  generateBtn: {
    width: "100%",
    marginTop: "16px",
    padding: "12px",
    background: "linear-gradient(90deg, #2563eb, #7c3aed)",
    color: "#fff",
    border: "none",
    borderRadius: "12px",
    cursor: "pointer",
    fontSize: "clamp(14px, 5vw, 16px)",
    fontWeight: "bold"
  },
  reselectBtn: {
    width: "100%",
    marginTop: "10px",
    padding: "10px",
    background: "#6b7280",
    color: "#fff",
    border: "none",
    borderRadius: "8px",
    cursor: "pointer",
    fontSize: "clamp(12px, 4vw, 14px)"
  },
  progressContainer: {
    display: "flex",
    justifyContent: "space-between",
    marginBottom: "8px",
    fontSize: "clamp(12px, 4vw, 14px)"
  },
  barBg: {
    height: "10px",
    background: "#1f2937",
    borderRadius: "10px",
    overflow: "hidden",
    marginBottom: "20px"
  },
  bar: {
    height: "100%",
    background: "#8b5cf6",
    transition: "width 0.3s ease"
  },
  empty: {
    marginTop: "60px",
    textAlign: "center",
    color: "#94a3b8",
    fontSize: "clamp(12px, 4vw, 14px)"
  },
  resultContainer: {
    marginTop: "10px"
  },
  video: {
    width: "100%",
    borderRadius: "12px",
    marginBottom: "12px"
  },
  confirmContainer: {
    textAlign: "center"
  },
  confirmText: {
    marginBottom: "10px",
    color: "#93c5fd"
  },
  confirmBtns: {
    display: "flex",
    gap: "10px"
  },
  regenBtn: {
    flex: 1,
    padding: "10px",
    background: "#f59e0b",
    border: "none",
    borderRadius: "8px",
    cursor: "pointer",
    color: "#fff",
    fontSize: "clamp(12px, 4vw, 14px)"
  },
  confirmBtn: {
    flex: 1,
    padding: "10px",
    background: "#10b981",
    border: "none",
    borderRadius: "8px",
    cursor: "pointer",
    color: "#fff",
    fontSize: "clamp(12px, 4vw, 14px)"
  },
  btnGroup: {
    display: "flex",
    gap: "10px"
  },
  reBtn: {
    flex: 1,
    padding: "10px",
    background: "#f59e0b",
    border: "none",
    borderRadius: "8px",
    cursor: "pointer",
    color: "#fff",
    fontSize: "clamp(12px, 4vw, 14px)"
  },
  downloadBtn: {
    flex: 1,
    padding: "10px",
    background: "#16a34a",
    border: "none",
    borderRadius: "8px",
    cursor: "pointer",
    color: "#fff",
    fontSize: "clamp(12px, 4vw, 14px)"
  }
};

// 添加动画样式
const styleSheet = document.createElement("style");
styleSheet.textContent = `
  @keyframes pulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.5; }
  }
`;
document.head.appendChild(styleSheet);
