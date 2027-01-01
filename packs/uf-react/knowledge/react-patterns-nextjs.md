---
type: Reference
title: "Next.js App Router"
topic: react-patterns-nextjs
version: 1
tags: [react, frontend, api]
---
## 11. Server vs Client Components

Default to server components. Use `'use client'` only for interactivity.

```tsx
// BAD: 'use client' on every component defeats the purpose of SSR
'use client';  // Unnecessary without interactivity

import { db } from '@/lib/db';

export default function UserList() {
  const [users, setUsers] = useState<User[]>([]);

  useEffect(() => {
    fetch('/api/users').then(r => r.json()).then(setUsers);
  }, []);

  return <ul>{users.map(u => <li key={u.id}>{u.name}</li>)}</ul>;
}

// GOOD: Server Component: direct data access without useState/useEffect
import { db } from '@/lib/db';

export default async function UserList() {
  // Direct database query without API routes or useEffect
  const users = await db.user.findMany({ orderBy: { name: 'asc' } });

  return (
    <ul>
      {users.map((user) => (
        <li key={user.id}>{user.name}</li>
      ))}
    </ul>
  );
}

// GOOD: 'use client' only for interactive components
'use client';

import { useState } from 'react';

interface SearchInputProps {
  /** Callback when the search query changes. */
  onSearch: (query: string) => void;
}

export function SearchInput({ onSearch }: SearchInputProps) {
  const [query, setQuery] = useState('');

  function handleChange(e: React.ChangeEvent<HTMLInputElement>) {
    setQuery(e.target.value);
    onSearch(e.target.value);
  }

  return <input value={query} onChange={handleChange} placeholder="Search..." />;
}
```

**When `'use client'`:**
- `useState`, `useReducer`, `useEffect` and other hooks
- Event handlers (`onClick`, `onChange`)
- Browser APIs (`localStorage`, `window`)
- Third-party libraries without server support

**When to use a Server Component (default):**
- Fetching data (fetch, database queries)
- Accessing server resources (file system, env)
- Rendering static content

## 12. App Router File Conventions

Each file in `app/` has a specific purpose. Distinguish.

```
app/
  layout.tsx     : Shared layout wraps children and persists across navigations
  page.tsx       : UI for this route segment
  loading.tsx    : Suspense fallback (shown during loading page)
  error.tsx      : Error boundary for the route segment (must be 'use client')
  not-found.tsx  : UI for 404 errors (triggered via notFound())
  template.tsx   : Similar to layout but remounts on navigation (rarely needed)
```

```tsx
// app/layout.tsx: Root layout, REQUIRED
import type { Metadata } from 'next';

export const metadata: Metadata = {
  title: 'My App',
  description: 'Application description',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ru">
      <body>
        <Header />
        <main>{children}</main>
        <Footer />
      </body>
    </html>
  );
}

// app/dashboard/page.tsx: Server Component by default
export default async function DashboardPage() {
  const stats = await fetchDashboardStats();
  return <DashboardView stats={stats} />;
}

// app/dashboard/loading.tsx: Shown while the page loads
export default function DashboardLoading() {
  return <DashboardSkeleton />;
}

// app/dashboard/error.tsx: MUST be 'use client'
'use client';

interface ErrorPageProps {
  error: Error & { digest?: string };
  reset: () => void;
}

export default function DashboardError({ error, reset }: ErrorPageProps) {
  return (
    <div>
      <h2>Something went wrong</h2>
      <p>{error.message}</p>
      <button onClick={reset}>Try again</button>
    </div>
  );
}
```

## 13. Server Actions for Mutations

Server Actions for data mutations only.

```tsx
// BAD: API route + fetch for simple record creation
// app/api/posts/route.ts
export async function POST(request: Request) {
  const data = await request.json();
  const post = await db.post.create({ data });
  return Response.json(post);
}

// app/posts/page.tsx
'use client';
function CreatePost() {
  async function handleSubmit(data: FormData) {
    await fetch('/api/posts', { method: 'POST', body: JSON.stringify(data) });
  }
}

// GOOD: Server Action: call the server function directly
// app/posts/actions.ts
'use server';

import { revalidatePath } from 'next/cache';
import { redirect } from 'next/navigation';
import { db } from '@/lib/db';

export async function createPost(formData: FormData) {
  const title = formData.get('title') as string;
  const content = formData.get('content') as string;

  if (!title || !content) {
    return { error: 'Title and content are required' };
  }

  await db.post.create({
    data: { title, content },
  });

  revalidatePath('/posts');
  redirect('/posts');
}

// app/posts/new/page.tsx: Server Component with a form
import { createPost } from '../actions';

export default function NewPostPage() {
  return (
    <form action={createPost}>
      <input name="title" required />
      <textarea name="content" required />
      <button type="submit">Create Post</button>
    </form>
  );
}

// GOOD: Server Action in a client component with useActionState
'use client';

import { useActionState } from 'react';
import { createPost } from '../actions';

function CreatePostForm() {
  const [state, formAction, isPending] = useActionState(createPost, null);

  return (
    <form action={formAction}>
      <input name="title" required disabled={isPending} />
      <textarea name="content" required disabled={isPending} />
      {state?.error && <p className="error">{state.error}</p>}
      <button type="submit" disabled={isPending}>
        {isPending ? 'Creating...' : 'Create Post'}
      </button>
    </form>
  );
}
```

## 14. Data Fetching in Server Components

Fetch data directly in Server Components. Avoid useEffect!

```tsx
// BAD: useEffect fails in a Server Component
export default async function PostsPage() {
  const [posts, setPosts] = useState([]);  // Error! Client hooks cannot run in Server Components
  useEffect(() => { fetch(...)}, []);       // Error!
}

// GOOD: Direct async/await in Server Component
import { db } from '@/lib/db';

export default async function PostsPage() {
  // Direct database query without an API route or useEffect
  const posts = await db.post.findMany({
    orderBy: { createdAt: 'desc' },
    take: 20,
  });

  return (
    <div>
      <h1>Posts</h1>
      {posts.map((post) => (
        <PostCard key={post.id} post={post} />
      ))}
    </div>
  );
}

// GOOD: Fetch with cache control
export default async function StatsPage() {
  // Static data cached indefinitely (default)
  const config = await fetch('https://api.example.com/config', {
    cache: 'force-cache',
  }).then((r) => r.json());

  // Dynamic data bypasses the cache
  const stats = await fetch('https://api.example.com/stats', {
    cache: 'no-store',
  }).then((r) => r.json());

  // Revalidate data every 60 seconds
  const posts = await fetch('https://api.example.com/posts', {
    next: { revalidate: 60 },
  }).then((r) => r.json());

  return <Dashboard config={config} stats={stats} posts={posts} />;
}
```

## 15. Metadata API for SEO

Declare metadata via `export const metadata` or `generateMetadata`.

```tsx
// BAD: <Head> from next/head belongs to the Pages Router instead of the App Router
import Head from 'next/head';

export default function Page() {
  return (
    <>
      <Head><title>My Page</title></Head>
      <div>Content</div>
    </>
  );
}

// GOOD: Static metadata
import type { Metadata } from 'next';

export const metadata: Metadata = {
  title: 'Dashboard | My App',
  description: 'Application dashboard with analytics and metrics',
  openGraph: {
    title: 'Dashboard',
    description: 'View your analytics',
    type: 'website',
  },
};

export default function DashboardPage() {
  return <Dashboard />;
}

// GOOD: Dynamic metadata (depends on params)
interface PageProps {
  params: Promise<{ slug: string }>;
}

export async function generateMetadata({ params }: PageProps): Promise<Metadata> {
  const { slug } = await params;
  const post = await db.post.findUnique({ where: { slug } });

  if (!post) {
    return { title: 'Post Not Found' };
  }

  return {
    title: `${post.title} | Blog`,
    description: post.excerpt,
    openGraph: {
      title: post.title,
      description: post.excerpt,
      images: post.coverImage ? [{ url: post.coverImage }] : [],
    },
  };
}

export default async function PostPage({ params }: PageProps) {
  const { slug } = await params;
  const post = await db.post.findUnique({ where: { slug } });
  if (!post) notFound();
  return <PostView post={post} />;
}
```

## 16. Route Handlers (API Routes)

Route handlers for external APIs and webhooks. For internal mutations use: Server Actions.

```tsx
// app/api/webhooks/stripe/route.ts: Webhook endpoint
import { NextRequest, NextResponse } from 'next/server';
import { headers } from 'next/headers';

export async function POST(request: NextRequest) {
  const body = await request.text();
  const headersList = await headers();
  const signature = headersList.get('stripe-signature');

  if (!signature) {
    return NextResponse.json({ error: 'Missing signature' }, { status: 400 });
  }

  try {
    const event = verifyStripeWebhook(body, signature);
    await handleStripeEvent(event);
    return NextResponse.json({ received: true });
  } catch (error) {
    return NextResponse.json({ error: 'Invalid signature' }, { status: 400 });
  }
}

// app/api/users/[id]/route.ts: REST endpoint for external clients
import { NextRequest, NextResponse } from 'next/server';

interface RouteParams {
  params: Promise<{ id: string }>;
}

export async function GET(_request: NextRequest, { params }: RouteParams) {
  const { id } = await params;
  const user = await db.user.findUnique({ where: { id } });

  if (!user) {
    return NextResponse.json({ error: 'User not found' }, { status: 404 });
  }

  return NextResponse.json(user);
}
```

## 17. Middleware Patterns

Middleware for auth, redirects and i18n. Runs before rendering.

```tsx
// middleware.ts: at the project root (next to app/)
import { NextResponse } from 'next/server';
import type { NextRequest } from 'next/server';

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // Skip static files and API
  if (pathname.startsWith('/_next') || pathname.startsWith('/api')) {
    return NextResponse.next();
  }

  // Auth check
  const token = request.cookies.get('auth-token')?.value;

  if (!token && pathname.startsWith('/dashboard')) {
    const loginUrl = new URL('/login', request.url);
    loginUrl.searchParams.set('redirect', pathname);
    return NextResponse.redirect(loginUrl);
  }

  // i18n: Redirect to default locale
  const locale = request.cookies.get('locale')?.value ?? 'ru';
  const response = NextResponse.next();
  response.headers.set('x-locale', locale);

  return response;
}

// matcher: specifies which paths to match middleware
export const config = {
  matcher: [
    // All paths except static files
    '/((?!_next/static|_next/image|favicon.ico).*)',
  ],
};
```

## 18. Caching and Revalidation

`revalidatePath` and `revalidateTag` to invalidate caches after mutations.

```tsx
// BAD: Missing revalidation leaves stale data
'use server';

export async function updatePost(id: string, data: PostData) {
  await db.post.update({ where: { id }, data });
  // Page displays stale data!
}

// GOOD: revalidatePath: invalidates the cache for a specific path
'use server';

import { revalidatePath } from 'next/cache';

export async function updatePost(id: string, data: PostData) {
  await db.post.update({ where: { id }, data });

  revalidatePath('/posts');           // Invalidate the list page
  revalidatePath(`/posts/${id}`);     // Invalidate the post page
}

// GOOD: revalidateTag: invalidates by tag (more flexible)
import { revalidateTag } from 'next/cache';

// Assign a tag when fetching data
async function getPosts() {
  const res = await fetch('https://api.example.com/posts', {
    next: { tags: ['posts'] },
  });
  return res.json();
}

async function getPost(id: string) {
  const res = await fetch(`https://api.example.com/posts/${id}`, {
    next: { tags: ['posts', `post-${id}`] },
  });
  return res.json();
}

// Invalidate by tag on mutation
export async function updatePost(id: string, data: PostData) {
  await db.post.update({ where: { id }, data });
  revalidateTag(`post-${id}`);  // Only this post
}

export async function deletePost(id: string) {
  await db.post.delete({ where: { id } });
  revalidateTag('posts');  // Entire post list
}
```

## 19. Dynamic Routes and generateStaticParams

Dynamic segments `[slug]` and prerendering via `generateStaticParams`.

```tsx
// app/posts/[slug]/page.tsx
import { notFound } from 'next/navigation';
import { db } from '@/lib/db';

interface PostPageProps {
  params: Promise<{ slug: string }>;
}

// Static generation for known slugs
export async function generateStaticParams() {
  const posts = await db.post.findMany({ select: { slug: true } });
  return posts.map((post) => ({ slug: post.slug }));
}

export default async function PostPage({ params }: PostPageProps) {
  const { slug } = await params;
  const post = await db.post.findUnique({ where: { slug } });

  if (!post) {
    notFound(); // Returns 404 via app/posts/[slug]/not-found.tsx
  }

  return (
    <article>
      <h1>{post.title}</h1>
      <div dangerouslySetInnerHTML={{ __html: post.contentHtml }} />
    </article>
  );
}

// app/posts/[slug]/not-found.tsx
export default function PostNotFound() {
  return (
    <div>
      <h2>Post not found</h2>
      <p>The post you are looking for does not exist.</p>
    </div>
  );
}
```

## 20. Parallel Routes and Intercepting Routes

Parallel routes for complex layouts. Intercepting routes for modals.

```
app/
  @analytics/      : Parallel slot (renders alongside page)
    page.tsx
    loading.tsx
  @sidebar/         : Second parallel slot
    page.tsx
  layout.tsx        : Receives slots as props
  page.tsx
```

```tsx
// app/layout.tsx: Parallel routes as props
interface DashboardLayoutProps {
  children: React.ReactNode;
  analytics: React.ReactNode;  // @analytics slot
  sidebar: React.ReactNode;    // @sidebar slot
}

export default function DashboardLayout({
  children,
  analytics,
  sidebar,
}: DashboardLayoutProps) {
  return (
    <div className="dashboard-layout">
      <aside>{sidebar}</aside>
      <main>{children}</main>
      <section>{analytics}</section>
    </div>
  );
}

// Intercepting routes for modals:
// app/posts/(..)posts/[id]/page.tsx: intercepts /posts/[id] from feed
// Show the post in a modal when navigating from the list,
// and a full page for direct access via URL
```
