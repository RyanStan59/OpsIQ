import { ArrowLeft } from 'lucide-react';
import { Link } from 'react-router';
import { EmptyState } from '../components/ui/states';

export function PlaceholderPage({ title, description }: { title: string; description: string }) {
  return (
    <>
      <div className="page-heading">
        <div>
          <h1>{title}</h1>
          <p>{description}</p>
        </div>
        <span className="phase-badge">Planned module</span>
      </div>
      <EmptyState
        title={`${title} is coming later`}
        description="This module is part of the OpsIQ roadmap. The workspace is ready; business features and operational data will be added in a future development phase."
        action={
          <Link className="secondary-button" to="/dashboard">
            <ArrowLeft size={16} />
            Back to dashboard
          </Link>
        }
      />
    </>
  );
}

export function NotFoundPage() {
  return (
    <EmptyState
      title="Page not found"
      description="This address does not match an OpsIQ workspace page."
      action={
        <Link className="secondary-button" to="/dashboard">
          Back to dashboard
        </Link>
      }
    />
  );
}
