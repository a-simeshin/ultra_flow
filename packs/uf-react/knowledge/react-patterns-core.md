---
type: Reference
title: "React components and hooks"
topic: react-patterns-core
version: 1
tags: [react, code, frontend]
---
## 1. Functional Components Only

Use function components exclusively. Avoid class components.

```tsx
// BAD: Legacy class component
class UserCard extends React.Component<UserCardProps> {
  render() {
    return <div>{this.props.name}</div>;
  }
}

// GOOD: Explicitly typed function component
interface UserCardProps {
  /** User display name. */
  name: string;
  /** Email for the link mailto. */
  email: string;
  /** Callback when the card is clicked. */
  onClick?: (userId: string) => void;
}

function UserCard({ name, email, onClick }: UserCardProps) {
  return (
    <div className="user-card" onClick={() => onClick?.(email)}>
      <h3>{name}</h3>
      <p>{email}</p>
    </div>
  );
}
```

**Rules:**
- Always use a `function` declaration (avoid `const Component = () => {}` for top-level components)
- Props interface goes above the component in a separate declaration
- `export` on the component or at file end, consistently throughout the project

## 2. Custom Hooks Extraction

Move logic into custom hooks. Keep rendering in the component.

```tsx
// BAD: Logic scattered throughout the component
function UserProfile({ userId }: { userId: string }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let ignore = false;
    setLoading(true);
    fetch(`/api/users/${userId}`)
      .then((res) => res.json())
      .then((data) => {
        if (!ignore) {
          setUser(data);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (!ignore) {
          setError(err.message);
          setLoading(false);
        }
      });
    return () => { ignore = true; };
  }, [userId]);

  if (loading) return <Spinner />;
  if (error) return <ErrorMessage message={error} />;
  if (!user) return null;

  return <div>{user.name}</div>;
}

// GOOD: Separate hook and component
function useUser(userId: string) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let ignore = false;
    setLoading(true);
    fetch(`/api/users/${userId}`)
      .then((res) => res.json())
      .then((data) => {
        if (!ignore) {
          setUser(data);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (!ignore) {
          setError(err.message);
          setLoading(false);
        }
      });
    return () => { ignore = true; };
  }, [userId]);

  return { user, loading, error };
}

function UserProfile({ userId }: { userId: string }) {
  const { user, loading, error } = useUser(userId);

  if (loading) return <Spinner />;
  if (error) return <ErrorMessage message={error} />;
  if (!user) return null;

  return <div>{user.name}</div>;
}
```

**Rule:** Extract a hook when a component needs multiple `useState` calls and `useEffect`.

## 3. Props Typing with TypeScript Interfaces

Declare props with an `interface`. Avoid `any`, `object` and inline types.

```tsx
// BAD: Inline types, any and missing documentation
function OrderList({ orders, onSelect }: { orders: any[]; onSelect: any }) {
  return <ul>{orders.map((o) => <li key={o.id}>{o.name}</li>)}</ul>;
}

// BAD: React.FC: hides children and complicates generics
const OrderList: React.FC<{ orders: Order[] }> = ({ orders }) => {
  return <ul>{orders.map((o) => <li key={o.id}>{o.name}</li>)}</ul>;
};

// GOOD: Explicit interface with JSDoc comments
interface OrderListProps {
  /** Orders to display. */
  orders: Order[];
  /** Callback when an order is selected. */
  onSelect: (orderId: string) => void;
  /** CSS class for the container (optional). */
  className?: string;
}

function OrderList({ orders, onSelect, className }: OrderListProps) {
  return (
    <ul className={className}>
      {orders.map((order) => (
        <li key={order.id} onClick={() => onSelect(order.id)}>
          {order.name} - {order.total}
        </li>
      ))}
    </ul>
  );
}
```

**Rules:**
- Avoid `React.FC`, a legacy practice that complicates generics
- Children pass explicitly: `children: React.ReactNode`
- Event handlers declare the type as `onClick: (id: string) => void` instead of `Function`

## 4. useState vs useReducer

`useState` for simple values. Use `useReducer` for related state.

```tsx
// BAD: Many related useState calls can drift out of sync
function RegistrationForm() {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isSuccess, setIsSuccess] = useState(false);

  async function handleSubmit() {
    setIsSubmitting(true);
    setErrors({});
    setIsSuccess(false);
    // Easy to forget to reset one value...
  }
}

// GOOD: useReducer for related form state
interface FormState {
  name: string;
  email: string;
  password: string;
  errors: Record<string, string>;
  status: "idle" | "submitting" | "success" | "error";
}

type FormAction =
  | { type: "SET_FIELD"; field: keyof FormState; value: string }
  | { type: "SUBMIT" }
  | { type: "SUCCESS" }
  | { type: "ERROR"; errors: Record<string, string> }
  | { type: "RESET" };

const initialState: FormState = {
  name: "",
  email: "",
  password: "",
  errors: {},
  status: "idle",
};

function formReducer(state: FormState, action: FormAction): FormState {
  switch (action.type) {
    case "SET_FIELD":
      return { ...state, [action.field]: action.value, errors: {} };
    case "SUBMIT":
      return { ...state, status: "submitting", errors: {} };
    case "SUCCESS":
      return { ...initialState, status: "success" };
    case "ERROR":
      return { ...state, status: "error", errors: action.errors };
    case "RESET":
      return initialState;
  }
}

function RegistrationForm() {
  const [state, dispatch] = useReducer(formReducer, initialState);
  // All state transitions are atomic and predictable
}
```

**When to use each:**
- `useState`: boolean flags, strings and individual numbers
- `useReducer`: forms, wizards, shopping carts and other related state

## 5. useEffect Cleanup and Dependencies

Always clean up. Keep dependencies explicit and minimal.

```tsx
// BAD: Missing cleanup leaks memory, race condition
useEffect(() => {
  fetch(`/api/users/${userId}`)
    .then((res) => res.json())
    .then((data) => setUser(data));
}, [userId]);

// BAD: Object dependency causes an infinite loop
useEffect(() => {
  fetchData(filters);
}, [filters]); // filters = { page: 1, search: '' }: new object on every render!

// GOOD: Cleanup to cancel requests and prevent race condition
useEffect(() => {
  let ignore = false;
  const controller = new AbortController();

  async function fetchUser() {
    try {
      const response = await fetch(`/api/users/${userId}`, {
        signal: controller.signal,
      });
      const data = await response.json();
      if (!ignore) {
        setUser(data);
      }
    } catch (error) {
      if (!ignore && error instanceof Error && error.name !== "AbortError") {
        setError(error.message);
      }
    }
  }

  fetchUser();

  return () => {
    ignore = true;
    controller.abort();
  };
}, [userId]);

// GOOD: Primitive dependencies instead of objects
useEffect(() => {
  fetchData({ page, search });
}, [page, search]); // Primitives are stable dependencies
```

**Rules:**
- Every `useEffect` requires cleanup (or a comment explaining why it is unnecessary)
- Use only primitives, stable refs or memoized values as dependencies
- An empty array `[]` runs the effect once on mount

## 6. useMemo/useCallback: Only When Needed

Memoize selectively in the following cases.

```tsx
// BAD: Unnecessary memoization adds overhead
function UserList({ users }: { users: User[] }) {
  const sortedUsers = useMemo(() => users.sort(byName), [users]);
  const handleClick = useCallback(() => {
    console.log("clicked");
  }, []);

  return <div onClick={handleClick}>{sortedUsers.map(renderUser)}</div>;
}

// GOOD: useMemo only for expensive computations
function DataGrid({ rows, filters }: DataGridProps) {
  // Filtering and sorting thousands of rows justifies memoization
  const processedRows = useMemo(
    () => rows.filter(matchesFilters(filters)).sort(bySortKey),
    [rows, filters]
  );

  return <Table rows={processedRows} />;
}

// GOOD: useCallback when passing callbacks to a memoized child
function ParentComponent() {
  const [count, setCount] = useState(0);

  // Without useCallback, ExpensiveChild rerenders on each change to count
  const handleSubmit = useCallback((data: FormData) => {
    api.submit(data);
  }, []);

  return (
    <>
      <button onClick={() => setCount((c) => c + 1)}>{count}</button>
      <ExpensiveChild onSubmit={handleSubmit} />
    </>
  );
}

const ExpensiveChild = memo(function ExpensiveChild({
  onSubmit,
}: {
  onSubmit: (data: FormData) => void;
}) {
  // Expensive render justifies memo and useCallback on props
  return <HeavyForm onSubmit={onSubmit} />;
});
```

**When to memoize:**
- `useMemo`: filtering or sorting large arrays and expensive calculations
- `useCallback`: callback passed to a `memo()` component or used as a dependency of `useEffect`
- **Skip for:** simple calculations and handlers directly on JSX elements

## 7. Component Composition over Prop Drilling

Use composition instead of drilling props through three or more levels.

```tsx
// BAD: Prop drilling: theme passes through three components
function App() {
  const [theme, setTheme] = useState<Theme>("light");
  return <Layout theme={theme} setTheme={setTheme} />;
}
function Layout({ theme, setTheme }: LayoutProps) {
  return <Header theme={theme} setTheme={setTheme} />;
}
function Header({ theme, setTheme }: HeaderProps) {
  return <ThemeToggle theme={theme} setTheme={setTheme} />;
}

// GOOD: Context for global state (theme, authentication, locale)
interface ThemeContextValue {
  theme: Theme;
  setTheme: (theme: Theme) => void;
}

const ThemeContext = createContext<ThemeContextValue | null>(null);

function useTheme(): ThemeContextValue {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error("useTheme must be used within ThemeProvider");
  }
  return context;
}

function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setTheme] = useState<Theme>("light");
  const value = useMemo(() => ({ theme, setTheme }), [theme]);
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

// Component reads context directly without prop drilling
function ThemeToggle() {
  const { theme, setTheme } = useTheme();
  return (
    <button onClick={() => setTheme(theme === "light" ? "dark" : "light")}>
      {theme === "light" ? "Dark" : "Light"} mode
    </button>
  );
}

// GOOD: Composition pattern: pass children instead of prop drilling
function Layout({ children }: { children: React.ReactNode }) {
  return (
    <div className="layout">
      <Sidebar />
      <main>{children}</main>
    </div>
  );
}

function App() {
  return (
    <Layout>
      <Dashboard />
    </Layout>
  );
}
```

**Rules:**
- Prop drilling through two or more intermediate components calls for refactoring
- Context for themes, auth, locale, feature flags
- `children` pattern for layout components

## 8. Error Boundaries with Fallback UI

Wrap each major UI section in an Error Boundary.

```tsx
// BAD: One error crashes the entire application
function App() {
  return (
    <div>
      <Header />
      <Dashboard />  {/* An error here breaks the entire App */}
      <Footer />
    </div>
  );
}

// GOOD: Error boundary isolates errors, the only permitted class component
interface ErrorBoundaryProps {
  /** Fallback UI on failure. */
  fallback: React.ReactNode;
  /** Nested components. */
  children: React.ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
  error: Error | null;
}

class ErrorBoundary extends React.Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false, error: null };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, info: React.ErrorInfo) {
    console.error("ErrorBoundary caught:", error, info.componentStack);
  }

  render() {
    if (this.state.hasError) {
      return this.props.fallback;
    }
    return this.props.children;
  }
}

// Isolate each section
function App() {
  return (
    <div>
      <Header />
      <ErrorBoundary fallback={<p>Dashboard failed to load</p>}>
        <Dashboard />
      </ErrorBoundary>
      <ErrorBoundary fallback={<p>Sidebar failed to load</p>}>
        <Sidebar />
      </ErrorBoundary>
      <Footer />
    </div>
  );
}
```

**Rule:** Error boundaries are the only permitted class components (React lacks a hook equivalent for `getDerivedStateFromError`).

## 9. Suspense for Async Operations

`Suspense` + `React.lazy` for code splitting. Combine `Suspense` with framework data fetching.

```tsx
// BAD: Manual loading state per component
function App() {
  const [DashboardModule, setDashboard] = useState<React.ComponentType | null>(null);

  useEffect(() => {
    import("./Dashboard").then((mod) => setDashboard(() => mod.default));
  }, []);

  if (!DashboardModule) return <Spinner />;
  return <DashboardModule />;
}

// GOOD: React.lazy + Suspense for code splitting
const Dashboard = lazy(() => import("./Dashboard"));
const Settings = lazy(() => import("./Settings"));
const Analytics = lazy(() => import("./Analytics"));

function App() {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="/analytics" element={<Analytics />} />
      </Routes>
    </Suspense>
  );
}

// GOOD: Nested Suspense for granular loading
function DashboardPage() {
  return (
    <div className="dashboard">
      <h1>Dashboard</h1>
      <Suspense fallback={<ChartSkeleton />}>
        <RevenueChart />
      </Suspense>
      <Suspense fallback={<TableSkeleton />}>
        <OrdersTable />
      </Suspense>
    </div>
  );
}
```

**Rules:**
- `React.lazy()` for all route-level components
- `Suspense` with a meaningful fallback (a skeleton instead of just spinner)
- Nested `Suspense` for parallel section loading

## 10. Key Prop and List Rendering

Use stable unique keys. Avoid `index` for dynamic lists.

```tsx
// BAD: Index as key breaks sorting, deletion and insertion
function TodoList({ todos }: { todos: Todo[] }) {
  return (
    <ul>
      {todos.map((todo, index) => (
        <li key={index}>{todo.text}</li>  // Removing an item mixes up React state
      ))}
    </ul>
  );
}

// BAD: Unstable key remounts on every render
function TodoList({ todos }: { todos: Todo[] }) {
  return (
    <ul>
      {todos.map((todo) => (
        <li key={Math.random()}>{todo.text}</li>  // New key creates a new DOM node every time
      ))}
    </ul>
  );
}

// GOOD: Stable unique ID from the data
function TodoList({ todos }: { todos: Todo[] }) {
  if (todos.length === 0) {
    return <EmptyState message="No todos yet" />;
  }

  return (
    <ul>
      {todos.map((todo) => (
        <li key={todo.id}>
          <TodoItem todo={todo} />
        </li>
      ))}
    </ul>
  );
}

// OK: Index only for static lists (menus, navigation)
const NAV_ITEMS = ["Home", "About", "Contact"] as const;

function NavMenu() {
  return (
    <nav>
      {NAV_ITEMS.map((item, index) => (
        <a key={index} href={`/${item.toLowerCase()}`}>{item}</a>
      ))}
    </nav>
  );
}
```

**Rules:**
- `key` = unique ID from the data (`todo.id`, `user.uuid`)
- `index` as a key only for static lists without sorting or filtering
- Always handle empty lists by rendering EmptyState
