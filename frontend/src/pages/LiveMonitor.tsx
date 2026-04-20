import { useEffect, useMemo, useRef, useState } from 'react';
import { Header } from '@/components/Header';
import { LiveIntelMap } from '@/components/LiveIntelMap';
import { LiveIntelFeed } from '@/components/LiveIntelFeed';
import { LiveIntelDetail } from '@/components/LiveIntelDetail';
import { useLiveIntel, IntelArticle, LiveIntelFilters } from '@/hooks/useLiveIntel';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Badge } from '@/components/ui/badge';
import { RefreshCw, Play, Pause, Search, Activity, AlertTriangle, Zap, Globe, MapPin } from 'lucide-react';

const CATEGORIES = ['all', 'conflict', 'security', 'military', 'diplomacy', 'cyber', 'economy', 'humanitarian', 'natural_disaster', 'technology', 'general'];
const THREATS = ['all', 'critical', 'high', 'elevated', 'low'];
const TIME_WINDOWS = [
  { v: 1, l: '1h' }, { v: 6, l: '6h' }, { v: 24, l: '24h' }, { v: 72, l: '3d' }, { v: 168, l: '7d' },
];

export default function LiveMonitor() {
  const [category, setCategory] = useState<string>('all');
  const [threat, setThreat] = useState<string>('all');
  const [since, setSince] = useState<number>(24);
  const [search, setSearch] = useState('');
  const [geocodedOnly, setGeocodedOnly] = useState<boolean>(false);
  const [selected, setSelected] = useState<IntelArticle | null>(null);
  const [searchDebounced, setSearchDebounced] = useState('');

  useEffect(() => {
    const t = setTimeout(() => setSearchDebounced(search.trim()), 300);
    return () => clearTimeout(t);
  }, [search]);

  const filters: LiveIntelFilters = useMemo(() => ({
    category: category === 'all' ? undefined : category,
    threat_level: threat === 'all' ? undefined : threat,
    since_hours: since,
    geocoded_only: geocodedOnly,
    search: searchDebounced || undefined,
  }), [category, threat, since, geocodedOnly, searchDebounced]);

  const { articles, stats, loading, connected, paused, togglePause, forceRefresh, refetch } = useLiveIntel(filters, 300);

  // Track latest "new" article IDs for pulse animation (5s decay)
  const [latestIds, setLatestIds] = useState<Set<string>>(new Set());
  const prevIds = useRef<Set<string>>(new Set());

  useEffect(() => {
    const current = new Set(articles.map(a => a.id));
    const newly = new Set<string>();
    for (const id of current) {
      if (!prevIds.current.has(id) && prevIds.current.size > 0) newly.add(id);
    }
    prevIds.current = current;
    if (newly.size > 0) {
      setLatestIds((old) => {
        const merged = new Set(old);
        newly.forEach(id => merged.add(id));
        return merged;
      });
      // decay each new id after 6s
      const timer = setTimeout(() => {
        setLatestIds((old) => {
          const next = new Set(old);
          newly.forEach(id => next.delete(id));
          return next;
        });
      }, 6000);
      return () => clearTimeout(timer);
    }
  }, [articles]);

  const criticalCount = articles.filter(a => a.threat_level === 'critical').length;
  const highCount = articles.filter(a => a.threat_level === 'high').length;
  const geocodedCount = articles.filter(a => a.is_geocoded).length;

  return (
    <div className="h-screen flex flex-col bg-background grid-pattern">
      <Header onToggleSidebar={() => {}} showSidebar={true} newsItems={[]} />

      {/* Top control bar */}
      <div className="border-b border-border bg-card/40 backdrop-blur px-4 py-2 flex items-center gap-3 flex-wrap">
        <div className="flex items-center gap-2">
          <div className={`w-2 h-2 rounded-full ${connected ? 'bg-emerald-500 animate-pulse' : 'bg-rose-500'}`} />
          <span className="text-[11px] font-mono uppercase tracking-wider text-muted-foreground">
            {connected ? 'Live Stream Connected' : 'Reconnecting\u2026'}
          </span>
        </div>

        <div className="h-4 w-px bg-border" />

        <div className="flex items-center gap-3 text-[11px] font-mono">
          <span className="flex items-center gap-1"><Activity className="w-3 h-3 text-primary" /> <span className="text-muted-foreground">24h</span> <b>{stats?.last_24h ?? 0}</b></span>
          <span className="flex items-center gap-1"><Zap className="w-3 h-3 text-amber-400" /> <span className="text-muted-foreground">1h</span> <b>{stats?.last_1h ?? 0}</b></span>
          <span className="flex items-center gap-1"><AlertTriangle className="w-3 h-3 text-red-400" /> <span className="text-muted-foreground">Critical</span> <b className="text-red-400">{criticalCount}</b></span>
          <span className="flex items-center gap-1"><AlertTriangle className="w-3 h-3 text-orange-400" /> <span className="text-muted-foreground">High</span> <b className="text-orange-400">{highCount}</b></span>
          <span className="flex items-center gap-1"><MapPin className="w-3 h-3 text-emerald-400" /> <span className="text-muted-foreground">Pinned</span> <b>{geocodedCount}</b></span>
        </div>

        <div className="h-4 w-px bg-border" />

        <div className="relative flex-1 min-w-[180px] max-w-[320px]">
          <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-muted-foreground" />
          <Input
            placeholder="Search headlines, tags, places\u2026"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-8 h-8 text-xs bg-secondary/50"
          />
        </div>

        <Select value={category} onValueChange={setCategory}>
          <SelectTrigger className="h-8 text-xs w-[140px]">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {CATEGORIES.map(c => <SelectItem key={c} value={c} className="text-xs capitalize">{c.replace('_',' ')}</SelectItem>)}
          </SelectContent>
        </Select>

        <Select value={threat} onValueChange={setThreat}>
          <SelectTrigger className="h-8 text-xs w-[120px]">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {THREATS.map(c => <SelectItem key={c} value={c} className="text-xs capitalize">{c}</SelectItem>)}
          </SelectContent>
        </Select>

        <Select value={String(since)} onValueChange={(v) => setSince(Number(v))}>
          <SelectTrigger className="h-8 text-xs w-[90px]">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {TIME_WINDOWS.map(w => <SelectItem key={w.v} value={String(w.v)} className="text-xs">{w.l}</SelectItem>)}
          </SelectContent>
        </Select>

        <Button size="sm" variant={geocodedOnly ? 'default' : 'outline'} className="h-8 text-xs" onClick={() => setGeocodedOnly(v => !v)}>
          <MapPin className="w-3 h-3 mr-1" /> Geo Only
        </Button>

        <Button size="sm" variant="outline" className="h-8 text-xs" onClick={togglePause} title={paused ? 'Resume live updates' : 'Pause live updates'}>
          {paused ? <Play className="w-3 h-3 mr-1" /> : <Pause className="w-3 h-3 mr-1" />}
          {paused ? 'Resume' : 'Pause'}
        </Button>

        <Button size="sm" variant="outline" className="h-8 text-xs" onClick={forceRefresh}>
          <RefreshCw className="w-3 h-3 mr-1" /> Refresh
        </Button>
      </div>

      <div className="flex-1 flex overflow-hidden">
        {/* Feed */}
        <aside className="w-[360px] border-r border-border flex flex-col">
          <div className="px-3 py-2 border-b border-border flex items-center justify-between bg-card/40">
            <div className="flex items-center gap-2">
              <Globe className="w-3.5 h-3.5 text-primary" />
              <span className="text-xs font-semibold uppercase tracking-wider">Live Feed</span>
              <Badge variant="outline" className="text-[10px]">{articles.length}</Badge>
            </div>
            {loading && <RefreshCw className="w-3 h-3 animate-spin text-muted-foreground" />}
          </div>
          <div className="flex-1 min-h-0">
            <LiveIntelFeed
              articles={articles}
              onSelect={setSelected}
              selectedId={selected?.id}
              latestIds={latestIds}
            />
          </div>
        </aside>

        {/* Map */}
        <main className="flex-1 relative">
          <LiveIntelMap
            articles={articles}
            selectedId={selected?.id}
            onSelect={setSelected}
            latestIds={latestIds}
          />
        </main>

        {/* Detail */}
        {selected && (
          <aside className="w-[340px] border-l border-border bg-background">
            <LiveIntelDetail article={selected} onClose={() => setSelected(null)} />
          </aside>
        )}
      </div>
    </div>
  );
}
