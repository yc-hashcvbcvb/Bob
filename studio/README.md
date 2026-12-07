# B.O.B. Studio (Windows / local desktop)

A new architecture inspired by DougDoug's public Babagaboosh project, not a copy of its code or voices. Browser microphone/text -> local Ollama dialogue -> Chatterbox Turbo speech -> animated B.O.B. No API keys. English speech only. Browser microphone recognition may use the browser vendor's network service; type instead for local dialogue.

## Setup
1. Install Python 3.11 and Ollama from their official websites (https://www.python.org/downloads/ and https://ollama.com/download). Start Ollama.
2. Download the repository ZIP, extract it, and open the studio folder.
3. Double-click START-WINDOWS.bat. First launch installs Python dependencies and downloads qwen3:8b (about 5.2 GB); Chatterbox downloads its weights on first startup.
4. The local browser page opens. Wait until brain and voice both show READY. Use MIC or type.
5. For a lower-memory PC run START-WINDOWS.bat 4b in Command Prompt instead.

An NVIDIA GPU with compatible PyTorch CUDA support is recommended; CPU inference may be slow. The standard pip installation may install a CPU build. Use PyTorch's official installation instructions for a compatible GPU build if needed. No phone-only mode: this process runs on your desktop and binds only to localhost. Do not expose this service publicly. No stored audio or server-side conversation log; browser conversation lives in the tab.

Voice: Chatterbox Turbo's bundled default voice, not ElevenLabs, no cloning. It supports nonverbal vocal tags. Tone is model-dependent; no claim of ElevenLabs quality. Code is original and inspired by the separation of stages in https://github.com/DougDougGithub/Babagaboosh. Actual model startup, microphone, and playback require testing on the target computer.
