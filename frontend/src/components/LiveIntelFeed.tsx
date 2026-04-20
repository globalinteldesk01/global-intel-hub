import { IntelArticle } from '@/hooks/useLiveIntel';
import { formatDistanceToNow } from 'date-fns';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Badge } from '@/components/ui/badge';
import { MapPin, Clock, ExternalLink, ShieldAlert, AlertTriangle, TrendingUp, ShieldCheck, Zap } from 'lucide-react';

const threatCfg: Record<string, { color: string; accent: string; icon: any; label: string }> = {
  critical: { color: 'text-red-400', accent: 'from-red-600 via-red-500 to-red-400', icon: ShieldAlert, label: 'CRITICAL' },
  high: { color: 'text-orange-400', accent: 'from-orange-600 via-orange-500 to-orange-400', icon: AlertTriangle, label: 'HIGH' },
  elevated: { color: 'text-amber-400', accent: 'from-amber-600 via-amber-500 to-amber-400', icon: TrendingUp, label: 'ELEVATED' },
  low: { color: 'text-emerald-400', accent: 'from-emerald-600 via-emerald-500 to-emerald-400', icon: ShieldCheck, label: 'LOW' },
};

const confCfg: Record<string, string> = {
  verified: 'text-emerald-400 border-emerald-500/40',
  developing: 'text-amber-400 border-amber-500/40',
  breaking: 'text-red-400 border-red-500/40',
};

const catCfg: Record<string, string> = {
  security: 'bg-teal-500/15 text-teal-300 border-teal-500/30',
  diplomacy: 'bg-blue-500/15 text-blue-300 border-blue-500/30',
  economy: 'bg-green-500/15 text-green-300 border-green-500/30',
  conflict: 'bg-red-500/15 text-red-300 border-red-500/30',
  humanitarian: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  technology: 'bg-purple-500/15 text-purple-300 border-purple-500/30',
  cyber: 'bg-fuchsia-500/15 text-fuchsia-300 border-fuchsia-500/30',
  military: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  natural_disaster: 'bg-orange-500/15 text-orange-300 border-orange-500/30',
  general: 'bg-slate-500/15 text-slate-300 border-slate-500/30',
};

interface Props {
  articles: IntelArticle[];
  onSelect?: (a: IntelArticle) => void;
  selectedId?: string | null;
  latestIds?: Set<string>;
}

export function LiveIntelFeed({ articles, onSelect, selectedId, latestIds }: Props) {
  return (
    <ScrollArea className="h-full">
      <div className="p-2 space-y-1.5">
        {articles.length === 0 && (
          <div className="p-6 text-center text-xs text-muted-foreground">
            <Zap className="w-6 h-6 mx-auto mb-2 opacity-40" />
            Waiting for live intel...
          </div>
        )}
        {articles.map((a) => {
          const t = threatCfg[a.threat_level] || threatCfg.low;
          const TIcon = t.icon;
          const isNew = latestIds?.has(a.id);
          return (
            <article
              key={a.id}
              onClick={() => onSelect?.(a)}
              className={`group cursor-pointer rounded-xl overflow-hidden border transition-all ${
                selectedId === a.id
                  ? 'border-primary/50 bg-primary/10 shadow-lg shadow-primary/10'
                  : 'border-border/50 bg-gradient-to-br from-secondary/50 via-secondary/30 to-transparent hover:border-primary/30 hover:bg-primary/5'
              }`}
            >
              <div className={`h-1 w-full bg-gradient-to-r ${t.accent}`} />
              {isNew && (
                <div className="px-3 pt-2 -mb-1 flex items-center gap-1 text-[9px] font-mono uppercase tracking-widest text-emerald-400">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" /> NEW
                </div>
              )}
              <div className="p-3">
                <div className="flex items-center gap-1.5 mb-2 flex-wrap">
                  <Badge variant="outline" className={`text-[9px] uppercase tracking-wider font-bold ${catCfg[a.category] || catCfg.general}`}>
                    {a.category}
                  </Badge>
                  <Badge variant="outline" className={`text-[9px] uppercase tracking-wider ${confCfg[a.confidence_level] || ''}`}>
                    {a.confidence_level}
                  </Badge>
                  <Badge variant="outline" className={`ml-auto text-[9px] uppercase tracking-wider font-bold ${t.color} border-current/40`}>
                    <TIcon className="w-2.5 h-2.5 mr-0.5" />
                    {t.label}
                  </Badge>
                </div>
                <h3 className="text-sm font-semibold leading-snug line-clamp-2 mb-1.5 group-hover:text-primary transition-colors">{a.title}</h3>
                {a.summary && (
                  <p className="text-xs text-muted-foreground line-clamp-2 mb-2 leading-relaxed">{a.summary}</p>
                )}
                <div className="flex items-center justify-between text-[10px] text-muted-foreground pt-2 border-t border-border/30">
                  <div className="flex items-center gap-2 min-w-0 truncate">
                    {(a.place || a.country) && (
                      <span className="flex items-center gap-1 truncate">
                        <MapPin className="w-3 h-3 text-primary/70 shrink-0" />
                        <span className="truncate">{a.place || a.country}</span>
                      </span>
                    )}
                    <span className="truncate opacity-80">{a.source}</span>
                  </div>
                  <span className="flex items-center gap-1 shrink-0">
                    <Clock className="w-3 h-3" />
                    {formatDistanceToNow(new Date(a.published_at), { addSuffix: true }).replace('about ', '')}
                  </span>
                </div>
              </div>
            </article>
          );
        })}
      </div>
    </ScrollArea>
  );
}
