import { Play, Activity, Clock, Layers } from 'lucide-react';

export interface LatencyData {
  stt: number;  // Speech-to-Text ms
  llm: number;  // LLM reasoning ms
  tool: number; // DB queries/checks ms
  tts: number;  // Text-to-Speech ms
}

interface LatencyDashboardProps {
  currentLatency: LatencyData;
  history: LatencyData[];
}

export default function LatencyDashboard({ currentLatency, history }: LatencyDashboardProps) {
  // Compute total round-trip latency
  const total = currentLatency.stt + currentLatency.llm + currentLatency.tool + currentLatency.tts;
  const isOptimal = total <= 450;

  // Maximum value for graphing proportions (default 800ms)
  const maxScale = Math.max(800, ...history.map(item => item.stt + item.llm + item.tool + item.tts));

  return (
    <div className="sidebar-panel">
      {/* Real-time metrics widgets */}
      <div className="glass-panel" style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <h3 style={{ fontSize: '1.1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Clock size={18} style={{ color: varColor('--accent-cyan') }} />
            Latency Diagnostic Console
          </h3>
          <span 
            className={`connection-pill ${isOptimal ? 'connected' : 'disconnected'}`}
            style={{ fontSize: '0.7rem', padding: '0.2rem 0.55rem' }}
          >
            {isOptimal ? 'Optimal (<450ms)' : 'Latency Alert'}
          </span>
        </div>

        <div className="latency-grid">
          <div className="latency-card">
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', color: 'var(--text-muted)' }}>
              <span>STT (Voice Dev)</span>
              <Activity size={12} style={{ color: '#3b82f6' }} />
            </div>
            <div className="latency-value">{currentLatency.stt} <span style={{ fontSize: '0.75rem' }}>ms</span></div>
            <div style={{ fontSize: '0.65rem', color: 'var(--text-muted)' }}>Web Speech Native</div>
          </div>

          <div className="latency-card">
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', color: 'var(--text-muted)' }}>
              <span>LLM Reasoner</span>
              <Layers size={12} style={{ color: '#a855f7' }} />
            </div>
            <div className="latency-value" style={{ color: '#c084fc' }}>{currentLatency.llm} <span style={{ fontSize: '0.75rem' }}>ms</span></div>
            <div style={{ fontSize: '0.65rem', color: 'var(--text-muted)' }}>Local / GPT Router</div>
          </div>

          <div className="latency-card">
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', color: 'var(--text-muted)' }}>
              <span>Tool Exec</span>
              <Play size={12} style={{ color: '#06b6d4' }} />
            </div>
            <div className="latency-value" style={{ color: '#22d3ee' }}>{currentLatency.tool} <span style={{ fontSize: '0.75rem' }}>ms</span></div>
            <div style={{ fontSize: '0.65rem', color: 'var(--text-muted)' }}>Conflict Scheduler</div>
          </div>

          <div className="latency-card">
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', color: 'var(--text-muted)' }}>
              <span>TTS Vocalizer</span>
              <Activity size={12} style={{ color: '#10b981' }} />
            </div>
            <div className="latency-value" style={{ color: '#34d399' }}>{currentLatency.tts} <span style={{ fontSize: '0.75rem' }}>ms</span></div>
            <div style={{ fontSize: '0.65rem', color: 'var(--text-muted)' }}>Speech Synthesis</div>
          </div>
        </div>

        {/* Big Total latency panel */}
        <div 
          style={{ 
            background: 'rgba(0, 0, 0, 0.2)', 
            border: '1px solid rgba(255, 255, 255, 0.04)', 
            borderRadius: '10px', 
            padding: '1rem',
            textAlign: 'center'
          }}
        >
          <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: '0.2rem' }}>Total Pipeline Roundtrip</div>
          <div 
            style={{ 
              fontSize: '2.25rem', 
              fontWeight: 800, 
              fontFamily: 'var(--font-family-heading)',
              color: isOptimal ? 'var(--accent-emerald)' : 'var(--accent-rose)',
              textShadow: isOptimal ? '0 0 15px rgba(34, 197, 94, 0.2)' : '0 0 15px rgba(239, 68, 68, 0.2)'
            }}
          >
            {total.toFixed(0)} <span style={{ fontSize: '1.2rem', fontWeight: 600 }}>ms</span>
          </div>
          <div style={{ fontSize: '0.7rem', color: isOptimal ? 'var(--text-muted)' : 'var(--accent-rose)', marginTop: '0.2rem' }}>
            {isOptimal ? '✓ Exceeds 2Care.ai production speed requirements!' : '⚠️ Exceeds 450ms target threshold! Check network limits.'}
          </div>
        </div>

        {/* Stacked timeline metrics chart */}
        <div>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: '0.4rem' }}>
            <span>Historical Voice Loops</span>
            <span>Scale: {maxScale.toFixed(0)}ms</span>
          </div>
          
          <div 
            className="latency-timeline-container" 
            style={{ height: '140px' }}
          >
            {/* 450ms Red Target Line */}
            <div 
              style={{
                position: 'absolute',
                left: 0,
                right: 0,
                bottom: `${(450 / maxScale) * 100}%`,
                borderTop: '2px dashed var(--accent-rose)',
                zIndex: 10,
                pointerEvents: 'none'
              }}
            />
            <div 
              style={{
                position: 'absolute',
                right: '8px',
                bottom: `calc(${(450 / maxScale) * 100}% + 4px)`,
                color: 'var(--accent-rose)',
                fontSize: '0.65rem',
                fontWeight: 700,
                zIndex: 10,
                background: 'var(--bg-primary)',
                padding: '0.05rem 0.25rem',
                borderRadius: '4px',
                border: '1px solid rgba(239, 68, 68, 0.3)'
              }}
            >
              450ms SLA
            </div>

            {/* Render history bars */}
            {history.map((item, idx) => {
              const itemTotal = item.stt + item.llm + item.tool + item.tts;
              return (
                <div 
                  key={idx} 
                  className="timeline-bar" 
                  style={{ height: `${(itemTotal / maxScale) * 100}%` }}
                >
                  <div className="timeline-chunk stt" style={{ height: `${(item.stt / itemTotal) * 100}%` }} title={`STT: ${item.stt}ms`} />
                  <div className="timeline-chunk llm" style={{ height: `${(item.llm / itemTotal) * 100}%` }} title={`LLM: ${item.llm}ms`} />
                  <div className="timeline-chunk tool" style={{ height: `${(item.tool / itemTotal) * 100}%` }} title={`Tool: ${item.tool}ms`} />
                  <div className="timeline-chunk tts" style={{ height: `${(item.tts / itemTotal) * 100}%` }} title={`TTS: ${item.tts}ms`} />
                </div>
              );
            })}

            {history.length === 0 && (
              <div 
                style={{
                  position: 'absolute',
                  inset: 0,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  fontSize: '0.8rem',
                  color: 'var(--text-muted)'
                }}
              >
                Start speaking to record live timelines
              </div>
            )}
          </div>

          {/* Chart Legend */}
          <div 
            style={{ 
              display: 'flex', 
              justifyContent: 'center', 
              gap: '0.75rem', 
              fontSize: '0.68rem', 
              marginTop: '0.75rem',
              flexWrap: 'wrap'
            }}
          >
            <span style={{ display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
              <span style={{ width: '8px', height: '8px', borderRadius: '50%', background: '#3b82f6' }} /> STT
            </span>
            <span style={{ display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
              <span style={{ width: '8px', height: '8px', borderRadius: '50%', background: '#a855f7' }} /> LLM
            </span>
            <span style={{ display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
              <span style={{ width: '8px', height: '8px', borderRadius: '50%', background: '#06b6d4' }} /> Tool
            </span>
            <span style={{ display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
              <span style={{ width: '8px', height: '8px', borderRadius: '50%', background: '#10b981' }} /> TTS
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}

// Inline HSL translation helper
function varColor(cssVar: string): string {
  if (typeof window !== 'undefined') {
    return getComputedStyle(document.documentElement).getPropertyValue(cssVar).trim();
  }
  return '#38bdf8';
}
