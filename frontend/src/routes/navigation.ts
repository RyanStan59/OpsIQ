import {
  BarChart3,
  Boxes,
  FileBarChart2,
  LayoutDashboard,
  Settings2,
  Ticket,
  Upload,
  Workflow,
} from 'lucide-react';

export const navigation = [
  {
    path: '/dashboard',
    title: 'Dashboard',
    icon: LayoutDashboard,
    description: 'Your operations workspace, ready for what comes next.',
    group: 'Workspace',
  },
  {
    path: '/tickets',
    title: 'Service tickets',
    icon: Ticket,
    description: 'A shared place to track requests and resolve service issues.',
    group: 'Workspace',
  },
  {
    path: '/assets',
    title: 'Assets & inventory',
    icon: Boxes,
    description: 'A clear view of technology assets across your organization.',
    group: 'Workspace',
  },
  {
    path: '/analytics',
    title: 'Analytics',
    icon: BarChart3,
    description: 'Turn operational data into useful business insights.',
    group: 'Intelligence',
  },
  {
    path: '/automations',
    title: 'Automations',
    icon: Workflow,
    description: 'Make routine workflows consistent and dependable.',
    group: 'Intelligence',
  },
  {
    path: '/reports',
    title: 'Reports',
    icon: FileBarChart2,
    description: 'Share the information your stakeholders need to make decisions.',
    group: 'Intelligence',
  },
  {
    path: '/imports',
    title: 'Data imports',
    icon: Upload,
    description: 'Bring validated, structured data into your workspace.',
    group: 'Manage',
  },
  {
    path: '/admin',
    title: 'Administration',
    icon: Settings2,
    description: 'Manage the people and structure behind your operations.',
    group: 'Manage',
  },
];
