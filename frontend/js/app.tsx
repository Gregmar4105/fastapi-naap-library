import React, { useState, useEffect } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter, Routes, Route, Navigate, useNavigate, useParams } from 'react-router-dom';

import '../css/app.css';

import { TooltipProvider } from '@/components/ui/tooltip';
import { initializeTheme } from '@/hooks/use-appearance';
import { EmailComposeProvider } from '@/contexts/email-compose-context';
import { PanelProvider } from '@/contexts/panel-context';

import AuthLayout from '@/layouts/auth-layout';
import AppLayout from '@/layouts/app-layout';
import SettingsLayout from '@/layouts/settings/layout';

import { PageProvider, setGlobalNavigate } from '@/lib/inertia-mock';

// Import Pages
import Welcome from '@/pages/welcome';
import Login from '@/pages/auth/login';
import Register from '@/pages/auth/register';
import ForgotPassword from '@/pages/auth/forgot-password';
import ResetPassword from '@/pages/auth/reset-password';
import ConfirmPassword from '@/pages/auth/confirm-password';
import TwoFactorChallenge from '@/pages/auth/two-factor-challenge';
import VerifyEmail from '@/pages/auth/verify-email';

import Dashboard from '@/pages/dashboard';
import Depository from '@/pages/depository';
import LostLibraryId from '@/pages/lost-library-id';
import StudentList from '@/pages/student-list';
import StudentRegistration from '@/pages/student-registration';
import SurveyPage from '@/pages/survey';
import PublicSurvey from '@/pages/survey-public';
import EmailsPage from '@/pages/emails/index';
import Reports from '@/pages/reports/index';
import SystemLogs from '@/pages/system-logs/index';
import TapToLogin from '@/pages/tap-to-login';
import TapToLogout from '@/pages/tap-to-logout';

import GeneralSettings from '@/pages/settings/index';
import Profile from '@/pages/settings/profile';
import Security from '@/pages/settings/security';
import Appearance from '@/pages/settings/appearance';

// Initialise Theme
initializeTheme();

// Router Initializer to bind plain JS router calls to React Router navigate
function RouterInitializer() {
    const navigate = useNavigate();
    useEffect(() => {
        setGlobalNavigate(navigate);
        return () => setGlobalNavigate(null);
    }, [navigate]);
    return null;
}

// Reusable Page wrapper to resolve loaders and layouts
function PageRoute({ Component, name, dataLoader }: { Component: any, name: string, dataLoader?: () => Promise<any> }) {
    const [data, setData] = useState<any>(null);
    const [loading, setLoading] = useState(dataLoader ? true : false);

    useEffect(() => {
        if (dataLoader) {
            setLoading(true);
            dataLoader()
                .then(res => {
                    setData(res);
                    setLoading(false);
                })
                .catch(err => {
                    console.error(`Loader for ${name} failed`, err);
                    setLoading(false);
                });
        }
    }, [dataLoader, name]);

    if (loading) {
        return (
            <div className="flex h-screen w-screen items-center justify-center bg-slate-50">
                <div className="h-10 w-10 animate-spin rounded-full border-4 border-[#024495] border-t-transparent"></div>
            </div>
        );
    }

    const pageElement = <Component {...data} />;

    // Check if the component has its own layout property defined
    if (Component.layout) {
        return Component.layout(pageElement);
    }

    // Fallback layouts matching original Inertia switch
    if (name === 'welcome' || name === 'tap-to-login' || name === 'tap-to-logout' || name === 'survey-public') {
        return pageElement;
    }
    if (name.startsWith('auth/')) {
        return <AuthLayout>{pageElement}</AuthLayout>;
    }
    if (name.startsWith('settings/')) {
        return (
            <AppLayout>
                <SettingsLayout>{pageElement}</SettingsLayout>
            </AppLayout>
        );
    }
    return <AppLayout>{pageElement}</AppLayout>;
}

// Custom wrapper for dynamic route parameter loading of public surveys
function PublicSurveyWrapper() {
    const { id } = useParams();
    const [survey, setSurvey] = useState<any>(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        fetch(`/api/surveys/${id}`)
            .then(res => res.json())
            .then(data => {
                setSurvey(data);
                setLoading(false);
            })
            .catch(err => {
                console.error("Survey fetch failed", err);
                setLoading(false);
            });
    }, [id]);

    if (loading) {
        return (
            <div className="flex h-screen w-screen items-center justify-center bg-slate-50">
                <div className="h-10 w-10 animate-spin rounded-full border-4 border-[#024495] border-t-transparent"></div>
            </div>
        );
    }

    return <PublicSurvey survey={survey} />;
}

// Data loaders
const dashboardLoader = async () => {
    const res = await fetch('/api/dashboard-data');
    const json = await res.json();
    return {
        logs: json.logs || [],
        recentAttempts: json.recentAttempts || [],
        stats: json.stats || { currentlyIn: 0, todayLogs: 0, totalStudents: 0 },
        todayDate: json.todayDate || ''
    };
};

const depositoryLoader = async () => {
    const res = await fetch('/api/depository-data');
    const json = await res.json();
    return {
        lockers: json.lockers || [],
        activeRecords: json.activeRecords || [],
        todayHistory: json.todayHistory || [],
        todayDate: json.todayDate || ''
    };
};

const reportsLoader = async () => {
    const res = await fetch('/api/reports-data');
    const json = await res.json();
    return {
        summary: json.summary || {},
        logsTrend: json.logsTrend || [],
        courseDistribution: json.courseDistribution || [],
        recentActivity: json.recentActivity || [],
        filters: json.filters || { start_date: '', end_date: '' }
    };
};

const systemLogsLoader = async () => {
    const res = await fetch('/api/system-logs-data');
    const json = await res.json();
    return {
        auditTrails: json.auditTrails || [],
        filters: json.filters || { search: '', action: '', user: '' },
        summary: json.summary || {}
    };
};

const surveyLoader = async () => {
    const res = await fetch('/api/surveys');
    const json = await res.json();
    return {
        surveys: json || []
    };
};

const settingsLoader = async () => {
    const res = await fetch('/api/settings');
    return res.json();
};

const studentRegistrationLoader = async () => {
    const res = await fetch('/api/settings');
    const json = await res.json();
    return {
        faceThreshold: json.faceThreshold || 0.36
    };
};

// Main App Component
function App() {
    return (
        <BrowserRouter>
            <PageProvider>
                <TooltipProvider delayDuration={0}>
                    <PanelProvider>
                        <EmailComposeProvider>
                            <RouterInitializer />
                            <Routes>
                                {/* Public Pages */}
                                <Route path="/" element={<PageRoute Component={Welcome} name="welcome" />} />
                                <Route path="/tap-to-login" element={<PageRoute Component={TapToLogin} name="tap-to-login" />} />
                                <Route path="/tap-to-logout" element={<PageRoute Component={TapToLogout} name="tap-to-logout" />} />
                                <Route path="/survey-public/:id" element={<PublicSurveyWrapper />} />

                                {/* Auth Pages */}
                                <Route path="/login" element={<PageRoute Component={Login} name="auth/login" />} />
                                <Route path="/register" element={<PageRoute Component={Register} name="auth/register" />} />
                                <Route path="/forgot-password" element={<PageRoute Component={ForgotPassword} name="auth/forgot-password" />} />
                                <Route path="/reset-password" element={<PageRoute Component={ResetPassword} name="auth/reset-password" />} />
                                <Route path="/confirm-password" element={<PageRoute Component={ConfirmPassword} name="auth/confirm-password" />} />
                                <Route path="/two-factor-challenge" element={<PageRoute Component={TwoFactorChallenge} name="auth/two-factor-challenge" />} />
                                <Route path="/verify-email" element={<PageRoute Component={VerifyEmail} name="auth/verify-email" />} />

                                {/* Application Pages */}
                                <Route path="/dashboard" element={<PageRoute Component={Dashboard} name="dashboard" dataLoader={dashboardLoader} />} />
                                <Route path="/depository" element={<PageRoute Component={Depository} name="depository" dataLoader={depositoryLoader} />} />
                                <Route path="/lost-library-id" element={<PageRoute Component={LostLibraryId} name="lost-library-id" />} />
                                <Route path="/student-list" element={<PageRoute Component={StudentList} name="student-list" />} />
                                <Route path="/student-registration" element={<PageRoute Component={StudentRegistration} name="student-registration" dataLoader={studentRegistrationLoader} />} />
                                <Route path="/survey" element={<PageRoute Component={SurveyPage} name="survey" dataLoader={surveyLoader} />} />
                                <Route path="/emails" element={<PageRoute Component={EmailsPage} name="emails" />} />
                                <Route path="/reports" element={<PageRoute Component={Reports} name="reports" dataLoader={reportsLoader} />} />
                                <Route path="/system-logs" element={<PageRoute Component={SystemLogs} name="system-logs" dataLoader={systemLogsLoader} />} />

                                {/* Settings Pages */}
                                <Route path="/settings" element={<PageRoute Component={GeneralSettings} name="settings/general" dataLoader={settingsLoader} />} />
                                <Route path="/settings/profile" element={<PageRoute Component={Profile} name="settings/profile" />} />
                                <Route path="/settings/security" element={<PageRoute Component={Security} name="settings/security" />} />
                                <Route path="/settings/appearance" element={<PageRoute Component={Appearance} name="settings/appearance" />} />

                                {/* Fallback */}
                                <Route path="*" element={<Navigate to="/" replace />} />
                            </Routes>
                        </EmailComposeProvider>
                    </PanelProvider>
                </TooltipProvider>
            </PageProvider>
        </BrowserRouter>
    );
}

// Mount the App
const container = document.getElementById('app');
if (container) {
    const root = createRoot(container);
    root.render(<App />);
}
