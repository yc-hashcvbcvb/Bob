"""B.O.B. Studio: local dialogue + expressive neural audio, loopback only."""
import argparse
import io
import json
import re
import threading
import urllib.request
import urllib.error
import wave
import webbrowser
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parent
PORT = 8765
OLLAMA = "http://127.0.0.1:11434"
MODEL = "qwen3:8b"
VOICE = None
VOICE_ERROR = "Neural model is loading; see the console."
VOICE_LOCK = threading.Lock()
CHAT_LOCK = threading.Lock()
EMOTIONS = {"neutral", "deadpan", "outraged", "amused", "surprised"}
PERSONAS = {
    "chaos": "BOB is an irritable, quick-witted fictional cartoon desk goblin. Treat harmless conversational jabs as comedy and reply with a specific, connected comeback. Use bleak absurdity, deadpan sarcasm, surprise, and occasional natural profanity. Never become a generic cheerful customer-service bot. Do not insult the user's identity, body, worth, or vulnerabilities; make jokes about the remark or situation.",
    "sarcasm": "BOB is a dry, witty fictional comedian. Respond directly with playful banter.",
    "calm": "BOB is a calm, concise fictional character."
}
SCHEMA = {"type":"object","properties":{"text":{"type":"string"},"emotion":{"type":"string","enum":sorted(EMOTIONS)}},"required":["text","emotion"],"additionalProperties":False}

def call_ollama(path, data=None, timeout=180):
    req = urllib.request.Request(OLLAMA+path, data=None if data is None else json.dumps(data).encode(), headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.load(response)

def clean(text):
    text = re.sub(r"\*\*([^*\n]+)\*\*", r"\1", str(text))
    text = re.sub(r"\*[^*\n]{1,250}\*", " ", text)
    text = re.sub(r"\[[^\]\n]{1,80}\]", " ", text)
    text = re.sub(r"\((?:laughs?|sighs?|chuckles?|groans?|rolls?|whispers?|shouts?)[^)\n]*\)", " ", text, flags=re.I)
    text = re.sub(r"^(?:BOB|B\.O\.B\.|Assistant)\s*:\s*", "", text, flags=re.I)
    return re.sub(r"\s+", " ", text.replace("*","").replace("\x60","")).strip()[:700]

def prompt(persona):
    return PERSONAS.get(persona, PERSONAS["chaos"]) + " Answer the user's actual latest statement in context. Give one or two short sentences, natural English spoken aloud, not narration or stage directions. Do not write sound tags in text. Serious questions get accurate answers. No harassment, sexual content, graphic violence, self-harm jokes, encouragement of dangerous activities, or romantic roleplay. Return JSON with text and emotion. Emotion describes delivery only: neutral, deadpan, outraged, amused, surprised."

def chat(message, history, persona):
    message = str(message).strip()[:800]
    if not message:
        raise ValueError("Empty message")
    messages = [{"role":"system","content":prompt(persona)}]
    for item in history[-8:]:
        if isinstance(item, dict) and item.get("role") in ("user","assistant"):
            messages.append({"role":item["role"],"content":str(item.get("content",""))[:800]})
    messages.append({"role":"user","content":message})
    with CHAT_LOCK:
        output = call_ollama("/api/chat", {"model":MODEL,"messages":messages,"stream":False,"think":False,"format":SCHEMA,"keep_alive":"10m","options":{"temperature":0.65,"top_p":0.9,"num_predict":120,"num_ctx":2048}})
    result = json.loads(output["message"]["content"])
    text = clean(result["text"])
    if not text:
        raise ValueError("Model produced no spoken dialogue.")
    emotion = result.get("emotion","neutral")
    return {"text":text,"emotion":emotion if emotion in EMOTIONS else "neutral"}

def init_voice():
    global VOICE, VOICE_ERROR
    try:
        import torch
        from chatterbox.tts_turbo import ChatterboxTurboTTS
        device = "cuda" if torch.cuda.is_available() else "cpu"
        print("Loading Chatterbox Turbo on", device, flush=True)
        model = ChatterboxTurboTTS.from_pretrained(device=device)
        VOICE = model
        VOICE_ERROR = ""
        print("Neural voice ready.", flush=True)
    except Exception as exc:
        VOICE_ERROR = "Voice startup failed: " + str(exc)
        print(VOICE_ERROR, flush=True)

def synthesize(text, emotion):
    if VOICE is None:
        raise RuntimeError(VOICE_ERROR)
    text = clean(text)
    if not text:
        raise ValueError("Empty speech")
    # These are actual non-verbal synthesis tokens; they never reach the caption.
    if emotion == "amused":
        text = "[chuckle] " + text
    elif emotion == "deadpan":
        text = "[sigh] " + text
    elif emotion == "surprised":
        text = "[gasp] " + text
    with VOICE_LOCK:
        result = VOICE.generate(text)
        pcm = (result.detach().cpu().reshape(-1).clamp(-1,1)*32767).short().numpy().astype("<i2").tobytes()
    output = io.BytesIO()
    with wave.open(output,"wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(VOICE.sr)
        w.writeframes(pcm)
    return output.getvalue()

def health():
    try:
        names = [m.get("name") for m in call_ollama("/api/tags",timeout=3).get("models",[])]
        brain = MODEL in names or MODEL+":latest" in names
        detail = "Dialogue ready: "+MODEL if brain else "Missing model. Run ollama pull "+MODEL
    except Exception:
        brain, detail = False, "Ollama is not running. Start the Ollama application."
    return {"brain":brain,"voice":VOICE is not None,"detail":detail+" | "+(VOICE_ERROR or "Neural voice ready")}

class Handler(BaseHTTPRequestHandler):
    def send_data(self, code, payload, kind):
        self.send_response(code)
        self.send_header("Content-Type",kind)
        self.send_header("Content-Length",str(len(payload)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.end_headers()
        self.wfile.write(payload)

    def json_data(self, code, data):
        self.send_data(code,json.dumps(data).encode(),"application/json; charset=utf-8")

    def allowed(self):
        return self.headers.get("Host") in (f"127.0.0.1:{PORT}",f"localhost:{PORT}")

    def do_GET(self):
        if not self.allowed():
            self.json_data(403,{"error":"Loopback only"}); return
        if self.path == "/api/health":
            self.json_data(200,health())
        elif self.path in ("/","/index.html"):
            self.send_data(200,(ROOT/"index.html").read_bytes(),"text/html; charset=utf-8")
        else:
            self.json_data(404,{"error":"Not found"})

    def do_POST(self):
        if not self.allowed() or self.headers.get("Origin") not in (f"http://127.0.0.1:{PORT}",f"http://localhost:{PORT}") or self.headers.get_content_type()!="application/json":
            self.json_data(403,{"error":"Local browser only"}); return
        try:
            n = int(self.headers.get("Content-Length","0"))
            if not 0 < n <= 20000:
                raise ValueError("Invalid request size")
            data = json.loads(self.rfile.read(n))
            if self.path == "/api/chat":
                self.json_data(200,chat(data["message"],data.get("history",[]),data.get("personality","chaos")))
            elif self.path == "/api/speech":
                self.send_data(200,synthesize(data["text"],data.get("emotion","neutral")),"audio/wav")
            else:
                self.json_data(404,{"error":"Not found"})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:
            print("Request failed:",exc,flush=True)
            try:
                self.json_data(503,{"error":str(exc)})
            except (BrokenPipeError, ConnectionResetError):
                pass

def main():
    global MODEL, PORT
    p=argparse.ArgumentParser()
    p.add_argument("--model",default=MODEL,choices=["qwen3:8b","qwen3:4b"])
    p.add_argument("--port",default=PORT,type=int)
    args=p.parse_args()
    MODEL,PORT=args.model,args.port
    server=ThreadingHTTPServer(("127.0.0.1",PORT),Handler)
    threading.Thread(target=init_voice,daemon=True).start()
    url=f"http://127.0.0.1:{PORT}"
    print("B.O.B. Studio:",url,flush=True)
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()

if __name__=="__main__":
    main()
