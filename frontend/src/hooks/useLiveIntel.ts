import { useEffect, useRef, useState, useCallback } from 'react';

export interface IntelArticle {
  id: string;
  content_hash: string;
  title: string;
  summary: string;
  original_summary?: string;
  url: string;
  source: string;
  source_credibility: 'high' | 'medium' | 'low';
  published_at: string;
  fetched_at: string;
  lat: number | null;
  lon: number | null;
  place: string | null;
  country: string | null;
  region: string | null;
  category: string;
  threat_level: 'critical' | 'high' | 'elevated' | 'low';
  confidence_level: 'verified' | 'developing' | 'breaking';
  actor_type: string;
  tags: string[];
  is_analyzed: boolean;
  is_geocoded: boolean;
  is_intel_relevant: boolean;
  magnitude?: number | null;
  raw_type: string;
}

export interface IntelStats {
  total: number;
  last_24h: number;
  last_1h: number;
  critical_24h: number;
  geocoded: number;
  by_category: Record<string, number>;
  scheduler: { last_fetch: string | null; last_new: number; running: boolean };
  ws_clients: number;
}

export interface LiveIntelFilters {
  category?: string;
  threat_level?: string;
  source?: string;
  since_hours?: number;
  geocoded_only?: boolean;
  search?: string;
}

function getBackendUrl(): string {
  // Prefer same-origin (K8s ingress routes /api/* to backend:8001).
  // This makes it resilient to preview URL changes.
  if (typeof window !== 'undefined') return window.location.origin;
  const v = (import.meta as any)?.env?.REACT_APP_BACKEND_URL || (import.meta as any)?.env?.VITE_BACKEND_URL;
  if (v) return v;
  return '';
}

export function useLiveIntel(filters: LiveIntelFilters = {}, limit = 200) {
  const [articles, setArticles] = useState<IntelArticle[]>([]);
  const [stats, setStats] = useState<IntelStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [connected, setConnected] = useState(false);
  const [paused, setPaused] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);
  const pausedRef = useRef(false);
  const pendingRef = useRef<IntelArticle[]>([]);

  pausedRef.current = paused;

  const backendUrl = getBackendUrl();

  const buildQuery = useCallback(() => {
    const params = new URLSearchParams();
    params.set('limit', String(limit));
    params.set('since_hours', String(filters.since_hours ?? 24));
    if (filters.category) params.set('category', filters.category);
    if (filters.threat_level) params.set('threat_level', filters.threat_level);
    if (filters.source) params.set('source', filters.source);
    if (filters.geocoded_only) params.set('geocoded_only', 'true');
    if (filters.search) params.set('search', filters.search);
    return params.toString();
  }, [filters.category, filters.threat_level, filters.source, filters.since_hours, filters.geocoded_only, filters.search, limit]);

  const fetchInitial = useCallback(async () => {
    try {
      setLoading(true);
      const q = buildQuery();
      const [listRes, statsRes] = await Promise.all([
        fetch(`${backendUrl}/api/intel/live?${q}`),
        fetch(`${backendUrl}/api/intel/stats`),
      ]);
      if (listRes.ok) {
        const data = await listRes.json();
        setArticles(data.items || []);
      }
      if (statsRes.ok) {
        setStats(await statsRes.json());
      }
    } catch (e) {
      console.error('Intel fetch error', e);
    } finally {
      setLoading(false);
    }
  }, [backendUrl, buildQuery]);

  const refreshStats = useCallback(async () => {
    try {
      const res = await fetch(`${backendUrl}/api/intel/stats`);
      if (res.ok) setStats(await res.json());
    } catch {}
  }, [backendUrl]);

  const forceRefresh = useCallback(async () => {
    try {
      await fetch(`${backendUrl}/api/intel/refresh`, { method: 'POST' });
      await fetchInitial();
    } catch (e) {
      console.error(e);
    }
  }, [backendUrl, fetchInitial]);

  const matchesFilter = useCallback((a: IntelArticle) => {
    if (!a.is_intel_relevant) return false;
    if (filters.category && a.category !== filters.category) return false;
    if (filters.threat_level && a.threat_level !== filters.threat_level) return false;
    if (filters.source && a.source !== filters.source) return false;
    if (filters.geocoded_only && !a.is_geocoded) return false;
    if (filters.search) {
      const q = filters.search.toLowerCase();
      const hay = `${a.title} ${a.summary} ${(a.tags || []).join(' ')}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  }, [filters.category, filters.threat_level, filters.source, filters.geocoded_only, filters.search]);

  const applyNew = useCallback((incoming: IntelArticle) => {
    if (!matchesFilter(incoming)) return;
    setArticles((prev) => {
      if (prev.some((p) => p.id === incoming.id || p.content_hash === incoming.content_hash)) {
        return prev.map((p) => ((p.id === incoming.id || p.content_hash === incoming.content_hash) ? { ...p, ...incoming } : p));
      }
      return [incoming, ...prev].slice(0, limit);
    });
  }, [matchesFilter, limit]);

  // initial fetch on mount / filter change
  useEffect(() => { fetchInitial(); }, [fetchInitial]);

  // periodic stats refresh
  useEffect(() => {
    const t = setInterval(refreshStats, 10000);
    return () => clearInterval(t);
  }, [refreshStats]);

  // periodic list refresh as a safety net (every 30s)
  useEffect(() => {
    const t = setInterval(() => { if (!pausedRef.current) fetchInitial(); }, 30000);
    return () => clearInterval(t);
  }, [fetchInitial]);

  // websocket
  useEffect(() => {
    let closed = false;
    let reconnectTimer: any;

    const connect = () => {
      try {
        const url = backendUrl.replace(/^http/, 'ws') + '/api/intel/stream';
        const ws = new WebSocket(url);
        wsRef.current = ws;
        ws.onopen = () => {
          setConnected(true);
          // keepalive ping every 25s
          (ws as any)._ka = setInterval(() => {
            try { ws.send('ping'); } catch {}
          }, 25000);
        };
        ws.onclose = () => {
          setConnected(false);
          if ((ws as any)._ka) clearInterval((ws as any)._ka);
          if (!closed) {
            reconnectTimer = setTimeout(connect, 3000);
          }
        };
        ws.onerror = () => { try { ws.close(); } catch {} };
        ws.onmessage = (evt) => {
          try {
            if (evt.data === 'pong') return;
            const msg = JSON.parse(evt.data);
            if (msg.type === 'new' && msg.article) {
              if (pausedRef.current) {
                pendingRef.current.push(msg.article);
                return;
              }
              applyNew(msg.article);
            }
          } catch {}
        };
      } catch (e) {
        console.error('ws err', e);
        reconnectTimer = setTimeout(connect, 5000);
      }
    };
    connect();
    return () => {
      closed = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      try { wsRef.current?.close(); } catch {}
    };
  }, [backendUrl, applyNew]);

  // resume handler
  const togglePause = useCallback(() => {
    setPaused((p) => {
      const next = !p;
      if (!next) {
        // drain pending
        const pend = pendingRef.current;
        pendingRef.current = [];
        pend.forEach(applyNew);
      }
      return next;
    });
  }, [applyNew]);

  return { articles, stats, loading, connected, paused, togglePause, refreshStats, forceRefresh, refetch: fetchInitial };
}
