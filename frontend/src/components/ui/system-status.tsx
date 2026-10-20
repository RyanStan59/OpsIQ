import { Activity, RefreshCw } from 'lucide-react';
import { useHealth } from '../../hooks/use-health';

export function SystemStatus() {
  const { data, isPending, isError, isFetching, refetch } = useHealth();
  const label = isPending ? 'Checking API…' : isError ? 'API unreachable' : 'API connected';
  return (
    <div className="system-status" role="status" aria-live="polite">
      <Activity size={14} />
      <span className={`status-dot ${isError ? 'offline' : isPending ? 'pending' : ''}`} />
      <span>{label}</span>
      <span className="dev-label">DEV{data && !isError ? ` · v${data.version}` : ''}</span>
      {isError && (
        <button
          aria-label="Retry API connection"
          onClick={() => void refetch()}
          disabled={isFetching}
        >
          <RefreshCw size={14} />
        </button>
      )}
    </div>
  );
}
