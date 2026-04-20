import { useEffect, useRef, useMemo } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import 'leaflet.markercluster/dist/MarkerCluster.css';
import 'leaflet.markercluster/dist/MarkerCluster.Default.css';
import 'leaflet.markercluster';
import { IntelArticle } from '@/hooks/useLiveIntel';

delete (L.Icon.Default.prototype as any)._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon-2x.png',
  iconUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon.png',
  shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-shadow.png',
});

const threatColors: Record<string, string> = {
  low: '#22c55e',
  elevated: '#eab308',
  high: '#f97316',
  critical: '#ef4444',
};

const categoryColors: Record<string, string> = {
  security: '#14b8a6',
  diplomacy: '#3b82f6',
  economy: '#22c55e',
  conflict: '#ef4444',
  humanitarian: '#f59e0b',
  technology: '#8b5cf6',
  cyber: '#a855f7',
  military: '#dc2626',
  natural_disaster: '#f97316',
  general: '#64748b',
};

function buildIcon(article: IntelArticle, pulse = false): L.DivIcon {
  const tColor = threatColors[article.threat_level] || '#64748b';
  const cColor = categoryColors[article.category] || '#64748b';
  const label = (article.category || 'general').slice(0, 1).toUpperCase();
  const size = article.threat_level === 'critical' ? 36 : article.threat_level === 'high' ? 30 : 24;
  return L.divIcon({
    className: 'intel-live-pin',
    html: `
      <div style="position:relative; width:${size}px; height:${size}px;">
        ${pulse ? `<div style="position:absolute; inset:-6px; border-radius:50%; background:${tColor}; opacity:.35; animation:pingPulse 1.6s cubic-bezier(0,0,.2,1) infinite;"></div>` : ''}
        <div style="position:absolute; inset:0; border-radius:50%; background:${cColor}; border:3px solid ${tColor}; box-shadow:0 2px 8px rgba(0,0,0,.55); display:flex; align-items:center; justify-content:center; color:#fff; font-weight:700; font-size:${size * 0.45}px; font-family: -apple-system,system-ui,sans-serif;">${label}</div>
      </div>
    `,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  });
}

interface Props {
  articles: IntelArticle[];
  selectedId?: string | null;
  onSelect?: (a: IntelArticle) => void;
  latestIds?: Set<string>; // ids to pulse
  darkTiles?: boolean;
}

export function LiveIntelMap({ articles, selectedId, onSelect, latestIds, darkTiles = true }: Props) {
  const mapEl = useRef<HTMLDivElement>(null);
  const mapRef = useRef<L.Map | null>(null);
  const clusterRef = useRef<any>(null);
  const markerMap = useRef<Map<string, L.Marker>>(new Map());

  const geocoded = useMemo(() => articles.filter(a => a.is_geocoded && typeof a.lat === 'number' && typeof a.lon === 'number'), [articles]);

  // init
  useEffect(() => {
    if (!mapEl.current || mapRef.current) return;
    const map = L.map(mapEl.current, {
      center: [20, 0],
      zoom: 2,
      worldCopyJump: true,
      minZoom: 2,
      zoomControl: true,
      preferCanvas: true,
    });

    const tileUrl = darkTiles
      ? 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png'
      : 'https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png';
    L.tileLayer(tileUrl, {
      attribution: '\u00a9 OpenStreetMap \u00a9 CARTO',
      subdomains: 'abcd',
      maxZoom: 19,
    }).addTo(map);

    const cluster = (L as any).markerClusterGroup({
      chunkedLoading: true,
      showCoverageOnHover: false,
      maxClusterRadius: 50,
      iconCreateFunction: (c: any) => {
        const n = c.getChildCount();
        const size = n > 100 ? 54 : n > 20 ? 46 : 38;
        return L.divIcon({
          html: `<div style="width:${size}px;height:${size}px;border-radius:50%;background:radial-gradient(circle at 30% 30%, #14b8a6, #0f766e);border:2px solid rgba(255,255,255,.6);color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:${size*0.38}px;box-shadow:0 0 12px rgba(20,184,166,.45);">${n}</div>`,
          className: 'intel-live-cluster',
          iconSize: [size, size],
        });
      },
    });
    map.addLayer(cluster);
    mapRef.current = map;
    clusterRef.current = cluster;

    // inject pulse CSS
    if (!document.getElementById('live-intel-style')) {
      const s = document.createElement('style');
      s.id = 'live-intel-style';
      s.textContent = `@keyframes pingPulse{0%{transform:scale(1);opacity:.8}75%,100%{transform:scale(2.5);opacity:0}}`;
      document.head.appendChild(s);
    }

    return () => {
      try { map.remove(); } catch {}
      mapRef.current = null;
      clusterRef.current = null;
      markerMap.current.clear();
    };
  }, [darkTiles]);

  // diff markers
  useEffect(() => {
    if (!clusterRef.current) return;
    const cluster = clusterRef.current;
    const existingIds = new Set(markerMap.current.keys());
    const incomingIds = new Set(geocoded.map(a => a.id));

    // remove stale
    for (const id of existingIds) {
      if (!incomingIds.has(id)) {
        const m = markerMap.current.get(id);
        if (m) { cluster.removeLayer(m); markerMap.current.delete(id); }
      }
    }

    // add / update
    const toAdd: L.Marker[] = [];
    for (const a of geocoded) {
      const pulse = !!(latestIds && latestIds.has(a.id));
      let m = markerMap.current.get(a.id);
      if (!m) {
        m = L.marker([a.lat as number, a.lon as number], { icon: buildIcon(a, pulse) });
        m.bindTooltip(
          `<div style="max-width:260px;font-size:12px;">
            <div style="font-weight:600;margin-bottom:4px;color:${threatColors[a.threat_level] || '#fff'};text-transform:uppercase;font-size:10px;letter-spacing:.6px">${a.threat_level} \u2022 ${a.category}</div>
            <div style="font-weight:600;margin-bottom:3px">${escapeHtml(a.title)}</div>
            <div style="opacity:.75">${escapeHtml(a.place || a.country || '')} \u2022 ${escapeHtml(a.source)}</div>
          </div>`,
          { direction: 'top', offset: [0, -6], opacity: 0.95, className: 'intel-tip' }
        );
        m.on('click', () => onSelect?.(a));
        markerMap.current.set(a.id, m);
        toAdd.push(m);
      } else {
        m.setIcon(buildIcon(a, pulse));
      }
    }
    if (toAdd.length) cluster.addLayers(toAdd);
  }, [geocoded, latestIds, onSelect]);

  // focus selection
  useEffect(() => {
    if (!selectedId || !mapRef.current) return;
    const m = markerMap.current.get(selectedId);
    if (m) {
      mapRef.current.flyTo(m.getLatLng(), Math.max(mapRef.current.getZoom(), 5), { duration: 0.6 });
      m.openTooltip();
    }
  }, [selectedId]);

  return (
    <div className="relative w-full h-full">
      <div ref={mapEl} className="w-full h-full" />
      <div className="absolute top-3 left-3 z-[400] bg-background/80 backdrop-blur px-3 py-1.5 rounded-lg border border-border text-[11px] font-mono flex items-center gap-2">
        <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
        <span className="text-muted-foreground uppercase tracking-wider">Live Pins</span>
        <span className="font-bold text-foreground">{geocoded.length}</span>
      </div>
    </div>
  );
}

function escapeHtml(s: string): string {
  return (s || '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c] as string));
}
