import {
  ArrowRight,
  ArrowUpRight,
  Boxes,
  Check,
  CircleDashed,
  Layers3,
  Ticket,
  Workflow,
} from 'lucide-react';
import { Link } from 'react-router';
import { SystemStatus } from '../components/ui/system-status';

const modules = [
  {
    title: 'Service management',
    description: 'Give every request a clear path to resolution.',
    icon: Ticket,
    path: '/tickets',
    detail: 'Tickets & service levels',
  },
  {
    title: 'Asset visibility',
    description: 'Know what you have, where it is, and who owns it.',
    icon: Boxes,
    path: '/assets',
    detail: 'Inventory & ownership',
  },
  {
    title: 'Smarter workflows',
    description: 'Connect the steps. Keep work moving forward.',
    icon: Workflow,
    path: '/automations',
    detail: 'Rules & automation',
  },
];

export function Dashboard() {
  return (
    <>
      <div className="page-heading">
        <div>
          <h1>Dashboard</h1>
          <p>Your operations workspace, ready for what comes next.</p>
        </div>
        <span className="phase-badge">
          <span />
          Phase 01 · Foundation
        </span>
      </div>
      <section className="welcome-panel">
        <div className="welcome-copy">
          <span className="hero-eyebrow">
            <span />A CLEARER WAY TO WORK
          </span>
          <h2>
            Great operations.
            <br />
            <span>Start with connection.</span>
          </h2>
          <p>
            Welcome to OpsIQ. One workspace for your people, technology, and the decisions that move
            Northstar forward.
          </p>
          <Link className="hero-button" to="/tickets">
            Explore your workspace
            <ArrowRight size={17} />
          </Link>
          <span className="hero-footnote">
            The foundation is here. Your operations story comes next.
          </span>
        </div>
        <div className="connection-art" aria-hidden="true">
          <div className="art-orbit orbit-one" />
          <div className="art-orbit orbit-two" />
          <div className="art-line line-horizontal" />
          <div className="art-line line-vertical" />
          <div className="art-center">
            <Layers3 size={35} />
            <span>OpsIQ</span>
          </div>
          <div className="art-node node-people">
            <span className="node-icon">N</span>People
          </div>
          <div className="art-node node-assets">
            <Boxes size={19} />
            Technology
          </div>
          <div className="art-node node-workflows">
            <Workflow size={19} />
            Workflows
          </div>
          <span className="art-spark spark-one" />
          <span className="art-spark spark-two" />
        </div>
      </section>
      <div className="section-heading">
        <div>
          <span className="eyebrow">YOUR WORKSPACE</span>
          <h2>Connected by design</h2>
        </div>
        <span className="subtle">Purpose-built modules. One shared foundation.</span>
      </div>
      <div className="module-grid">
        {modules.map(({ title, description, icon: Icon, path, detail }) => (
          <Link className="module-card" to={path} key={path}>
            <div className="module-card-top">
              <span className="module-icon">
                <Icon size={22} />
              </span>
              <ArrowUpRight size={18} />
            </div>
            <h3>{title}</h3>
            <p>{description}</p>
            <div className="module-card-footer">
              <span>{detail}</span>
              <span className="planned-label">Planned</span>
            </div>
          </Link>
        ))}
      </div>
      <section className="next-section">
        <div className="next-intro">
          <span className="eyebrow">BUILDING WITH INTENTION</span>
          <h2>A foundation for what’s next.</h2>
          <p>
            We’re starting with a reliable platform, then adding the tools your teams need. No
            operational data has been connected yet.
          </p>
          <Link className="text-link" to="/analytics">
            Explore planned analytics
            <ArrowRight size={16} />
          </Link>
        </div>
        <ol className="phase-list">
          <li className="current">
            <span className="phase-icon">
              <Check size={17} />
            </span>
            <div>
              <strong>Platform foundation</strong>
              <span>Workspace, API, and database structure</span>
            </div>
            <span className="phase-state">Current</span>
          </li>
          <li>
            <span className="phase-icon">
              <CircleDashed size={17} />
            </span>
            <div>
              <strong>Service & asset management</strong>
              <span>Bring day-to-day operations together</span>
            </div>
            <span className="phase-state">Next</span>
          </li>
          <li>
            <span className="phase-icon">
              <CircleDashed size={17} />
            </span>
            <div>
              <strong>Insights & automation</strong>
              <span>Turn trusted data into action</span>
            </div>
            <span className="phase-state">Later</span>
          </li>
        </ol>
      </section>
      {import.meta.env.DEV && <SystemStatus />}
    </>
  );
}
