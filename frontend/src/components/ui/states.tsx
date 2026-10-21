import { CircleAlert, Layers3, LoaderCircle } from 'lucide-react';
import type { ReactNode } from 'react';

export function LoadingState({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="state-inline" role="status">
      <LoaderCircle className="animate-spin" size={18} />
      {label}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="state-inline error-state" role="alert">
      <CircleAlert size={18} />
      <span>{message}</span>
      {onRetry && (
        <button className="text-button" type="button" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <section className="empty-state">
      <div className="empty-icon">
        <Layers3 size={26} />
      </div>
      <span className="eyebrow">A little room to grow</span>
      <h2>{title}</h2>
      <p>{description}</p>
      {action}
    </section>
  );
}
