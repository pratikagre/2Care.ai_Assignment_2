import { useEffect, useRef, useState } from 'react';
import { 
  Mic, 
  Calendar, 
  ShieldCheck, 
  Terminal, 
  PhoneCall, 
  Sparkles,
  RefreshCw
} from 'lucide-react';

// Import custom sub-modules
import VoiceVisualizer from './components/VoiceVisualizer';
import LatencyDashboard, { LatencyData } from './components/LatencyDashboard';
import CampaignConsole from './components/CampaignConsole';

interface Appointment {
  id: number;
  patient_name: string;
  phone: string;
  doctor_name: string;
  specialty: string;
  date: string;
  time: string;
  status: string;
}

export default function App() {
  const [session_id, setSessionId] = useState<string>(`session_${Math.random().toString(36).substring(4)}`);
  const [phone] = useState<string>("+919876543210"); // Test patient phone (Rahul Kumar)
  const [patientName, setPatientName] = useState<string>("Rahul Kumar");
  
  // Voice & websocket state machines
  const [isRecording, setIsRecording] = useState(false);
  const [isResponding, setIsResponding] = useState(false);
  const [wsConnected, setWsConnected] = useState(false);
  const [language, setLanguage] = useState("English");
  
  // Conversation dialogue logs
  const [messages, setMessages] = useState<{ sender: 'user' | 'agent'; text: string }[]>([
    { sender: 'agent', text: "Hello Rahul Kumar, I'm your voice clinical assistant today. How can I help you book or manage your appointments?" }
  ]);
  const [diagnosticLogs, setDiagnosticLogs] = useState<{ type: 'reasoning' | 'tool' | 'system'; text: string }[]>([
    { type: 'system', text: 'System initialized. Awaiting voice activity.' }
  ]);
  
  // Active appointments database feed
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  
  // Performance measurement states
  const [currentLatency, setCurrentLatency] = useState<LatencyData>({
    stt: 0, llm: 0, tool: 0, tts: 0
  });
  const [latencyHistory, setLatencyHistory] = useState<LatencyData[]>([]);
  
  // Outbound campaign alert states
  const [outboundIncoming, setOutboundIncoming] = useState(false);
  const [outboundDetails, setOutboundDetails] = useState<{
    phone: string;
    campaignId: string;
    greeting: string;
    patientName: string;
    language: string;
    session_id: string;
  } | null>(null);

  // References for WebSockets & Speech recognition
  const wsRef = useRef<WebSocket | null>(null);
  const recognitionRef = useRef<any>(null);
  const speechTimerRef = useRef<number>(0);
  const dialogueEndRef = useRef<HTMLDivElement | null>(null);

  // Fetch clinical appointments lists
  const fetchAppointments = async () => {
    try {
      const res = await fetch('/api/appointments');
      if (res.ok) {
        const data = await res.json();
        setAppointments(data);
      }
    } catch (e) {
      console.error('Failed to sync appointments: ', e);
    }
  };

  // Set up WebSocket connections
  const connectWebSocket = () => {
    if (wsRef.current) return;

    // Build correct ws path
    const loc = window.location;
    const wsProto = loc.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsHost = loc.host;
    const wsUrl = `${wsProto}//${wsHost}/api/ws/${session_id}/${phone}`;

    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      setWsConnected(true);
      setDiagnosticLogs(prev => [...prev, { type: 'system', text: 'WebSocket secure voice connection established.' }]);
    };

    ws.onclose = () => {
      setWsConnected(false);
      wsRef.current = null;
      setDiagnosticLogs(prev => [...prev, { type: 'system', text: 'WebSocket closed. Operating on Serverless stateless fallbacks.' }]);
    };

    ws.onmessage = (event) => {
      const msg = JSON.parse(event.data);
      handleAgentEvent(msg);
    };

    ws.onerror = (e) => {
      console.error('WebSocket connection failed: ', e);
      setWsConnected(false);
    };
  };

  useEffect(() => {
    fetchAppointments();
    connectWebSocket();

    // Set up native SpeechRecognition
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (SpeechRecognition) {
      const rec = new SpeechRecognition();
      rec.continuous = false;
      rec.interimResults = false;
      
      // Auto match local regional settings
      rec.onstart = () => {
        setIsRecording(true);
        // Micro barge-in (interruption) logic
        // If user talks while AI agent is playing audio, instantly stop speech
        if (window.speechSynthesis.speaking) {
          window.speechSynthesis.cancel();
          setIsResponding(false);
          setDiagnosticLogs(prev => [...prev, { type: 'system', text: 'Barge-in! User interrupted active playback.' }]);
          
          // Send barge-in cancel event to server
          if (wsConnected && wsRef.current) {
            wsRef.current.send(JSON.stringify({ event: 'barge_in' }));
          }
        }
        speechTimerRef.current = performance.now();
      };

      rec.onresult = (e: any) => {
        const text = e.results[0][0].transcript;
        const sttTime = Math.round(performance.now() - speechTimerRef.current);
        handleUserSpeech(text, sttTime);
      };

      rec.onerror = () => {
        setIsRecording(false);
      };

      rec.onend = () => {
        setIsRecording(false);
      };

      recognitionRef.current = rec;
    } else {
      setDiagnosticLogs(prev => [...prev, { type: 'system', text: 'Browser SpeechRecognition unsupported. Use text-fallback.' }]);
    }

    return () => {
      if (wsRef.current) wsRef.current.close();
      window.speechSynthesis.cancel();
    };
  }, [session_id]);

  // Handle agent messaging event streams (REST and WS unified)
  const handleAgentEvent = (msg: any) => {
    if (msg.event === 'agent_response') {
      const ttsStart = performance.now();
      const responseText = msg.text || msg.response || "";
      
      // Update dialogue chat state
      setMessages(prev => [...prev, { sender: 'agent', text: responseText }]);
      
      // Load diagnostic traces
      if (msg.reasoning) {
        msg.reasoning.forEach((trace: string) => {
          setDiagnosticLogs(prev => [...prev, { type: 'reasoning', text: trace }]);
        });
      }
      if (msg.tools) {
        msg.tools.forEach((tool: string) => {
          setDiagnosticLogs(prev => [...prev, { type: 'tool', text: `Tool Call: ${tool}` }]);
        });
        // Sync database appointments instantly on booking updates
        fetchAppointments();
      }

      setLanguage(msg.language || 'English');

      // 4. Native TTS Speech Synthesis
      const synth = window.speechSynthesis;
      synth.cancel(); // Clears any leftover synthesis queue

      const utterance = new SpeechSynthesisUtterance(responseText);
      
      // Select appropriate regional language voice
      if (msg.language === 'Hindi') utterance.lang = 'hi-IN';
      else if (msg.language === 'Tamil') utterance.lang = 'ta-IN';
      else utterance.lang = 'en-IN';

      utterance.onstart = () => {
        setIsResponding(true);
        // Measure exact TTS Synthesis Latency
        const ttsTime = Math.round(performance.now() - ttsStart);
        
        const finalMetrics: LatencyData = {
          stt: msg.latencies?.stt || currentLatency.stt || 40,
          llm: msg.latencies?.llm || 150,
          tool: msg.latencies?.tool || 5,
          tts: ttsTime
        };

        setCurrentLatency(finalMetrics);
        setLatencyHistory(prev => [...prev, finalMetrics].slice(-16)); // cap graph history to 16
      };

      utterance.onend = () => {
        setIsResponding(false);
      };

      utterance.onerror = () => {
        setIsResponding(false);
      };

      synth.speak(utterance);
    } else if (msg.event === 'cancel_synthesis') {
      window.speechSynthesis.cancel();
      setIsResponding(false);
    }
  };

  // Capture user speech and dispatch over WS / Serverless REST
  const handleUserSpeech = async (text: string, sttLatency: number) => {
    if (!text.trim()) return;

    // Append to Chat bubbles
    setMessages(prev => [...prev, { sender: 'user', text }]);
    setDiagnosticLogs(prev => [...prev, { type: 'system', text: `Speech capture: "${text}"` }]);

    setCurrentLatency(prev => ({ ...prev, stt: sttLatency }));

    // Send payload
    if (wsConnected && wsRef.current) {
      wsRef.current.send(JSON.stringify({
        event: 'user_speech',
        text: text
      }));
    } else {
      // Serverless REST Fallback (Vercel Mode)
      const restStart = performance.now();
      try {
        const res = await fetch('/api/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            session_id: session_id,
            phone: phone,
            text: text
          })
        });
        if (res.ok) {
          const data = await res.json();
          // Simulate latency calculations
          const restElapsed = performance.now() - restStart;
          data.latencies.llm = Math.round(restElapsed - data.latencies.tool);
          handleAgentEvent({
            event: 'agent_response',
            ...data
          });
        }
      } catch (e) {
        console.error('REST Serverless Chat failed: ', e);
      }
    }
  };

  // Keyboard text fallback handler
  const handleTextSubmit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const fd = new FormData(e.currentTarget);
    const text = fd.get('text') as string;
    if (!text.trim()) return;
    
    e.currentTarget.reset();
    handleUserSpeech(text, 10); // Standard simulated local STT index
  };

  // Toggle Microphone Activity
  const toggleRecording = () => {
    const rec = recognitionRef.current;
    if (!rec) return;

    if (isRecording) {
      rec.stop();
    } else {
      // Configure target speech capture languages
      if (language === 'Hindi') rec.lang = 'hi-IN';
      else if (language === 'Tamil') rec.lang = 'ta-IN';
      else rec.lang = 'en-IN';
      
      rec.start();
    }
  };

  // Proactive Outbound Campaign Call connected
  const handleOutboundCampaignConnect = (
    pName: string, 
    pPhone: string, 
    cId: string, 
    pLang: string
  ) => {
    // 1. Terminate current session
    window.speechSynthesis.cancel();
    setIsResponding(false);

    const outboundSession = `outbound_${pPhone}`;
    setSessionId(outboundSession);
    setPatientName(pName);
    setLanguage(pLang);

    // Setup Call state Details
    setOutboundDetails({
      phone: pPhone,
      campaignId: cId,
      greeting: "",
      patientName: pName,
      language: pLang,
      session_id: outboundSession
    });

    setOutboundIncoming(true);
    setDiagnosticLogs(prev => [...prev, { type: 'system', text: `Outbound calling queue launched for ${pName} (${pPhone}).` }]);
  };

  const acceptOutboundCall = async () => {
    if (!outboundDetails) return;
    setOutboundIncoming(false);

    // Initial message state
    setMessages([
      { sender: 'agent', text: "Call Connected. Awaiting greeting vocalizer..." }
    ]);

    // Force reconnect websocket to the newly instantiated outbound session namespace
    if (wsRef.current) wsRef.current.close();
    
    setTimeout(() => {
      // Connect to WebSocket & start call proactively
      const wsUrl = `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/api/ws/${outboundDetails.session_id}/${outboundDetails.phone}`;
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        setWsConnected(true);
        // Dispatch "start_outbound" signaling command so AI starts the call proactive
        ws.send(JSON.stringify({
          event: 'start_outbound',
          campaign_id: outboundDetails.campaignId,
          language: outboundDetails.language
        }));
      };

      ws.onmessage = (event) => {
        const msg = JSON.parse(event.data);
        handleAgentEvent(msg);
      };

      ws.onclose = () => {
        setWsConnected(false);
      };
    }, 150);
  };

  const resetActiveSession = async () => {
    try {
      await fetch('/api/session/clear', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id })
      });
      setSessionId(`session_${Math.random().toString(36).substring(4)}`);
      setPatientName("Rahul Kumar");
      setLanguage("English");
      setMessages([
        { sender: 'agent', text: "Hello Rahul Kumar, session refreshed! How can I assist you with your clinical appointment booking today?" }
      ]);
      setDiagnosticLogs(prev => [...prev, { type: 'system', text: 'Clinical session cache successfully purged.' }]);
    } catch (e) {
      console.error(e);
    }
  };

  // Scroll chat list automatically
  useEffect(() => {
    dialogueEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  return (
    <div className="app-container">
      {/* Dynamic Call Overlay Modal (Rings when Outbound campaign starts) */}
      {outboundIncoming && outboundDetails && (
        <div className="call-overlay">
          <div className="glass-panel call-card">
            <div className="call-avatar">
              <PhoneCall size={36} style={{ color: 'var(--accent-cyan)' }} />
            </div>
            <div>
              <h2 style={{ fontSize: '1.5rem', marginBottom: '0.25rem' }}>Incoming Call</h2>
              <p style={{ color: 'var(--text-secondary)', fontSize: '0.95rem' }}>{outboundDetails.patientName}</p>
              <p style={{ color: 'var(--text-muted)', fontSize: '0.8rem', marginTop: '0.2rem' }}>
                Campaign: {outboundDetails.campaignId} ({outboundDetails.language})
              </p>
            </div>
            <div className="call-actions">
              <button className="call-btn accept" onClick={acceptOutboundCall}>
                Accept Call
              </button>
              <button className="call-btn decline" onClick={() => { setOutboundIncoming(false); setOutboundDetails(null); }}>
                Decline
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Main Glassmorphic Header */}
      <header className="glass-panel app-header">
        <div className="logo-container">
          <div className="logo-icon">
            <Sparkles size={24} style={{ color: 'white' }} />
          </div>
          <div>
            <h1 className="logo-text">2Care<span style={{ color: 'var(--accent-cyan)' }}>.ai</span></h1>
            <span className="logo-badge">Real-Time Voice Portal</span>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
          <div style={{ textAlign: 'right', fontSize: '0.85rem' }}>
            <div style={{ color: 'var(--text-secondary)' }}>Session Patient: <strong style={{ color: 'var(--text-primary)' }}>{patientName}</strong></div>
            <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Prefer: {language}</div>
          </div>
          
          <button 
            style={{ 
              background: 'rgba(255,255,255,0.04)', 
              border: '1px solid rgba(255,255,255,0.06)',
              borderRadius: '8px', 
              padding: '0.45rem', 
              color: 'var(--text-secondary)',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center'
            }}
            onClick={resetActiveSession}
            title="Reset Session Memory"
          >
            <RefreshCw size={15} />
          </button>
        </div>
      </header>

      {/* Primary Dashboard Grid */}
      <div className="dashboard-grid">
        {/* LEFT COLUMN: Voice Console */}
        <div className="glass-panel console-panel">
          <div className="console-header">
            <h2 style={{ fontSize: '1.25rem' }}>Conversational Voice Console</h2>
            <span className={`connection-pill ${wsConnected ? 'connected' : 'disconnected'}`}>
              <span className="connection-indicator" />
              {wsConnected ? 'WebSocket Active' : 'Serverless Fallback'}
            </span>
          </div>

          {/* Voice Sinewave visualization */}
          <VoiceVisualizer isRecording={isRecording} isResponding={isResponding} />

          {/* Dialog bubble box */}
          <div className="dialog-box">
            {messages.map((m, idx) => (
              <div key={idx} className={`chat-bubble ${m.sender}`}>
                {m.text}
              </div>
            ))}
            <div ref={dialogueEndRef} />
          </div>

          {/* Real-time Voice control triggers */}
          <div className="voice-action-bar">
            <button 
              className={`mic-button ${isRecording ? 'recording' : ''}`}
              onClick={toggleRecording}
            >
              <Mic size={32} />
            </button>
            <span style={{ fontSize: '0.82rem', color: 'var(--text-muted)' }}>
              {isRecording ? 'Listening... Speak now (English/Hindi/Tamil)' : 'Click to Speak'}
            </span>
          </div>

          {/* Keyboard input fallbacks */}
          <form className="text-fallback-input" onSubmit={handleTextSubmit}>
            <input 
              name="text"
              type="text" 
              className="text-field"
              placeholder="Or type appointment command here (e.g. book doctor tomorrow at 10 am)..."
              autoComplete="off"
            />
            <button type="submit" className="send-button">
              Send
            </button>
          </form>
        </div>

        {/* RIGHT COLUMN: Latency stack & Campaign triggers */}
        <div className="sidebar-panel">
          {/* Stacked Latency Timelines */}
          <LatencyDashboard currentLatency={currentLatency} history={latencyHistory} />

          {/* Outbound Campaigns Panel */}
          <CampaignConsole onTriggerCall={handleOutboundCampaignConnect} activeCallPhone={outboundDetails?.phone || null} />
        </div>
      </div>

      {/* Diagnostics Trace Stream */}
      <div className="glass-panel" style={{ padding: '1.5rem' }}>
        <h3 style={{ fontSize: '1.05rem', marginBottom: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
          <Terminal size={16} style={{ color: '#a855f7' }} />
          Agent Reasoning Traces & Systems Log
        </h3>
        <div className="diagnostics-panel">
          {diagnosticLogs.map((log, idx) => (
            <div key={idx} className={`diagnostic-line ${log.type}`}>
              <span>[{new Date().toLocaleTimeString()}]</span>
              <span>[{log.type.toUpperCase()}]</span>
              <span>{log.text}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Active Clinical DB Table (Updated live) */}
      <div className="glass-panel clinical-table-panel">
        <div className="table-header-container">
          <h2 style={{ fontSize: '1.25rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Calendar size={20} style={{ color: 'var(--accent-emerald)' }} />
            Active Clinical Bookings Database
          </h2>
          <button 
            style={{ 
              fontSize: '0.75rem', 
              background: 'rgba(255,255,255,0.03)', 
              border: '1px solid rgba(255,255,255,0.05)',
              padding: '0.3rem 0.75rem', 
              borderRadius: '6px',
              cursor: 'pointer',
              color: 'var(--text-secondary)'
            }}
            onClick={fetchAppointments}
          >
            Refresh Database Feed
          </button>
        </div>

        <div className="table-wrapper">
          <table className="clinical-table">
            <thead>
              <tr>
                <th>Booking ID</th>
                <th>Patient Name</th>
                <th>Phone Number</th>
                <th>Doctor Consulted</th>
                <th>Specialty</th>
                <th>Date</th>
                <th>Time Slot</th>
                <th>Booking Status</th>
              </tr>
            </thead>
            <tbody>
              {appointments.map((app) => (
                <tr key={app.id}>
                  <td>#00{app.id}</td>
                  <td style={{ fontWeight: 600 }}>{app.patient_name}</td>
                  <td>{app.phone}</td>
                  <td>{app.doctor_name}</td>
                  <td>{app.specialty}</td>
                  <td>{app.date}</td>
                  <td>{app.time}</td>
                  <td>
                    <span className={`status-badge ${app.status}`}>
                      {app.status}
                    </span>
                  </td>
                </tr>
              ))}
              {appointments.length === 0 && (
                <tr>
                  <td colSpan={8} style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>
                    No bookings found in SQLite Database.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Footer System details */}
      <footer style={{ textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.75rem', marginTop: '1rem', display: 'flex', justifyContent: 'center', gap: '1rem' }}>
        <span style={{ display: 'flex', alignItems: 'center', gap: '0.2rem' }}>
          <ShieldCheck size={12} style={{ color: 'var(--accent-emerald)' }} />
          Clinical Pipeline Protected
        </span>
        <span>•</span>
        <span>Version 1.2.0 (FastAPI + React 18)</span>
      </footer>
    </div>
  );
}
