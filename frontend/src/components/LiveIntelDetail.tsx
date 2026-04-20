import { IntelArticle } from '@/hooks/useLiveIntel';
import { formatDistanceToNow, format } from 'date-fns';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { ScrollArea } from '@/components/ui/scroll-area';
import { X, ExternalLink, MapPin, Clock, Shield, Tag, Globe2, Radio } from 'lucide-react';

interface Props { article: IntelArticle; onClose?: () => void; }

export function LiveIntelDetail({ article: a, onClose }: Props) {
  const threatColor: Record<string, string> = {
    critical: 'text-red-400 bg-red-500/10 border-red-500/30',
    high: 'text-orange-400 bg-orange-500/10 border-orange-500/30',
    elevated: 'text-amber-400 bg-amber-500/10 border-amber-500/30',
    low: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/30',
  };
  return (
    <div className="h-full flex flex-col">
      <div className="p-3 border-b border-border flex items-center justify-between bg-card/50">
        <div className="flex items-center gap-2">
          <Radio className="w-4 h-4 text-primary" />
          <h3 className="text-xs font-bold uppercase tracking-wider">Intel Detail</h3>
        </div>
        {onClose && (
          <Button variant="ghost" size="icon" className="h-6 w-6" onClick={onClose}>
            <X className="w-4 h-4" />
          </Button>
        )}
      </div>
      <ScrollArea className="flex-1">
        <div className="p-4 space-y-4">
          <div className="space-y-2">
            <div className="flex items-center gap-1.5 flex-wrap">
              <Badge variant="outline" className={`uppercase text-[10px] tracking-wider font-bold ${threatColor[a.threat_level] || ''}`}>
                {a.threat_level}
              </Badge>
              <Badge variant="outline" className="uppercase text-[10px] tracking-wider">{a.category}</Badge>
              <Badge variant="outline" className="uppercase text-[10px] tracking-wider">{a.confidence_level}</Badge>
              {a.actor_type && <Badge variant="outline" className="uppercase text-[10px] tracking-wider">{a.actor_type}</Badge>}
            </div>
            <h2 className="text-base font-semibold leading-snug">{a.title}</h2>
            {a.summary && (
              <p className="text-sm text-muted-foreground leading-relaxed">{a.summary}</p>
            )}
          </div>

          <div className="space-y-2 border-t border-border pt-3">
            <div className="flex items-center gap-2 text-xs">
              <Globe2 className="w-3.5 h-3.5 text-primary/70" />
              <span className="text-muted-foreground">Source</span>
              <span className="ml-auto font-mono">{a.source}</span>
            </div>
            {(a.place || a.country) && (
              <div className="flex items-center gap-2 text-xs">
                <MapPin className="w-3.5 h-3.5 text-primary/70" />
                <span className="text-muted-foreground">Location</span>
                <span className="ml-auto font-mono text-right">{[a.place, a.country].filter(Boolean).join(', ')}</span>
              </div>
            )}
            {a.lat != null && a.lon != null && (
              <div className="flex items-center gap-2 text-xs">
                <MapPin className="w-3.5 h-3.5 text-primary/70" />
                <span className="text-muted-foreground">Coords</span>
                <span className="ml-auto font-mono">{a.lat.toFixed(3)}, {a.lon.toFixed(3)}</span>
              </div>
            )}
            <div className="flex items-center gap-2 text-xs">
              <Clock className="w-3.5 h-3.5 text-primary/70" />
              <span className="text-muted-foreground">Published</span>
              <span className="ml-auto font-mono">
                {formatDistanceToNow(new Date(a.published_at), { addSuffix: true })}
              </span>
            </div>
            <div className="flex items-center gap-2 text-xs">
              <Shield className="w-3.5 h-3.5 text-primary/70" />
              <span className="text-muted-foreground">Credibility</span>
              <span className="ml-auto font-mono uppercase">{a.source_credibility}</span>
            </div>
            {a.magnitude != null && (
              <div className="flex items-center gap-2 text-xs">
                <span className="text-muted-foreground">Magnitude</span>
                <span className="ml-auto font-mono">M{a.magnitude.toFixed(1)}</span>
              </div>
            )}
          </div>

          {a.tags && a.tags.length > 0 && (
            <div className="space-y-1.5 border-t border-border pt-3">
              <div className="flex items-center gap-2 text-[10px] font-bold uppercase tracking-wider text-muted-foreground">
                <Tag className="w-3 h-3" /> Tags
              </div>
              <div className="flex flex-wrap gap-1">
                {a.tags.map(t => (
                  <Badge key={t} variant="outline" className="text-[10px] font-mono">#{t}</Badge>
                ))}
              </div>
            </div>
          )}

          <Button asChild variant="default" className="w-full">
            <a href={a.url} target="_blank" rel="noopener noreferrer">
              <ExternalLink className="w-3.5 h-3.5 mr-2" />
              Open Source Article
            </a>
          </Button>
        </div>
      </ScrollArea>
    </div>
  );
}
