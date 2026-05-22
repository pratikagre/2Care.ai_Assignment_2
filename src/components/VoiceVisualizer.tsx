import { useEffect, useRef } from 'react';

interface VoiceVisualizerProps {
  isRecording: boolean;
  isResponding: boolean;
}

export default function VoiceVisualizer({ isRecording, isResponding }: VoiceVisualizerProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let animationId: number;
    let phase = 0;

    // Handle high DPI screens
    const dpr = window.devicePixelRatio || 1;
    const rect = canvas.getBoundingClientRect();
    canvas.width = rect.width * dpr;
    canvas.height = rect.height * dpr;
    ctx.scale(dpr, dpr);

    const width = rect.width;
    const height = rect.height;

    const draw = () => {
      ctx.clearRect(0, 0, width, height);

      // Background ambient glow line
      ctx.beginPath();
      ctx.moveTo(0, height / 2);
      ctx.lineTo(width, height / 2);
      ctx.strokeStyle = 'rgba(56, 189, 248, 0.08)';
      ctx.lineWidth = 1;
      ctx.stroke();

      phase += 0.15;

      if (isRecording) {
        // Vibrant undulating rose pink sound waves for active microphone recording
        ctx.strokeStyle = 'rgba(244, 63, 94, 0.85)';
        ctx.lineWidth = 3.5;
        
        ctx.beginPath();
        for (let x = 0; x < width; x++) {
          const relativeX = x / width;
          // Apply envelope to pinch ends
          const envelope = Math.sin(relativeX * Math.PI);
          // Complex noise-like wave matching vocal stress
          const y = (height / 2) + 
            Math.sin(x * 0.05 + phase) * 14 * envelope + 
            Math.sin(x * 0.12 - phase * 1.5) * 6 * envelope;
          if (x === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.stroke();

        // Secondary subtle wave
        ctx.strokeStyle = 'rgba(244, 63, 94, 0.3)';
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        for (let x = 0; x < width; x++) {
          const relativeX = x / width;
          const envelope = Math.sin(relativeX * Math.PI);
          const y = (height / 2) + Math.sin(x * 0.03 - phase * 0.8) * 10 * envelope;
          if (x === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.stroke();

      } else if (isResponding) {
        // High-frequency harmonic cyan-blue sinewaves representing computer/AI speech
        ctx.strokeStyle = 'rgba(6, 182, 212, 0.85)';
        ctx.lineWidth = 3;
        
        ctx.beginPath();
        for (let x = 0; x < width; x++) {
          const relativeX = x / width;
          const envelope = Math.sin(relativeX * Math.PI);
          const y = (height / 2) + Math.sin(x * 0.045 + phase * 1.2) * 12 * envelope;
          if (x === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.stroke();

        // Secondary cyan wave
        ctx.strokeStyle = 'rgba(6, 182, 212, 0.25)';
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        for (let x = 0; x < width; x++) {
          const relativeX = x / width;
          const envelope = Math.sin(relativeX * Math.PI);
          const y = (height / 2) + Math.sin(x * 0.08 - phase * 0.5) * 7 * envelope;
          if (x === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.stroke();

      } else {
        // Static resting glow line
        ctx.strokeStyle = 'rgba(56, 189, 248, 0.35)';
        ctx.lineWidth = 2;
        
        ctx.beginPath();
        for (let x = 0; x < width; x++) {
          const relativeX = x / width;
          const envelope = Math.sin(relativeX * Math.PI);
          const y = (height / 2) + Math.sin(x * 0.015 + phase * 0.2) * 2.5 * envelope;
          if (x === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.stroke();
      }

      animationId = requestAnimationFrame(draw);
    };

    draw();

    // Responsive canvas resizing
    const resizeHandler = () => {
      const rect = canvas.getBoundingClientRect();
      canvas.width = rect.width * dpr;
      canvas.height = rect.height * dpr;
      ctx.scale(dpr, dpr);
    };
    window.addEventListener('resize', resizeHandler);

    return () => {
      cancelAnimationFrame(animationId);
      window.removeEventListener('resize', resizeHandler);
    };
  }, [isRecording, isResponding]);

  return (
    <div className="canvas-container" style={{ width: '100%', height: '80px', borderRadius: '10px' }}>
      <canvas ref={canvasRef} style={{ width: '100%', height: '100%', display: 'block' }} />
    </div>
  );
}
