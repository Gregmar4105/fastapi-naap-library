import React, { createContext, useContext, useEffect, useState, useCallback } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';

export type InertiaLinkProps = {
    href: string | { url: string };
    [key: string]: any;
};

// Global navigate pointer to hook into React Router
let globalNavigate: any = null;
export function setGlobalNavigate(nav: any) {
    globalNavigate = nav;
}

// Global user refresh pointer
let globalFetchMe: (() => Promise<void>) | null = null;
export function triggerFetchMe() {
    if (globalFetchMe) {
        globalFetchMe();
    }
}

// Global page progress/navigating triggers
const startListeners = new Set<() => void>();
const finishListeners = new Set<() => void>();

// 1. Page Context & Provider
export const PageContext = createContext<any>(null);

export function PageProvider({ children }: { children: React.ReactNode }) {
    const [user, setUser] = useState<any>(null);
    const [loading, setLoading] = useState(true);
    const [sidebarOpen, setSidebarOpen] = useState(true);
    const location = useLocation();

    const fetchMe = useCallback(async () => {
        try {
            const res = await fetch('/api/auth/me', {
                headers: { 'Accept': 'application/json' },
            });
            if (res.ok) {
                const data = await res.json();
                setUser(data.user);
            } else {
                setUser(null);
            }
        } catch (err) {
            console.error("Auth fetch failed", err);
            setUser(null);
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        globalFetchMe = fetchMe;
        fetchMe();
        return () => {
            globalFetchMe = null;
        };
    }, [fetchMe]);

    const pageState = {
        props: {
            auth: { user },
            errors: {},
            sidebarOpen,
        },
        url: location.pathname,
    };

    if (loading) {
        return (
            <div className="flex h-screen w-screen items-center justify-center bg-slate-50">
                <div className="h-10 w-10 animate-spin rounded-full border-4 border-[#024495] border-t-transparent"></div>
            </div>
        );
    }

    return (
        <PageContext.Provider value={pageState}>
            {children}
        </PageContext.Provider>
    );
}

// 2. usePage Hook
export function usePage<T = any>(): any {
    const context = useContext(PageContext);
    if (!context) {
        return {
            props: {
                auth: { user: null },
                errors: {},
                sidebarOpen: true
            },
            url: window.location.pathname
        };
    }
    return context;
}

// 3. Head Component
export function Head({ title }: { title?: string }) {
    useEffect(() => {
        if (title) {
            document.title = title;
        }
    }, [title]);
    return null;
}

// 4. Link Component
export const Link = React.forwardRef<any, any>(({ href, method = 'GET', as, onClick, children, className, prefetch, ...props }, ref) => {
    const navigate = useNavigate();
    
    const handleClick = async (e: React.MouseEvent<any>) => {
        if (onClick) {
            onClick(e);
        }
        if (e.defaultPrevented) return;
        
        e.preventDefault();
        
        const targetHref = typeof href === 'object' && href.url ? href.url : href;

        if (method && method.toUpperCase() === 'POST') {
            if (targetHref === '/logout' || targetHref === '/api/auth/logout') {
                try {
                    await fetch('/api/auth/logout', { method: 'POST' });
                } catch (err) {
                    console.error("Logout request failed", err);
                }
                triggerFetchMe();
                if (globalNavigate) globalNavigate('/login');
                else window.location.href = '/login';
            }
        } else {
            if (globalNavigate) {
                globalNavigate(targetHref);
            } else {
                navigate(targetHref);
            }
        }
    };
    
    if (as === 'button') {
        return (
            <button ref={ref} onClick={handleClick} className={className} {...props}>
                {children}
            </button>
        );
    }
    
    const targetHref = typeof href === 'object' && href.url ? href.url : href;
    return (
        <a ref={ref} href={targetHref} onClick={handleClick} className={className} {...props}>
            {children}
        </a>
    );
});
Link.displayName = 'Link';

// 5. Form Component
export function Form({
    action,
    method = 'POST',
    children,
    resetOnSuccess,
    onError,
    onSuccess,
    className,
    options,
    ...props
}: any) {
    const [processing, setProcessing] = useState(false);
    const [errors, setErrors] = useState<Record<string, string>>({});
    const [recentlySuccessful, setRecentlySuccessful] = useState(false);

    const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
        e.preventDefault();
        setProcessing(true);
        setErrors({});
        setRecentlySuccessful(false);

        const formData = new FormData(e.currentTarget);
        const data = Object.fromEntries(formData.entries());

        try {
            const fetchMethod = method.toUpperCase();
            const fetchOptions: RequestInit = {
                method: fetchMethod,
                headers: {
                    'Content-Type': 'application/json',
                    'Accept': 'application/json',
                },
            };

            if (fetchMethod !== 'GET' && fetchMethod !== 'HEAD') {
                fetchOptions.body = JSON.stringify(data);
            }

            const res = await fetch(action, fetchOptions);
            const responseData = await res.json();

            if (res.ok && !responseData.errors) {
                setRecentlySuccessful(true);
                setTimeout(() => setRecentlySuccessful(false), 3000);

                if (onSuccess) {
                    onSuccess(responseData);
                }

                // Trigger authentication state updates
                if (action.includes('/api/auth/login') || action.includes('/api/auth/register') || action.includes('/api/auth/login/face')) {
                    triggerFetchMe();
                    if (globalNavigate) globalNavigate('/dashboard');
                    else window.location.href = '/dashboard';
                } else if (action.includes('/api/auth/logout')) {
                    triggerFetchMe();
                    if (globalNavigate) globalNavigate('/login');
                    else window.location.href = '/login';
                } else if (action.includes('/settings/profile') && fetchMethod === 'DELETE') {
                    triggerFetchMe();
                    if (globalNavigate) globalNavigate('/login');
                    else window.location.href = '/login';
                }

                if (resetOnSuccess) {
                    e.currentTarget.reset();
                }
            } else {
                const apiErrors = responseData.errors || {};
                
                if (responseData.detail) {
                    const detail = responseData.detail;
                    if (detail.includes('credentials') || detail.includes('records')) {
                        apiErrors.email = detail;
                    } else if (detail.includes('email') || detail.includes('Email')) {
                        apiErrors.email = detail;
                    } else if (detail.includes('password') || detail.includes('Password')) {
                        apiErrors.password = detail;
                    } else {
                        apiErrors.email = detail;
                    }
                }
                
                setErrors(apiErrors);
                if (onError) onError(apiErrors);
            }
        } catch (err) {
            console.error(err);
            const networkError = { email: 'Network error. Please try again later.' };
            setErrors(networkError);
            if (onError) onError(networkError);
        } finally {
            setProcessing(false);
        }
    };

    const resetAndClearErrors = () => {
        setErrors({});
    };

    return (
        <form onSubmit={handleSubmit} className={className} {...props}>
            {typeof children === 'function'
                ? children({
                      processing,
                      errors,
                      recentlySuccessful,
                      resetAndClearErrors,
                      reset: () => {},
                      clearErrors: () => setErrors({}),
                      setData: () => {},
                      data: {},
                  })
                : children}
        </form>
    );
}

// 6. useHttp Hook
export function useHttp() {
    const submit = useCallback(async (routeConfig: any) => {
        const { url, method = 'GET' } = routeConfig;
        const res = await fetch(url, {
            method: method.toUpperCase(),
            headers: {
                'Content-Type': 'application/json',
                'Accept': 'application/json',
            },
        });
        if (!res.ok) {
            const errData = await res.json();
            throw new Error(errData.detail || 'HTTP Error');
        }
        return res.json();
    }, []);

    return { submit };
}

// Helper to fire start/finish navigation hooks
function triggerStart() {
    startListeners.forEach(cb => cb());
}

function triggerFinish() {
    finishListeners.forEach(cb => cb());
}

// 7. router Helper
export const router = {
    visit: (url: string, options?: any) => {
        triggerStart();
        if (globalNavigate) {
            globalNavigate(url);
            setTimeout(triggerFinish, 100);
        } else {
            window.location.href = url;
        }
    },
    get: (url: string, data?: any, options?: any) => {
        triggerStart();
        let finalUrl = url;
        if (data && Object.keys(data).length > 0) {
            const params = new URLSearchParams();
            Object.entries(data).forEach(([key, val]) => {
                if (val !== undefined && val !== null) {
                    params.append(key, String(val));
                }
            });
            const separator = url.includes('?') ? '&' : '?';
            finalUrl = `${url}${separator}${params.toString()}`;
        }
        
        if (globalNavigate) {
            globalNavigate(finalUrl);
            setTimeout(triggerFinish, 100);
            if (options?.onSuccess) {
                // Mock onSuccess callback
                setTimeout(() => options.onSuccess({}), 200);
            }
        } else {
            window.location.href = finalUrl;
        }
    },
    post: async (url: string, data?: any, options?: any) => {
        triggerStart();
        try {
            const res = await fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Accept': 'application/json'
                },
                body: JSON.stringify(data)
            });
            const resData = await res.json().catch(() => ({}));
            
            if (res.ok) {
                if (options?.onSuccess) {
                    options.onSuccess(resData);
                }
            } else {
                if (options?.onError) {
                    options.onError(resData.errors || { message: resData.detail || 'Error' });
                }
            }
        } catch (err) {
            console.error(err);
        } finally {
            triggerFinish();
        }
    },
    reload: async (options?: any) => {
        triggerStart();
        if (options?.onSuccess) {
            // Trigger data updates via onSuccess
            options.onSuccess({ props: {} });
        }
        triggerFinish();
    },
    flushAll: () => {
        fetch('/api/auth/logout', { method: 'POST' })
            .finally(() => {
                triggerFetchMe();
                if (globalNavigate) globalNavigate('/login');
                else window.location.href = '/login';
            });
    },
    on: (event: string, callback: () => void) => {
        if (event === 'start') {
            startListeners.add(callback);
            return () => startListeners.delete(callback);
        }
        if (event === 'finish') {
            finishListeners.add(callback);
            return () => finishListeners.delete(callback);
        }
        return () => {};
    }
};

export const setLayoutProps = (...args: any[]) => {};
