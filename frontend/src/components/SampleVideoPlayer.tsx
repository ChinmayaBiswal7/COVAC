import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  Pause,
  Play,
  RotateCcw,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { cn } from '@/components/ui/Primitives';
import { API_BASE, BRAND_BASE, authHeaders, getAccessToken } from '@/services/api';

interface SceneSpec {
  id: string;
  duration_sec: number;
  title: string;
  visual_type: 'shield_flow' | 'bill_split' | 'math_payout' | 'tradeoff_bars';
  narration: string;
  caption: string;
  audio_url?: string;
  labels: Record<string, string | number>;
}

interface Storyboard {
  video_id: string;
  title: string;
  subtitle: string;
  language: string;
  total_duration_sec: number;
  engine: string;
  scenes: SceneSpec[];
}

const SPEEDS = [0.75, 1, 1.25, 1.5, 2];

function drawRoundedRect(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number
) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.lineTo(x + w - r, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + r);
  ctx.lineTo(x + w, y + h - r);
  ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  ctx.lineTo(x + r, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - r);
  ctx.lineTo(x, y + r);
  ctx.quadraticCurveTo(x, y, x + r, y);
  ctx.closePath();
}

function renderSceneFrame(
  ctx: CanvasRenderingContext2D,
  scene: SceneSpec,
  p: number, // 0..1 progress inside scene
  w: number,
  h: number
) {
  // Clean dark-slate studio canvas background with subtle grid
  const bgGrad = ctx.createLinearGradient(0, 0, w, h);
  bgGrad.addColorStop(0, '#0b1120');
  bgGrad.addColorStop(1, '#111827');
  ctx.fillStyle = bgGrad;
  ctx.fillRect(0, 0, w, h);

  ctx.strokeStyle = 'rgba(148, 163, 184, 0.06)';
  ctx.lineWidth = 1;
  for (let gx = 40; gx < w; gx += 40) {
    ctx.beginPath();
    ctx.moveTo(gx, 0);
    ctx.lineTo(gx, h);
    ctx.stroke();
  }
  for (let gy = 40; gy < h; gy += 40) {
    ctx.beginPath();
    ctx.moveTo(0, gy);
    ctx.lineTo(w, gy);
    ctx.stroke();
  }

  // Top scene pill
  ctx.fillStyle = 'rgba(37, 99, 235, 0.18)';
  drawRoundedRect(ctx, 24, 20, 270, 30, 15);
  ctx.fill();
  ctx.strokeStyle = 'rgba(96, 165, 250, 0.45)';
  ctx.stroke();
  ctx.fillStyle = '#93c5fd';
  ctx.font = '600 12px Inter, sans-serif';
  ctx.fillText(scene.title, 38, 39);

  const ease = 1 - Math.pow(1 - Math.min(1, p * 1.4), 3);

  if (scene.visual_type === 'shield_flow') {
    // Left Wallet Card
    ctx.fillStyle = 'rgba(30, 41, 59, 0.9)';
    drawRoundedRect(ctx, 56, 130, 190, 125, 16);
    ctx.fill();
    ctx.strokeStyle = '#334155';
    ctx.lineWidth = 1.5;
    ctx.stroke();

    ctx.fillStyle = '#94a3b8';
    ctx.font = '500 12px Inter, sans-serif';
    ctx.fillText('YOU PAY YEARLY', 76, 162);
    ctx.fillStyle = '#f8fafc';
    ctx.font = '700 24px Inter, sans-serif';
    ctx.fillText(String(scene.labels.premium || '₹15,000 / yr'), 76, 198);
    ctx.fillStyle = '#38bdf8';
    ctx.font = '500 12px Inter, sans-serif';
    ctx.fillText('Predictable Premium', 76, 228);

    // Animated flowing coins along arc
    ctx.strokeStyle = 'rgba(56, 189, 248, 0.45)';
    ctx.setLineDash([6, 6]);
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.moveTo(252, 192);
    ctx.quadraticCurveTo(375, 120, 488, 192);
    ctx.stroke();
    ctx.setLineDash([]);

    for (let i = 0; i < 3; i++) {
      const t = (p * 1.8 + i * 0.33) % 1;
      const cx = (1 - t) * (1 - t) * 252 + 2 * (1 - t) * t * 375 + t * t * 488;
      const cy = (1 - t) * (1 - t) * 192 + 2 * (1 - t) * t * 120 + t * t * 192;
      ctx.beginPath();
      ctx.arc(cx, cy, 11, 0, Math.PI * 2);
      ctx.fillStyle = '#fbbf24';
      ctx.fill();
      ctx.fillStyle = '#1e293b';
      ctx.font = '700 11px Inter, sans-serif';
      ctx.fillText('₹', cx - 3.5, cy + 4);
    }

    // Right Expanding Shield
    const scale = 0.78 + 0.22 * ease;
    ctx.save();
    ctx.translate(585, 192);
    ctx.scale(scale, scale);

    // Pulse halo
    ctx.beginPath();
    ctx.arc(0, 0, 88 + Math.sin(p * Math.PI * 4) * 5, 0, Math.PI * 2);
    ctx.fillStyle = 'rgba(37, 99, 235, 0.14)';
    ctx.fill();

    // Shield vector
    ctx.beginPath();
    ctx.moveTo(0, -68);
    ctx.lineTo(58, -42);
    ctx.lineTo(58, 10);
    ctx.quadraticCurveTo(58, 56, 0, 74);
    ctx.quadraticCurveTo(-58, 56, -58, 10);
    ctx.lineTo(-58, -42);
    ctx.closePath();
    const sGrad = ctx.createLinearGradient(-50, -60, 50, 70);
    sGrad.addColorStop(0, '#2563eb');
    sGrad.addColorStop(1, '#1d4ed8');
    ctx.fillStyle = sGrad;
    ctx.fill();
    ctx.strokeStyle = '#93c5fd';
    ctx.lineWidth = 2;
    ctx.stroke();

    ctx.fillStyle = '#dbeafe';
    ctx.font = '600 11px Inter, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('PROTECTION SHIELD', 0, -14);
    ctx.fillStyle = '#ffffff';
    ctx.font = '700 20px Inter, sans-serif';
    ctx.fillText('₹10,00,000', 0, 16);
    ctx.fillStyle = '#bfdbfe';
    ctx.font = '500 11px Inter, sans-serif';
    ctx.fillText('Hospital Coverage', 0, 38);
    ctx.restore();
    ctx.textAlign = 'left';
  } else if (scene.visual_type === 'bill_split') {
    // Hospital Invoice Box
    ctx.fillStyle = 'rgba(30, 41, 59, 0.92)';
    drawRoundedRect(ctx, 64, 86, 630, 104, 16);
    ctx.fill();
    ctx.strokeStyle = '#334155';
    ctx.stroke();

    // Medical Cross
    ctx.fillStyle = '#ef4444';
    drawRoundedRect(ctx, 88, 114, 46, 46, 10);
    ctx.fill();
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(107, 124, 8, 26);
    ctx.fillRect(98, 133, 26, 8);

    ctx.fillStyle = '#94a3b8';
    ctx.font = '600 12px Inter, sans-serif';
    ctx.fillText('APPROVED HOSPITAL BILL', 152, 126);
    ctx.fillStyle = '#f8fafc';
    ctx.font = '700 28px Inter, sans-serif';
    const shownBill = Math.round(50000 * Math.min(1, p * 2.2));
    ctx.fillText(`₹${shownBill.toLocaleString('en-IN')}`, 152, 162);

    // Splitting bar
    const barX = 64;
    const barY = 230;
    const barW = 630;
    const barH = 54;
    const splitProgress = Math.max(0, Math.min(1, (p - 0.25) * 1.8));
    const dedW = barW * 0.14; // visually clear deductible slice
    const insW = (barW - dedW - 6) * splitProgress;

    ctx.fillStyle = 'rgba(245, 158, 11, 0.95)';
    drawRoundedRect(ctx, barX, barY, dedW * Math.min(1, p * 2.5), barH, 10);
    ctx.fill();

    if (splitProgress > 0.05) {
      ctx.fillStyle = 'rgba(37, 99, 235, 0.95)';
      drawRoundedRect(ctx, barX + dedW + 6, barY, insW, barH, 10);
      ctx.fill();
    }

    // Labels under bars
    ctx.fillStyle = '#fbbf24';
    ctx.font = '600 13px Inter, sans-serif';
    ctx.fillText('Deductible: ₹5,000', barX, barY + 80);

    if (splitProgress > 0.3) {
      ctx.fillStyle = '#60a5fa';
      ctx.fillText('Remaining Eligible Claim: ₹45,000', barX + dedW + 16, barY + 80);
    }
  } else if (scene.visual_type === 'math_payout') {
    // Code-drawn exact math formula box
    ctx.fillStyle = 'rgba(15, 23, 42, 0.95)';
    drawRoundedRect(ctx, 64, 78, 630, 82, 14);
    ctx.fill();
    ctx.strokeStyle = 'rgba(59, 130, 246, 0.45)';
    ctx.stroke();

    ctx.font = '700 24px Inter, sans-serif';
    ctx.fillStyle = '#f8fafc';
    ctx.fillText('₹50,000', 96, 128);

    ctx.fillStyle = '#94a3b8';
    ctx.fillText('−', 214, 128);

    ctx.fillStyle = '#fbbf24';
    ctx.fillText('₹5,000 (You)', 246, 128);

    if (p > 0.3) {
      ctx.fillStyle = '#94a3b8';
      ctx.fillText('=', 428, 128);
      ctx.fillStyle = '#34d399';
      ctx.fillText('₹45,000 (Insurer)', 462, 128);
    }

    // Animated payout comparison bars
    const youGrow = Math.min(1, p * 2.1);
    const insGrow = Math.max(0, Math.min(1, (p - 0.25) * 1.8));

    // Row 1: You Pay
    ctx.fillStyle = '#cbd5e1';
    ctx.font = '600 13px Inter, sans-serif';
    ctx.fillText('You pay first (10%)', 64, 206);
    ctx.fillStyle = 'rgba(30, 41, 59, 0.9)';
    drawRoundedRect(ctx, 64, 216, 630, 32, 8);
    ctx.fill();
    ctx.fillStyle = '#f59e0b';
    drawRoundedRect(ctx, 64, 216, 63 * youGrow, 32, 8);
    ctx.fill();
    ctx.fillStyle = '#fbbf24';
    ctx.font = '700 13px Inter, sans-serif';
    ctx.fillText(`₹${Math.round(5000 * youGrow).toLocaleString('en-IN')}`, 140, 237);

    // Row 2: Insurer Pays
    ctx.fillStyle = '#cbd5e1';
    ctx.font = '600 13px Inter, sans-serif';
    ctx.fillText('Insurer pays (90%)', 64, 282);
    ctx.fillStyle = 'rgba(30, 41, 59, 0.9)';
    drawRoundedRect(ctx, 64, 292, 630, 32, 8);
    ctx.fill();
    if (insGrow > 0) {
      ctx.fillStyle = '#10b981';
      drawRoundedRect(ctx, 64, 292, 567 * insGrow, 32, 8);
      ctx.fill();
    }
    ctx.fillStyle = '#ecfdf5';
    ctx.font = '700 13px Inter, sans-serif';
    ctx.fillText(`₹${Math.round(45000 * insGrow).toLocaleString('en-IN')}`, 80, 313);
  } else if (scene.visual_type === 'tradeoff_bars') {
    const cards = [
      {
        x: 64,
        title: '₹0 Deductible Plan',
        prem: '₹18,900 / yr',
        tag: 'Covers from 1st rupee',
        color: '#3b82f6',
        barH: 130 * ease,
      },
      {
        x: 400,
        title: '₹5,000 Deductible Plan',
        prem: '₹13,500 / yr',
        tag: 'Saves ₹5,400/yr on premium',
        color: '#10b981',
        barH: 92 * ease,
      },
    ];

    cards.forEach((c) => {
      ctx.fillStyle = 'rgba(30, 41, 59, 0.92)';
      drawRoundedRect(ctx, c.x, 82, 296, 260, 16);
      ctx.fill();
      ctx.strokeStyle = c.color;
      ctx.lineWidth = 1.5;
      ctx.stroke();

      ctx.fillStyle = '#f8fafc';
      ctx.font = '700 15px Inter, sans-serif';
      ctx.fillText(c.title, c.x + 20, 114);

      ctx.fillStyle = c.color;
      ctx.font = '700 20px Inter, sans-serif';
      ctx.fillText(c.prem, c.x + 20, 144);

      // Animated vertical bar
      ctx.fillStyle = 'rgba(15, 23, 42, 0.8)';
      drawRoundedRect(ctx, c.x + 20, 168, 48, 132, 8);
      ctx.fill();
      ctx.fillStyle = c.color;
      drawRoundedRect(ctx, c.x + 20, 168 + (132 - c.barH), 48, c.barH, 8);
      ctx.fill();

      ctx.fillStyle = '#cbd5e1';
      ctx.font = '500 12px Inter, sans-serif';
      ctx.fillText(c.tag, c.x + 84, 240);
    });
  }
}

export const SampleVideoPlayer: React.FC = () => {
  const [lang, setLang] = useState<'en' | 'hi'>(() =>
    navigator.language?.toLowerCase().startsWith('hi') ? 'hi' : 'en'
  );
  const [storyboard, setStoryboard] = useState<Storyboard | null>(null);
  const [videoMode, setVideoMode] = useState<'invideo' | 'canva' | 'interactive'>('invideo');
  const [loadingProgress, setLoadingProgress] = useState(15);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState('');

  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [muted, setMuted] = useState(false);
  const [elapsedSec, setElapsedSec] = useState(0);

  const canvasRef = useRef<HTMLCanvasElement>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const lastAudioSceneRef = useRef<string | null>(null);
  const rafRef = useRef<number | null>(null);
  const lastTickRef = useRef<number | null>(null);

  const loadSample = useCallback(async (targetLang: 'en' | 'hi') => {
    setLoading(true);
    setErrorMsg('');
    setLoadingProgress(25);
    setPlaying(false);
    setElapsedSec(0);
    lastAudioSceneRef.current = null;
    audioRef.current?.pause();
    window.speechSynthesis?.cancel();

    try {
      const res = await fetch(`${API_BASE}/video/sample?lang=${targetLang}`, {
        headers: authHeaders(),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setLoadingProgress(70);
      const data = (await res.json()) as Storyboard;
      const apiOrigin = API_BASE.startsWith('http') ? API_BASE.replace(/\/api$/, '') : '';
      const token = getAccessToken();
      data.scenes = data.scenes.map((sc) => {
        let url = sc.audio_url;
        if (url && apiOrigin && url.startsWith('/')) url = `${apiOrigin}${url}`;
        if (url && token) url += (url.includes('?') ? '&' : '?') + `token=${encodeURIComponent(token)}`;
        return { ...sc, audio_url: url };
      });
      setStoryboard(data);
      setLoadingProgress(100);
    } catch (err) {
      setErrorMsg(
        `Could not load animated video explainer (${err instanceof Error ? err.message : 'network error'}). Text explanation remains available.`
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSample(lang);
    return () => {
      audioRef.current?.pause();
      window.speechSynthesis?.cancel();
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
    };
  }, [lang, loadSample]);

  // Determine current scene & local progress from elapsedSec
  const getSceneState = useCallback(
    (sec: number) => {
      if (!storyboard || storyboard.scenes.length === 0) return null;
      let acc = 0;
      for (let i = 0; i < storyboard.scenes.length; i++) {
        const sc = storyboard.scenes[i];
        if (sec < acc + sc.duration_sec || i === storyboard.scenes.length - 1) {
          const localSec = Math.max(0, sec - acc);
          return {
            index: i,
            scene: sc,
            progress: Math.min(1, localSec / sc.duration_sec),
          };
        }
        acc += sc.duration_sec;
      }
      return null;
    },
    [storyboard]
  );

  // Trigger scene voice narration (WAV from backend with browser SpeechSynthesis fallback)
  const playSceneNarration = useCallback(
    (scene: SceneSpec) => {
      if (muted) return;
      audioRef.current?.pause();
      window.speechSynthesis?.cancel();

      if (scene.audio_url) {
        const audio = new Audio(scene.audio_url);
        audio.playbackRate = speed;
        audioRef.current = audio;
        audio.play().catch(() => {
          // Fallback to Web Speech API
          if ('speechSynthesis' in window) {
            const utt = new SpeechSynthesisUtterance(scene.narration);
            utt.lang = lang === 'hi' ? 'hi-IN' : 'en-IN';
            utt.rate = speed;
            window.speechSynthesis.speak(utt);
          }
        });
      }
    },
    [lang, muted, speed]
  );

  // Draw current canvas frame whenever elapsedSec or storyboard updates
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !storyboard) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const dpr = window.devicePixelRatio || 1;
    const logicalW = 760;
    const logicalH = 380;
    if (canvas.width !== logicalW * dpr || canvas.height !== logicalH * dpr) {
      canvas.width = logicalW * dpr;
      canvas.height = logicalH * dpr;
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const state = getSceneState(elapsedSec);
    if (state) {
      renderSceneFrame(ctx, state.scene, state.progress, logicalW, logicalH);
    }
  }, [elapsedSec, getSceneState, storyboard]);

  // Animation & playback clock
  useEffect(() => {
    if (!playing || !storyboard) {
      lastTickRef.current = null;
      return;
    }

    const total = storyboard.total_duration_sec;

    const tick = (now: number) => {
      if (lastTickRef.current === null) lastTickRef.current = now;
      const dt = ((now - lastTickRef.current) / 1000) * speed;
      lastTickRef.current = now;

      setElapsedSec((prev) => {
        const next = prev + dt;
        if (next >= total) {
          setPlaying(false);
          audioRef.current?.pause();
          window.speechSynthesis?.cancel();
          return total;
        }
        return next;
      });
      rafRef.current = requestAnimationFrame(tick);
    };

    rafRef.current = requestAnimationFrame(tick);
    return () => {
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
    };
  }, [playing, speed, storyboard]);

  // Sync audio playback when entering a new scene during active playback
  useEffect(() => {
    if (!playing || !storyboard) return;
    const state = getSceneState(elapsedSec);
    if (state && lastAudioSceneRef.current !== state.scene.id) {
      lastAudioSceneRef.current = state.scene.id;
      playSceneNarration(state.scene);
    }
  }, [elapsedSec, getSceneState, playSceneNarration, playing, storyboard]);

  // Update playback rate dynamically
  useEffect(() => {
    if (audioRef.current) {
      audioRef.current.playbackRate = speed;
    }
  }, [speed]);

  const togglePlay = () => {
    if (!storyboard) return;
    if (playing) {
      setPlaying(false);
      audioRef.current?.pause();
      window.speechSynthesis?.cancel();
    } else {
      if (elapsedSec >= storyboard.total_duration_sec - 0.1) {
        setElapsedSec(0);
        lastAudioSceneRef.current = null;
      }
      setPlaying(true);
    }
  };

  const handleReplay = () => {
    lastAudioSceneRef.current = null;
    setElapsedSec(0);
    setPlaying(true);
  };

  const jumpToScene = (index: number) => {
    if (!storyboard) return;
    let offset = 0;
    for (let i = 0; i < index; i++) offset += storyboard.scenes[i].duration_sec;
    lastAudioSceneRef.current = null;
    setElapsedSec(offset);
    if (playing) {
      playSceneNarration(storyboard.scenes[index]);
      lastAudioSceneRef.current = storyboard.scenes[index].id;
    }
  };

  if (loading) {
    return (
      <div className="space-y-3 rounded-2xl border border-zinc-200 bg-zinc-50 p-6 dark:border-zinc-800 dark:bg-zinc-950">
        <div className="flex items-center justify-between text-xs font-medium text-zinc-600 dark:text-zinc-300">
          <span>Preparing code-animated scenes &amp; voice narration...</span>
          <span>{loadingProgress}%</span>
        </div>
        <div className="h-2 w-full overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
          <div
            className="h-full rounded-full bg-blue-600 transition-all duration-300"
            style={{ width: `${loadingProgress}%` }}
          />
        </div>
      </div>
    );
  }

  if (errorMsg || !storyboard) {
    return (
      <div className="flex items-start gap-2.5 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-200">
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
        <div>
          <p className="font-semibold">Video preview unavailable</p>
          <p className="mt-0.5">{errorMsg || 'Unknown error'}</p>
        </div>
      </div>
    );
  }

  const current = getSceneState(elapsedSec);
  const progressPct = Math.min(100, (elapsedSec / storyboard.total_duration_sec) * 100);

  return (
    <div className="space-y-3">
      {/* Studio Video Switcher: InVideo MP4 | Canva Deck MP4 | Interactive Scene Canvas */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-zinc-200 bg-zinc-50 p-1.5 text-xs dark:border-zinc-800 dark:bg-zinc-900">
        <div className="flex flex-wrap gap-1">
          <button
            type="button"
            onClick={() => {
              setPlaying(false);
              audioRef.current?.pause();
              setVideoMode('invideo');
            }}
            className={cn(
              'rounded-lg px-2.5 py-1.5 font-medium transition',
              videoMode === 'invideo' ? 'bg-blue-600 text-white' : 'text-zinc-600 hover:bg-zinc-200/70 dark:text-zinc-300'
            )}
          >
            InVideo Logo Intro (MP4)
          </button>
          <button
            type="button"
            onClick={() => {
              setPlaying(false);
              audioRef.current?.pause();
              setVideoMode('canva');
            }}
            className={cn(
              'rounded-lg px-2.5 py-1.5 font-medium transition',
              videoMode === 'canva' ? 'bg-blue-600 text-white' : 'text-zinc-600 hover:bg-zinc-200/70 dark:text-zinc-300'
            )}
          >
            Canva Explainer (MP4)
          </button>
          <button
            type="button"
            onClick={() => setVideoMode('interactive')}
            className={cn(
              'rounded-lg px-2.5 py-1.5 font-medium transition',
              videoMode === 'interactive' ? 'bg-blue-600 text-white' : 'text-zinc-600 hover:bg-zinc-200/70 dark:text-zinc-300'
            )}
          >
            Interactive Concept Explainer
          </button>
        </div>
      </div>

      {videoMode === 'invideo' ? (
        <div className="space-y-2">
          <div className="overflow-hidden rounded-2xl border border-zinc-200 bg-slate-950 shadow-md dark:border-zinc-800">
            <video
              key="invideo-mp4"
              src={`${BRAND_BASE}/brand/covach-invideo-intro.mp4`}
              controls
              playsInline
              loop
              className="aspect-video w-full bg-slate-950"
            />
          </div>
          <p className="text-[11px] text-zinc-500 dark:text-zinc-400">
            Animated in <strong>InVideo Studio</strong> featuring the COVACH Shield emblem, wordmark reveal, and core pillars.
          </p>
        </div>
      ) : videoMode === 'canva' ? (
        <div className="space-y-2">
          <div className="overflow-hidden rounded-2xl border border-zinc-200 bg-slate-950 shadow-md dark:border-zinc-800">
            <video
              key="canva-mp4"
              src={`${BRAND_BASE}/brand/covach-explainer-canva.mp4`}
              controls
              playsInline
              className="aspect-video w-full bg-slate-950"
            />
          </div>
          <p className="text-[11px] text-zinc-500 dark:text-zinc-400">
            3-scene product explainer video created and exported from <strong>Canva</strong>.
          </p>
        </div>
      ) : (
        <>
          {/* Header & Language Switch */}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">{storyboard.title}</h3>
              <p className="text-[11px] text-zinc-500 dark:text-zinc-400">{storyboard.subtitle}</p>
            </div>
            <div className="inline-flex rounded-xl border border-zinc-200 p-0.5 text-xs dark:border-zinc-800">
              <button
                onClick={() => setLang('en')}
                className={cn(
                  'rounded-lg px-2.5 py-1 font-medium transition',
                  lang === 'en' ? 'bg-blue-600 text-white' : 'text-zinc-500 hover:text-zinc-900 dark:text-zinc-400'
                )}
              >
                English
              </button>
              <button
                onClick={() => setLang('hi')}
                className={cn(
                  'rounded-lg px-2.5 py-1 font-medium transition',
                  lang === 'hi' ? 'bg-blue-600 text-white' : 'text-zinc-500 hover:text-zinc-900 dark:text-zinc-400'
                )}
              >
                हिन्दी
              </button>
            </div>
          </div>

      {/* Animated Canvas Stage */}
      <div className="relative overflow-hidden rounded-2xl border border-zinc-200 bg-slate-950 shadow-md dark:border-zinc-800">
        <canvas ref={canvasRef} className="aspect-[2/1] w-full block" />

        {/* Live Caption Overlay */}
        {current && (
          <div className="border-t border-white/10 bg-slate-950/95 px-4 py-2.5 text-center">
            <p className="text-xs font-medium text-slate-100 sm:text-sm">{current.scene.caption}</p>
          </div>
        )}
      </div>

      {/* Scrubber */}
      <div className="space-y-1.5">
        <div
          onClick={(e) => {
            const rect = e.currentTarget.getBoundingClientRect();
            const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
            lastAudioSceneRef.current = null;
            setElapsedSec(ratio * storyboard.total_duration_sec);
          }}
          className="h-2 w-full cursor-pointer overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800"
        >
          <div className="h-full rounded-full bg-blue-600 transition-all" style={{ width: `${progressPct}%` }} />
        </div>

        {/* Scene Chapter Pills */}
        <div className="flex flex-wrap gap-1.5">
          {storyboard.scenes.map((sc, idx) => (
            <button
              key={sc.id}
              onClick={() => jumpToScene(idx)}
              className={cn(
                'rounded-lg px-2.5 py-1 text-[11px] font-medium transition',
                current?.index === idx
                  ? 'bg-blue-50 text-blue-700 dark:bg-blue-950/60 dark:text-blue-300'
                  : 'bg-zinc-100 text-zinc-600 hover:bg-zinc-200 dark:bg-zinc-900 dark:text-zinc-400'
              )}
            >
              {sc.title}
            </button>
          ))}
        </div>
      </div>

      {/* Player Controls */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-zinc-200 bg-zinc-50 px-3 py-2 dark:border-zinc-800 dark:bg-zinc-900/70">
        <div className="flex items-center gap-2">
          <button
            onClick={togglePlay}
            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700"
          >
            {playing ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
            {playing ? 'Pause' : elapsedSec > 0 && elapsedSec < storyboard.total_duration_sec ? 'Resume' : 'Play'}
          </button>
          <button
            onClick={handleReplay}
            className="inline-flex items-center gap-1 rounded-lg border border-zinc-200 bg-white px-2.5 py-1.5 text-xs font-medium text-zinc-700 hover:bg-zinc-100 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Replay
          </button>
          <button
            onClick={() => {
              const nextMuted = !muted;
              setMuted(nextMuted);
              if (nextMuted) {
                audioRef.current?.pause();
                window.speechSynthesis?.cancel();
              }
            }}
            className="rounded-lg p-1.5 text-zinc-600 hover:bg-zinc-200/70 dark:text-zinc-300 dark:hover:bg-zinc-800"
            title={muted ? 'Unmute narration' : 'Mute narration'}
          >
            {muted ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
          </button>
          <span className="text-xs tabular-nums text-zinc-500">
            {Math.floor(elapsedSec)}s / {storyboard.total_duration_sec}s
          </span>
        </div>

        {/* Speed Controls */}
        <div className="flex items-center gap-1">
            <span className="mr-1 text-[11px] text-zinc-500">Speed:</span>
            {SPEEDS.map((sp) => (
              <button
                key={sp}
                onClick={() => setSpeed(sp)}
                className={cn(
                  'rounded-md px-2 py-1 text-[11px] font-medium transition',
                  speed === sp
                    ? 'bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900'
                    : 'text-zinc-600 hover:bg-zinc-200/70 dark:text-zinc-400 dark:hover:bg-zinc-800'
                )}
              >
                {sp}x
              </button>
            ))}
          </div>
        </div>
        </>
      )}
    </div>
  );
};
