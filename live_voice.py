from __future__ import annotations

import streamlit as st


VOICE_HTML = """
<section id="mg-live">
    <div class="mg-live-top">
        <div class="mg-live-brand">
            <div class="mg-orb" id="mg-orb"><span id="mg-orb-icon">✦</span></div>
            <div>
                <div class="mg-eyebrow">MEDGUIDE · LIVE</div>
                <h2 id="mg-title">Ready when you are</h2>
                <p id="mg-status">Start a conversation and speak naturally.</p>
            </div>
        </div>

        <div class="mg-live-actions">
            <button id="mg-start" type="button">Start talking</button>
            <button id="mg-mute" type="button" hidden>Mute mic</button>
            <button id="mg-end" type="button" hidden>End call</button>
        </div>
    </div>

    <div class="mg-wave" id="mg-wave" aria-hidden="true">
        <i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i>
    </div>

    <div class="mg-transcript-head">
        <span>Conversation</span>
        <div>
            <button id="mg-clear" type="button">Clear</button>
            <button id="mg-download" type="button">Download</button>
        </div>
    </div>

    <div class="mg-transcript" id="mg-transcript">
        <div class="mg-empty" id="mg-empty">
            Your conversation will appear here. Pause briefly when you finish a thought.
        </div>
    </div>

    <section class="mg-sources" id="mg-sources" hidden>
        <strong>Sources used for the latest answer</strong>
        <div id="mg-source-list"></div>
    </section>

    <p class="mg-note">
        Educational information only. Mute your microphone when you do not want MedGuide interrupted.
    </p>
</section>
"""

VOICE_CSS = """
#mg-live {
    box-sizing: border-box;
    min-height: 580px;
    padding: 26px;
    overflow: hidden;
    border: 1px solid rgba(148, 163, 184, .22);
    border-radius: 24px;
    background:
        radial-gradient(circle at 8% 0%, rgba(47, 158, 129, .18), transparent 31%),
        radial-gradient(circle at 92% 100%, rgba(98, 81, 202, .16), transparent 34%),
        #0d141d;
    color: #eef4f6;
    font-family: Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
}

.mg-live-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 18px;
}

.mg-live-brand {
    display: flex;
    align-items: center;
    gap: 15px;
}

.mg-orb {
    width: 64px;
    height: 64px;
    display: grid;
    place-items: center;
    border: 1px solid rgba(93, 238, 185, .55);
    border-radius: 50%;
    background: rgba(49, 202, 147, .13);
    color: #75f2c0;
    box-shadow: 0 0 0 8px rgba(91, 231, 181, .05);
    transition: .25s ease;
}

.mg-orb.listening {
    animation: mg-pulse 1.35s infinite ease-in-out;
}

.mg-orb.thinking {
    animation: mg-spin 1s infinite linear;
    color: #f6c663;
    border-color: rgba(246, 198, 99, .65);
}

.mg-orb.speaking {
    animation: mg-pulse .72s infinite ease-in-out;
    color: #a99cff;
    border-color: rgba(169, 156, 255, .65);
}

#mg-orb-icon {
    font-size: 25px;
}

.mg-eyebrow {
    color: #86a7b2;
    font-size: 11px;
    font-weight: 800;
    letter-spacing: .12em;
}

#mg-title {
    margin: 4px 0 2px;
    color: #f7fafb;
    font-size: 21px;
    line-height: 1.15;
}

#mg-status {
    margin: 0;
    color: #a9bac0;
    font-size: 14px;
}

.mg-live-actions,
.mg-transcript-head > div {
    display: flex;
    gap: 9px;
}

.mg-live-actions button,
.mg-transcript-head button {
    border: 1px solid rgba(150, 174, 185, .32);
    border-radius: 11px;
    cursor: pointer;
    background: rgba(255, 255, 255, .05);
    color: #eef4f6;
    font: inherit;
    font-weight: 700;
}

.mg-live-actions button {
    min-width: 105px;
    padding: 11px 15px;
}

.mg-transcript-head button {
    padding: 6px 9px;
    color: #abc1c9;
    font-size: 12px;
}

#mg-start {
    border-color: transparent;
    background: linear-gradient(135deg, #139b78, #286dcc);
    color: white;
}

#mg-mute {
    border-color: rgba(246, 198, 99, .42);
    color: #f6d47e;
}

#mg-mute.muted {
    background: rgba(246, 198, 99, .15);
    color: #ffe49a;
}

.mg-live-actions button:hover,
.mg-transcript-head button:hover {
    filter: brightness(1.16);
}

.mg-wave {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 5px;
    height: 60px;
    margin: 17px 0;
    border-top: 1px solid rgba(148, 163, 184, .14);
    border-bottom: 1px solid rgba(148, 163, 184, .14);
}

.mg-wave i {
    width: 4px;
    height: 9px;
    border-radius: 10px;
    background: #50727a;
}

.mg-wave.active i {
    background: #62e5b0;
    animation: mg-wave 1s infinite ease-in-out;
}

.mg-wave.active i:nth-child(2) { animation-delay: .1s; }
.mg-wave.active i:nth-child(3) { animation-delay: .2s; }
.mg-wave.active i:nth-child(4) { animation-delay: .3s; }
.mg-wave.active i:nth-child(5) { animation-delay: .4s; }
.mg-wave.active i:nth-child(6) { animation-delay: .3s; }
.mg-wave.active i:nth-child(7) { animation-delay: .2s; }
.mg-wave.active i:nth-child(8) { animation-delay: .1s; }

.mg-transcript-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    color: #93aab1;
    font-size: 12px;
    font-weight: 800;
    letter-spacing: .08em;
    text-transform: uppercase;
}

.mg-transcript {
    display: flex;
    flex-direction: column;
    gap: 11px;
    min-height: 225px;
    max-height: 270px;
    overflow-y: auto;
    margin-top: 10px;
    padding: 4px 2px 4px 0;
}

.mg-message {
    max-width: 84%;
    padding: 12px 14px;
    border: 1px solid rgba(148, 163, 184, .18);
    border-radius: 15px;
    line-height: 1.45;
    font-size: 14px;
}

.mg-message.user {
    align-self: flex-end;
    border-bottom-right-radius: 4px;
    background: linear-gradient(135deg, rgba(18, 142, 111, .45), rgba(38, 92, 171, .42));
}

.mg-message.agent {
    align-self: flex-start;
    border-bottom-left-radius: 4px;
    background: rgba(255, 255, 255, .055);
}

.mg-speaker {
    display: block;
    margin-bottom: 4px;
    color: #8ca3aa;
    font-size: 10px;
    font-weight: 800;
    letter-spacing: .1em;
}

.mg-empty {
    margin: auto 0;
    padding: 26px;
    border: 1px dashed rgba(148, 163, 184, .26);
    border-radius: 15px;
    color: #89a0a8;
    line-height: 1.5;
    text-align: center;
}

.mg-sources {
    margin-top: 14px;
    padding: 12px;
    border: 1px solid rgba(104, 185, 228, .22);
    border-radius: 12px;
    background: rgba(54, 111, 148, .10);
    color: #b7d8e9;
    font-size: 12px;
    line-height: 1.55;
}

.mg-sources strong {
    display: block;
    margin-bottom: 5px;
    color: #d5ecf8;
}

.mg-source-item {
    padding: 2px 0;
}

.mg-note {
    margin: 17px 0 0;
    color: #70878e;
    font-size: 12px;
    line-height: 1.45;
}

@keyframes mg-pulse {
    50% {
        transform: scale(1.09);
        box-shadow: 0 0 0 14px rgba(91, 231, 181, .03);
    }
}

@keyframes mg-spin {
    to { transform: rotate(360deg); }
}

@keyframes mg-wave {
    50% { height: 40px; }
}
"""

VOICE_JS = """
const INSTANCES = new WeakMap();

const VOLUME_THRESHOLD = 0.006;
const SILENCE_MS = 900;
const QUIET_HINT_MS = 9000;

function encodeBase64(blob) {
    return new Promise((resolve) => {
        const reader = new FileReader();
        reader.onloadend = () => resolve(reader.result.split(",")[1]);
        reader.readAsDataURL(blob);
    });
}

function audioUrl(base64, mime) {
    const raw = atob(base64);
    const bytes = new Uint8Array(raw.length);

    for (let index = 0; index < raw.length; index += 1) {
        bytes[index] = raw.charCodeAt(index);
    }

    return URL.createObjectURL(
        new Blob([bytes], { type: mime || "audio/mpeg" })
    );
}

function createInstance(component) {
    const root = component.parentElement.querySelector("#mg-live");

    const app = {
        component,
        root,
        active: false,
        muted: false,
        mode: "idle",
        socket: null,
        stream: null,
        audioContext: null,
        analyser: null,
        recorder: null,
        chunks: [],
        speakingAudio: null,
        audioQueue: [],
        serverDone: false,
        turn: 0,
        heardSpeech: false,
        lastSoundAt: 0,
        startedListeningAt: 0,
        quietHintShown: false,
        frame: null,
        history: [],
        latestSources: [],

        title: root.querySelector("#mg-title"),
        status: root.querySelector("#mg-status"),
        orb: root.querySelector("#mg-orb"),
        icon: root.querySelector("#mg-orb-icon"),
        wave: root.querySelector("#mg-wave"),
        transcript: root.querySelector("#mg-transcript"),
        empty: root.querySelector("#mg-empty"),
        sourceBox: root.querySelector("#mg-sources"),
        sourceList: root.querySelector("#mg-source-list"),
        start: root.querySelector("#mg-start"),
        mute: root.querySelector("#mg-mute"),
        end: root.querySelector("#mg-end"),
        clear: root.querySelector("#mg-clear"),
        download: root.querySelector("#mg-download"),
    };

    function setState(mode, title, status) {
        app.mode = mode;
        app.title.textContent = title;
        app.status.textContent = status;

        app.orb.classList.remove("listening", "thinking", "speaking");
        app.wave.classList.remove("active");

        if (mode === "listening") {
            app.orb.classList.add("listening");
            app.wave.classList.add("active");
            app.icon.textContent = "◉";
        } else if (mode === "thinking") {
            app.orb.classList.add("thinking");
            app.icon.textContent = "◌";
        } else if (mode === "speaking") {
            app.orb.classList.add("speaking");
            app.wave.classList.add("active");
            app.icon.textContent = "✦";
        } else {
            app.icon.textContent = "✦";
        }
    }

    function addMessage(who, text) {
        if (!text) return;

        if (app.empty) {
            app.empty.remove();
            app.empty = null;
        }

        const card = document.createElement("div");
        card.className = `mg-message ${who}`;

        const label = document.createElement("span");
        label.className = "mg-speaker";
        label.textContent = who === "user" ? "YOU" : "MEDGUIDE";

        const body = document.createElement("div");
        body.textContent = text;

        card.append(label, body);
        app.transcript.appendChild(card);
        app.transcript.scrollTop = app.transcript.scrollHeight;

        app.history.push({
            speaker: who === "user" ? "You" : "MedGuide",
            text,
        });
    }

    function showSources(sources) {
        app.latestSources = Array.isArray(sources) ? sources : [];
        app.sourceList.replaceChildren();

        if (!app.latestSources.length) {
            app.sourceBox.hidden = true;
            return;
        }

        app.latestSources.forEach((source) => {
            const item = document.createElement("div");
            item.className = "mg-source-item";
            item.textContent = `• ${source}`;
            app.sourceList.appendChild(item);
        });

        app.sourceBox.hidden = false;
    }

    function clearTranscript() {
        app.history = [];
        app.latestSources = [];
        app.transcript.replaceChildren();

        const empty = document.createElement("div");
        empty.id = "mg-empty";
        empty.className = "mg-empty";
        empty.textContent =
            "Transcript cleared. Your current voice call can continue.";
        app.transcript.appendChild(empty);
        app.empty = empty;

        app.sourceBox.hidden = true;
        app.sourceList.replaceChildren();
    }

    function downloadTranscript() {
        const lines = [
            "MedGuide Live Conversation",
            `Downloaded: ${new Date().toLocaleString()}`,
            "",
        ];

        app.history.forEach((message) => {
            lines.push(`${message.speaker}: ${message.text}`, "");
        });

        if (app.latestSources.length) {
            lines.push("Latest sources:");
            app.latestSources.forEach((source) => lines.push(`- ${source}`));
            lines.push("");
        }

        lines.push(
            "Educational information only — not a diagnosis. Seek professional medical care for personal advice."
        );

        const blob = new Blob([lines.join("\\n")], {
            type: "text/plain;charset=utf-8",
        });

        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");

        link.href = url;
        link.download = "medguide-live-conversation.txt";
        link.click();

        URL.revokeObjectURL(url);
    }

    function socketUrl() {
        const base = String(
            app.component.data?.backend_url || "http://127.0.0.1:8000"
        );

        const protocol = base.startsWith("https://") ? "wss://" : "ws://";
        const host = base.replace(/^https?:\\/\\//, "").replace(/\\/$/, "");
        const session = encodeURIComponent(
            app.component.data?.session_id || ""
        );

        return `${protocol}${host}/ws/voice?session_id=${session}`;
    }

    function send(payload) {
        if (app.socket && app.socket.readyState === WebSocket.OPEN) {
            app.socket.send(JSON.stringify(payload));
        }
    }

    function stopSpeech() {
        app.audioQueue = [];

        if (app.speakingAudio) {
            app.speakingAudio.pause();
            app.speakingAudio.currentTime = 0;
            app.speakingAudio = null;
        }

        window.speechSynthesis?.cancel();
    }

    function beginListening() {
        if (!app.active) return;

        app.serverDone = false;
        app.heardSpeech = false;
        app.startedListeningAt = performance.now();
        app.quietHintShown = false;

        if (app.muted) {
            setState(
                "idle",
                "Microphone muted",
                "Unmute your microphone when you are ready to speak."
            );
            return;
        }

        setState(
            "listening",
            "Listening",
            "Speak naturally. Pause when you finish."
        );
    }

    function playNext() {
        if (!app.active || app.speakingAudio || !app.audioQueue.length) {
            if (
                app.active &&
                app.serverDone &&
                !app.speakingAudio &&
                !app.audioQueue.length
            ) {
                beginListening();
            }
            return;
        }

        const item = app.audioQueue.shift();

        if (!item.audio) {
            if ("speechSynthesis" in window) {
                const utterance = new SpeechSynthesisUtterance(item.text);
                utterance.onend = playNext;
                speechSynthesis.speak(utterance);
            } else {
                playNext();
            }
            return;
        }

        const url = audioUrl(item.audio, item.mime);
        const player = new Audio(url);
        app.speakingAudio = player;

        setState(
            "speaking",
            "MedGuide is speaking",
            app.muted
                ? "Your microphone is muted."
                : "Speak at any time to interrupt."
        );

        player.onended = () => {
            URL.revokeObjectURL(url);
            app.speakingAudio = null;
            playNext();
        };

        player.onerror = () => {
            URL.revokeObjectURL(url);
            app.speakingAudio = null;
            playNext();
        };

        player.play().catch(() => {
            app.speakingAudio = null;
            setState(
                "speaking",
                "Reply ready",
                "Click the page once, then continue your conversation."
            );
        });
    }

    function sendRecording() {
        const mime = app.recorder?.mimeType || "audio/webm";
        const blob = new Blob(app.chunks, { type: mime });

        if (blob.size < 1500) {
            beginListening();
            return;
        }

        setState("thinking", "Thinking", "Understanding your question…");

        encodeBase64(blob).then((audio) => {
            app.turn += 1;
            send({
                type: "utterance",
                turn: app.turn,
                audio,
            });
        });
    }

    function stopRecording() {
        if (app.recorder && app.recorder.state === "recording") {
            app.recorder.stop();
        }
    }

    function startRecording() {
        if (!app.stream || !app.active || app.muted) return;

        if (app.recorder && app.recorder.state === "recording") {
            return;
        }

        app.chunks = [];

        const options = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
            ? { mimeType: "audio/webm;codecs=opus" }
            : undefined;

        try {
            app.recorder = new MediaRecorder(app.stream, options);

            app.recorder.ondataavailable = (event) => {
                if (event.data.size > 0) {
                    app.chunks.push(event.data);
                }
            };

            app.recorder.onstop = sendRecording;
            app.recorder.start();
        } catch {
            setState(
                "idle",
                "Recording unavailable",
                "This browser cannot create a voice recording."
            );
        }
    }

    function interruptAndSpeak() {
        if (app.muted) return;

        stopSpeech();
        send({ type: "interrupt" });
        startRecording();

        setState("listening", "Listening", "Go ahead — I am listening.");
    }

    function watchMicrophone() {
        if (!app.active || !app.analyser) return;

        if (app.muted) {
            app.frame = requestAnimationFrame(watchMicrophone);
            return;
        }

        const values = new Uint8Array(app.analyser.fftSize);
        app.analyser.getByteTimeDomainData(values);

        let total = 0;
        for (const value of values) {
            total += Math.abs((value - 128) / 128);
        }

        const volume = total / values.length;
        const now = performance.now();

        if (volume > VOLUME_THRESHOLD) {
            if (!app.heardSpeech) {
                app.heardSpeech = true;

                if (app.mode === "speaking" || app.mode === "thinking") {
                    interruptAndSpeak();
                } else {
                    startRecording();
                }
            }

            app.lastSoundAt = now;
        }

        if (
            app.heardSpeech &&
            app.recorder &&
            app.recorder.state === "recording" &&
            now - app.lastSoundAt > SILENCE_MS
        ) {
            app.heardSpeech = false;
            stopRecording();
        }

        if (
            app.mode === "listening" &&
            !app.heardSpeech &&
            !app.quietHintShown &&
            now - app.startedListeningAt > QUIET_HINT_MS
        ) {
            app.quietHintShown = true;
            app.status.textContent =
                "I cannot hear a microphone signal. Check your selected input device.";
        }

        app.frame = requestAnimationFrame(watchMicrophone);
    }

    function toggleMute() {
        if (!app.stream) return;

        app.muted = !app.muted;

        app.stream.getAudioTracks().forEach((track) => {
            track.enabled = !app.muted;
        });

        if (app.muted) {
            app.mute.textContent = "Unmute mic";
            app.mute.classList.add("muted");

            setState(
                app.speakingAudio ? "speaking" : "idle",
                "Microphone muted",
                "MedGuide cannot be interrupted by your voice."
            );
        } else {
            app.mute.textContent = "Mute mic";
            app.mute.classList.remove("muted");

            if (!app.speakingAudio) {
                beginListening();
            } else {
                app.status.textContent =
                    "Microphone is on. Speak at any time to interrupt.";
            }
        }
    }

    function handleMessage(event) {
        let message;

        try {
            message = JSON.parse(event.data);
        } catch {
            return;
        }

        if (message.type === "ready") {
            setState("thinking", "Connecting", "Preparing your conversation…");
        }

        if (message.type === "state" && message.state === "thinking") {
            setState("thinking", "Thinking", "Searching your medical library…");
        }

        if (message.type === "user_text") {
            addMessage("user", message.text);
        }

        if (message.type === "sentence") {
            addMessage("agent", message.text);

            app.audioQueue.push({
                text: message.text,
                audio: message.audio,
                mime: message.mime,
            });

            playNext();
        }

        if (message.type === "done") {
            app.serverDone = true;
            showSources(message.sources);
            playNext();
        }

        if (message.type === "no_speech") {
            beginListening();
            app.status.textContent = "I did not catch that. Please try again.";
        }

        if (message.type === "error") {
            setState(
                "listening",
                "Something went wrong",
                message.message || "Please try again."
            );
        }
    }

    async function startCall() {
        try {
            app.stream = await navigator.mediaDevices.getUserMedia({
                audio: {
                    echoCancellation: true,
                    noiseSuppression: true,
                    autoGainControl: true,
                },
            });

            app.audioContext = new AudioContext();
            await app.audioContext.resume();

            const source = app.audioContext.createMediaStreamSource(app.stream);
            app.analyser = app.audioContext.createAnalyser();
            app.analyser.fftSize = 1024;
            source.connect(app.analyser);

            app.active = true;
            app.muted = false;

            app.start.hidden = true;
            app.mute.hidden = false;
            app.end.hidden = false;

            app.mute.textContent = "Mute mic";
            app.mute.classList.remove("muted");

            app.socket = new WebSocket(socketUrl());

            app.socket.onopen = () => {
                send({ type: "start", greeting: true });
                beginListening();
                watchMicrophone();
            };

            app.socket.onmessage = handleMessage;

            app.socket.onerror = () => {
                setState(
                    "idle",
                    "Connection problem",
                    "Could not reach the live voice service."
                );
            };

            app.socket.onclose = () => {
                if (app.active) {
                    app.active = false;
                    app.start.hidden = false;
                    app.mute.hidden = true;
                    app.end.hidden = true;

                    setState(
                        "idle",
                        "Conversation disconnected",
                        "Press Start talking to reconnect."
                    );
                }
            };
        } catch {
            setState(
                "idle",
                "Microphone unavailable",
                "Allow microphone access and select the correct input device."
            );
        }
    }

    function endCall() {
        app.active = false;

        if (app.frame) {
            cancelAnimationFrame(app.frame);
            app.frame = null;
        }

        stopRecording();
        stopSpeech();

        if (app.socket) {
            app.socket.close();
            app.socket = null;
        }

        if (app.stream) {
            app.stream.getTracks().forEach((track) => track.stop());
            app.stream = null;
        }

        if (app.audioContext) {
            app.audioContext.close();
            app.audioContext = null;
        }

        app.analyser = null;
        app.recorder = null;
        app.muted = false;

        app.start.hidden = false;
        app.mute.hidden = true;
        app.end.hidden = true;

        setState(
            "idle",
            "Call ended",
            "Start a new voice conversation whenever you are ready."
        );
    }

    app.start.onclick = startCall;
    app.mute.onclick = toggleMute;
    app.end.onclick = endCall;
    app.clear.onclick = clearTranscript;
    app.download.onclick = downloadTranscript;

    app.update = (component) => {
        app.component = component;
    };

    app.dispose = endCall;

    return app;
}

export default function(component) {
    let app = INSTANCES.get(component.parentElement);

    if (!app) {
        app = createInstance(component);
        INSTANCES.set(component.parentElement, app);
    }

    app.update(component);

    return () => {
        app.dispose();
        INSTANCES.delete(component.parentElement);
    };
}
"""

_COMPONENT = st.components.v2.component(
    "medguide.realtime_voice",
    html=VOICE_HTML,
    css=VOICE_CSS,
    js=VOICE_JS,
)


def live_voice_console(
    *,
    backend_url: str,
    session_id: str,
    key: str = "medguide_realtime_voice",
):
    return _COMPONENT(
        key=key,
        height=610,
        data={
            "backend_url": backend_url,
            "session_id": session_id,
        },
    )