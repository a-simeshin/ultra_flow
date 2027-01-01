---
type: Reference
title: "Vite and React Router"
topic: react-patterns-vite
version: 1
tags: [react, frontend, build]
---
## 21. React Router v7 Setup

`createBrowserRouter` + `RouterProvider`. Object-based route configuration.

```tsx
// BAD: Legacy JSX-based routing
function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/about" element={<About />} />
      </Routes>
    </BrowserRouter>
  );
}

// GOOD: createBrowserRouter with object configuration
import { createBrowserRouter, RouterProvider } from 'react-router';

const router = createBrowserRouter([
  {
    path: '/',
    element: <RootLayout />,
    errorElement: <RootError />,
    children: [
      {
        index: true,
        element: <HomePage />,
        loader: homeLoader,
      },
      {
        path: 'posts',
        element: <PostsLayout />,
        children: [
          {
            index: true,
            element: <PostsList />,
            loader: postsLoader,
          },
          {
            path: ':postId',
            element: <PostDetail />,
            loader: postDetailLoader,
            action: postAction,
          },
        ],
      },
    ],
  },
]);

function App() {
  return <RouterProvider router={router} />;
}
```

## 22. Route Loaders and Actions

Loaders for GET data and Actions for mutations. Replace useEffect for data fetching.

```tsx
// BAD: useEffect to load data in the component
function PostsList() {
  const [posts, setPosts] = useState<Post[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch('/api/posts').then(r => r.json()).then(setPosts).finally(() => setLoading(false));
  }, []);

  if (loading) return <Spinner />;
  return <ul>{posts.map(p => <li key={p.id}>{p.title}</li>)}</ul>;
}

// GOOD: Loader loads data before rendering the component
import { useLoaderData, type LoaderFunctionArgs } from 'react-router';

// Loader: runs before rendering so data is immediately available
export async function postsLoader({ request }: LoaderFunctionArgs) {
  const url = new URL(request.url);
  const page = url.searchParams.get('page') ?? '1';

  const response = await fetch(`/api/posts?page=${page}`, {
    signal: request.signal,  // Cancel on navigation
  });

  if (!response.ok) {
    throw new Response('Failed to load posts', { status: response.status });
  }

  return response.json();
}

// Action: handles POST/PUT/DELETE
export async function createPostAction({ request }: LoaderFunctionArgs) {
  const formData = await request.formData();
  const title = formData.get('title') as string;
  const content = formData.get('content') as string;

  const response = await fetch('/api/posts', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title, content }),
  });

  if (!response.ok) {
    return { error: 'Failed to create post' };
  }

  return { success: true };
}

// Component renders preloaded data
function PostsList() {
  const posts = useLoaderData() as Post[];

  return (
    <ul>
      {posts.map((post) => (
        <li key={post.id}>{post.title}</li>
      ))}
    </ul>
  );
}
```

## 23. Lazy Loading with React.lazy + Suspense

Lazy-load route components. Keep small UI elements eager.

```tsx
// BAD: All components in one large initial load
import { HomePage } from './pages/HomePage';
import { DashboardPage } from './pages/DashboardPage';
import { SettingsPage } from './pages/SettingsPage';
import { AnalyticsPage } from './pages/AnalyticsPage';

// GOOD: lazy() for route-level components
const HomePage = lazy(() => import('./pages/HomePage'));
const DashboardPage = lazy(() => import('./pages/DashboardPage'));
const SettingsPage = lazy(() => import('./pages/SettingsPage'));
const AnalyticsPage = lazy(() => import('./pages/AnalyticsPage'));

// GOOD: React Router v7 built-in lazy
const router = createBrowserRouter([
  {
    path: '/',
    element: <RootLayout />,
    children: [
      {
        path: 'dashboard',
        lazy: () => import('./pages/DashboardPage'),
        // Module exports: Component, loader, action, errorElement
      },
      {
        path: 'settings',
        lazy: () => import('./pages/SettingsPage'),
      },
      {
        path: 'analytics',
        lazy: {
          // Load loader and Component separately
          loader: async () => (await import('./pages/analytics.loader')).loader,
          Component: async () => (await import('./pages/AnalyticsPage')).default,
        },
      },
    ],
  },
]);

// GOOD: Suspense with a meaningful fallback
function App() {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <RouterProvider router={router} />
    </Suspense>
  );
}
```

**Rules:**
- `lazy()` only for pages and large modules. Keep buttons and icons eager
- React Router v7 `lazy` preferred over `React.lazy` for routes
- Fallback = skeleton of the page instead of a bare spinner

## 24. Environment Variables (VITE_ prefix)

Client variables require the `VITE_` prefix. Declare types via `env.d.ts`.

```tsx
// BAD: Missing VITE_ prefix excludes the variable from the client bundle
// .env
DATABASE_URL=postgres://...
API_KEY=secret-key

// console.log(import.meta.env.API_KEY) → undefined!

// GOOD: Prefix client variables with VITE_ and leave server variables unprefixed
// .env
VITE_API_URL=https://api.example.com
VITE_APP_TITLE=My App
DATABASE_URL=postgres://...     # Server only (build scripts)

// GOOD: Declare types via env.d.ts
// src/env.d.ts
/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_URL: string;
  readonly VITE_APP_TITLE: string;
  readonly VITE_FEATURE_FLAGS: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}

// Typed usage with autocomplete
const API_URL = import.meta.env.VITE_API_URL;
```

## 25. Proxy Configuration for API Calls

Dev proxy to avoid CORS issues. Use relative paths in code.

```tsx
// BAD: Hardcoded URLs differ across environments and cause CORS issues
async function fetchPosts() {
  const response = await fetch('http://localhost:8080/api/posts');
  return response.json();
}

// GOOD: Relative paths + Vite proxy
// vite.config.ts
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: 'http://localhost:8080',
        changeOrigin: true,
      },
      '/ws': {
        target: 'ws://localhost:8080',
        ws: true,
      },
    },
  },
});

// Always use relative paths in code
async function fetchPosts(): Promise<Post[]> {
  const response = await fetch('/api/posts');  // Proxy forwards to :8080
  if (!response.ok) {
    throw new Error(`Failed to fetch posts: ${response.status}`);
  }
  return response.json();
}
```

## 26. Code Splitting Strategies

Split code by route and heavy dependency.

```tsx
// BAD: Single entry point bundles everything together
import { Chart } from 'chart.js';    // 200KB!
import { Editor } from 'monaco-editor'; // 2MB!

// GOOD: Dynamically import heavy dependencies
const ChartComponent = lazy(() =>
  import('./components/Chart').then((mod) => ({ default: mod.Chart }))
);

// GOOD: Manual chunks in vite.config.ts
// vite.config.ts
export default defineConfig({
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          // Separate vendor chunk (cached independently)
          'vendor-react': ['react', 'react-dom'],
          'vendor-router': ['react-router'],
          'vendor-charts': ['chart.js', 'recharts'],
          'vendor-ui': ['@radix-ui/react-dialog', '@radix-ui/react-dropdown-menu'],
        },
      },
    },
  },
});

// GOOD: Split by feature module
export default defineConfig({
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes('node_modules')) {
            if (id.includes('react')) return 'vendor-react';
            if (id.includes('chart')) return 'vendor-charts';
            return 'vendor'; // All other npm packages
          }
        },
      },
    },
  },
});
```

## 27. Path Aliases Configuration

Use aliases instead of relative paths like `../../../`. Configure in vite.config.ts + tsconfig.json.

```tsx
// BAD: Fragile, unreadable relative imports
import { Button } from '../../../components/ui/Button';
import { useAuth } from '../../../../hooks/useAuth';
import { formatDate } from '../../../utils/format';

// GOOD: Aliases via @/
import { Button } from '@/components/ui/Button';
import { useAuth } from '@/hooks/useAuth';
import { formatDate } from '@/utils/format';
```

```ts
// vite.config.ts
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'path';

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
});

// tsconfig.json (for TypeScript autocomplete)
{
  "compilerOptions": {
    "baseUrl": ".",
    "paths": {
      "@/*": ["./src/*"]
    }
  }
}
```

## 28. CSS Modules and Tailwind Setup

CSS Modules for style isolation. Use Tailwind for utility classes. Keep approaches separate.

```tsx
// BAD: Global CSS classes cause name collisions
import './UserCard.css';  // .card { }: may conflict with another .card

function UserCard() {
  return <div className="card">...</div>;
}

// GOOD Option A uses CSS Modules for default isolation
// UserCard.module.css
// .card { padding: 1rem; border: 1px solid #e5e7eb; border-radius: 8px; }
// .title { font-weight: 600; }

import styles from './UserCard.module.css';

function UserCard({ name }: { name: string }) {
  return (
    <div className={styles.card}>
      <h3 className={styles.title}>{name}</h3>
    </div>
  );
}

// GOOD Option B uses Tailwind CSS utility classes
function UserCard({ name }: { name: string }) {
  return (
    <div className="p-4 border border-gray-200 rounded-lg hover:shadow-md transition-shadow">
      <h3 className="font-semibold text-lg">{name}</h3>
    </div>
  );
}

// GOOD: clsx/cn for conditional classes (with Tailwind)
import { clsx } from 'clsx';

interface ButtonProps {
  variant: 'primary' | 'secondary' | 'danger';
  size?: 'sm' | 'md' | 'lg';
  disabled?: boolean;
  children: React.ReactNode;
}

function Button({ variant, size = 'md', disabled, children }: ButtonProps) {
  return (
    <button
      className={clsx(
        'rounded font-medium transition-colors',
        {
          'bg-blue-600 text-white hover:bg-blue-700': variant === 'primary',
          'bg-gray-200 text-gray-800 hover:bg-gray-300': variant === 'secondary',
          'bg-red-600 text-white hover:bg-red-700': variant === 'danger',
        },
        {
          'px-2 py-1 text-sm': size === 'sm',
          'px-4 py-2 text-base': size === 'md',
          'px-6 py-3 text-lg': size === 'lg',
        },
        disabled && 'opacity-50 cursor-not-allowed'
      )}
      disabled={disabled}
    >
      {children}
    </button>
  );
}
```

## 29. Build Optimization

Bundle analysis, tree shaking and asset optimization.

```ts
// vite.config.ts: Production optimization
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  build: {
    // Minimum target to reduce polyfills
    target: 'es2020',
    // Size warning
    chunkSizeWarningLimit: 500,
    // Source maps for production debugging (optional)
    sourcemap: true,
    rollupOptions: {
      output: {
        manualChunks: {
          'vendor-react': ['react', 'react-dom'],
          'vendor-router': ['react-router'],
        },
      },
    },
  },
  // Optimize dependencies for dev server
  optimizeDeps: {
    include: ['react', 'react-dom', 'react-router'],
  },
});
```

```bash
# Always analyze the bundle before production release
npx vite-bundle-visualizer

# Check size
npx vite build --report
```

**Rules:**
- manualChunks for vendors cached separately from application code
- `optimizeDeps.include` for fast dev server startup
- Check bundle size before every PR adding a dependency

## 30. HMR and Fast Refresh

Vite HMR works automatically. Keep exports compatible.

```tsx
// BAD: Mixing components and other exports in one file breaks Fast Refresh
// utils-and-components.tsx
export const API_URL = '/api';  // Non-component

export function UserCard() {    // Component
  return <div>User</div>;
}
// Vite Fast Refresh fails with mixed exports

// GOOD: Separate components and utilities
// constants.ts
export const API_URL = '/api';

// UserCard.tsx: component only
export function UserCard() {
  return <div>User</div>;
}

// GOOD: One component per file
// components/
//   UserCard.tsx       : component
//   UserCard.module.css: styles (optional)
//   UserCard.test.tsx  : tests
//   index.ts           : re-export
```

**Rules:**
- One component per file (or one hook)
- Keep constants, types and utilities in separate files
- Avoid mixing `export default` with named component exports in one file
