module.exports = {
  apps: [
    // =====================================
    // Gateway (HTTP) - 端口 8000
    // =====================================
    {
      name: "gateway",
      script: "uvicorn",
      args: "backend.gateway.image_gateway:app --host 0.0.0.0 --port 8000 --workers 1 --proxy-headers --forwarded-allow-ips='*'",
      interpreter: "/home/computer01/miniconda3/envs/gradio_ui/bin/python",
      cwd: "/home/computer01/xiangmu02/ai_system",
      autorestart: true,
      watch: false,
      max_restarts: 20,
      restart_delay: 3000,
      env: {
        PYTHONPATH: "/home/computer01/xiangmu02/ai_system",
        PYTHONUNBUFFERED: "1"
      },
      error_file: "./logs/gateway-error.log",
      out_file: "./logs/gateway-out.log",
      log_date_format: "YYYY-MM-DD HH:mm:ss"
    },

    // =====================================
    // WebSocket Server (Realtime) - 端口 8001
    // =====================================
    {
      name: "gateway_ws",
      script: "uvicorn",
      args: "backend.gateway.ws_gateway:app --host 0.0.0.0 --port 8001 --workers 1 --proxy-headers --forwarded-allow-ips='*'",
      interpreter: "/home/computer01/miniconda3/envs/sadtalker_py310/bin/python",
      cwd: "/home/computer01/xiangmu02/ai_system",
      autorestart: true,
      watch: false,
      max_restarts: 20,
      restart_delay: 3000,
      env: {
        PYTHONPATH: "/home/computer01/xiangmu02/ai_system",
        PYTHONUNBUFFERED: "1"
      },
      error_file: "./logs/gateway-ws-error.log",
      out_file: "./logs/gateway-ws-out.log",
      log_date_format: "YYYY-MM-DD HH:mm:ss"
    },

    // =====================================
    // Video Gateway (独立服务) - 端口 8002
    // =====================================
    {
      name: "video_gateway",
      script: "uvicorn",
      args: "backend.gateway.video_gateway:app --host 0.0.0.0 --port 8002 --workers 1 --proxy-headers --forwarded-allow-ips='*'",
      interpreter: "/home/computer01/miniconda3/envs/sadtalker_py310/bin/python",
      cwd: "/home/computer01/xiangmu02/ai_system",
      autorestart: true,
      watch: false,
      max_restarts: 20,
      restart_delay: 3000,
      env: {
        PYTHONPATH: "/home/computer01/xiangmu02/ai_system",
        PYTHONUNBUFFERED: "1",
        CUDA_VISIBLE_DEVICES: "0"
      },
      error_file: "./logs/video_gateway-error.log",
      out_file: "./logs/video_gateway-out.log",
      log_date_format: "YYYY-MM-DD HH:mm:ss"
    },

    // =====================================
    // XTTS Gateway (语音合成) - 端口 8003
    // =====================================
    {
      name: "xtts_gateway",
      script: "uvicorn",
      args: "backend.gateway.xtts_gateway:app --host 0.0.0.0 --port 8003 --workers 1 --proxy-headers --forwarded-allow-ips='*'",
      interpreter: "/home/computer01/miniconda3/envs/xtts_env_py310/bin/python",
      cwd: "/home/computer01/xiangmu02/ai_system",
      autorestart: true,
      watch: false,
      max_restarts: 20,
      restart_delay: 3000,
      env: {
        PYTHONPATH: "/home/computer01/xiangmu02/ai_system",
        PYTHONUNBUFFERED: "1",
        CUDA_VISIBLE_DEVICES: "0",
        TTS_HOME: "/home/computer01/xiangmu02/ai_system/.tts_cache",
        HF_HOME: "/home/computer01/xiangmu02/ai_system/.huggingface"
      },
      error_file: "./logs/xtts_gateway-error.log",
      out_file: "./logs/xtts_gateway-out.log",
      log_date_format: "YYYY-MM-DD HH:mm:ss"
    },

    // =====================================
    // Digital Human Agent (智能路由) - 端口 8004
    // =====================================
    {
      name: "digitalhuman_agent",
      script: "uvicorn",
      args: "backend.gateway.digitalhuman_api:app --host 0.0.0.0 --port 8004 --workers 1 --proxy-headers --forwarded-allow-ips='*'",
      interpreter: "/home/computer01/miniconda3/envs/sadtalker_py310/bin/python",
      cwd: "/home/computer01/xiangmu02/ai_system",
      autorestart: true,
      watch: false,
      max_restarts: 20,
      restart_delay: 3000,
      env: {
        PYTHONPATH: "/home/computer01/xiangmu02/ai_system",
        PYTHONUNBUFFERED: "1",
        DASHSCOPE_API_KEY: process.env.DASHSCOPE_API_KEY || ""
      },
      error_file: "./logs/digitalhuman_agent-error.log",
      out_file: "./logs/digitalhuman_agent-out.log",
      log_date_format: "YYYY-MM-DD HH:mm:ss"
    },

    // =====================================
    // Voice-Pro API (视频翻译 + 字幕 + 配音) - 端口 8006
    // =====================================
    {
      name: "voice_pro_api",
      script: "/home/computer01/xiangmu02/ai_system/voice-pro/installer_files/env/bin/python",
      args: "voice_api.py",
      cwd: "/home/computer01/xiangmu02/ai_system/voice-pro",
      autorestart: true,
      watch: false,
      max_restarts: 10,
      restart_delay: 3000,
      env: {
        PYTHONPATH: "/home/computer01/xiangmu02/ai_system:/home/computer01/xiangmu02/ai_system/voice-pro",
        PYTHONUNBUFFERED: "1",
        CUDA_VISIBLE_DEVICES: "0",
        REDIS_HOST: "localhost",
        REDIS_PORT: "6379"
      },
      error_file: "./logs/voice_pro_api-error.log",
      out_file: "./logs/voice_pro_api-out.log",
      log_date_format: "YYYY-MM-DD HH:mm:ss"
    },

    // =====================================
    // GPT-SoVITS (语音克隆) - 端口 8007
    // =====================================
    {
      name: "gpt_sovits",
      script: "/home/computer01/miniconda3/envs/gptsovits310/bin/python",
      args: "api_v2.py -p 8007",
      cwd: "/home/computer01/xiangmu02/ai_system/GPT-SoVITS",
      autorestart: true,
      watch: false,
      max_restarts: 10,
      restart_delay: 3000,
      env: {
        PYTHONPATH: "/home/computer01/xiangmu02/ai_system/GPT-SoVITS",
        PYTHONUNBUFFERED: "1",
        CUDA_VISIBLE_DEVICES: "0"
      },
      error_file: "./logs/gpt_sovits-error.log",
      out_file: "./logs/gpt_sovits-out.log",
      log_date_format: "YYYY-MM-DD HH:mm:ss"
    },

    // =====================================
    // DiariZen API (说话人分离) - 端口 8008
    // =====================================
    {
      name: "diarizen_api",
      script: "/home/computer01/xiangmu02/ai_system/DiariZen/diarizen_api.py",
      args: "",
      interpreter: "/home/computer01/miniconda3/envs/diarizen/bin/python",
      cwd: "/home/computer01/xiangmu02/ai_system/DiariZen",
      autorestart: true,
      watch: false,
      max_restarts: 10,
      restart_delay: 3000,
      env: {
        PYTHONPATH: "/home/computer01/xiangmu02/ai_system/DiariZen",
        PYTHONUNBUFFERED: "1"
      },
      error_file: "./logs/diarizen_api-error.log",
      out_file: "./logs/diarizen_api-out.log",
      log_date_format: "YYYY-MM-DD HH:mm:ss"
    },

    // =====================================
    // Image Worker
    // =====================================
    {
      name: "worker_image",
      script: "backend/workers/worker_image.py",
      interpreter: "/home/computer01/miniconda3/envs/sadtalker_py310/bin/python",
      cwd: "/home/computer01/xiangmu02/ai_system",
      autorestart: true,
      watch: false,
      max_restarts: 20,
      restart_delay: 3000,
      env: {
        PYTHONPATH: "/home/computer01/xiangmu02/ai_system",
        PYTHONUNBUFFERED: "1",
        CUDA_VISIBLE_DEVICES: "0"
      },
      error_file: "./logs/worker_image-error.log",
      out_file: "./logs/worker_image-out.log",
      log_date_format: "YYYY-MM-DD HH:mm:ss"
    },

    // =====================================
    // SadTalker Worker
    // =====================================
    {
      name: "worker_sadtalker",
      script: "/home/computer01/miniconda3/envs/sadtalker_py310/bin/python",
      args: "backend/workers/worker_sadtalker.py",
      cwd: "/home/computer01/xiangmu02/ai_system",
      autorestart: true,
      watch: false,
      max_restarts: 10,
      restart_delay: 3000,
      env: {
        PATH: "/home/computer01/miniconda3/envs/sadtalker_py310/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
        PYTHONPATH: "",
        PYTHONUNBUFFERED: "1",
        CUDA_VISIBLE_DEVICES: "0",
        LD_LIBRARY_PATH: "/home/computer01/miniconda3/envs/sadtalker_py310/lib:$LD_LIBRARY_PATH"
      },
      error_file: "./logs/sadtalker-error.log",
      out_file: "./logs/sadtalker-out.log",
      log_date_format: "YYYY-MM-DD HH:mm:ss"
    },

    // =====================================
    // Voice Clone Worker
    // =====================================
    {
      name: "worker_voice_clone",
      script: "backend/workers/worker_voice_clone.py",
      interpreter: "/home/computer01/miniconda3/envs/xtts_env_py310/bin/python",
      cwd: "/home/computer01/xiangmu02/ai_system",
      autorestart: true,
      watch: false,
      max_restarts: 20,
      restart_delay: 3000,
      env: {
        PYTHONPATH: "/home/computer01/xiangmu02/ai_system",
        PYTHONUNBUFFERED: "1",
        CUDA_VISIBLE_DEVICES: "0",
        XTTS_GATEWAY_URL: "http://localhost:8003",
        XTTS_TIMEOUT: "60"
      },
      error_file: "./logs/worker_voice_clone-error.log",
      out_file: "./logs/worker_voice_clone-out.log",
      log_date_format: "YYYY-MM-DD HH:mm:ss"
    }
  ]
};
