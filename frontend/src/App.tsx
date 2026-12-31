import { createBrowserRouter, RouterProvider } from "react-router";
import { AuthProvider } from "@/components/AuthProvider";
import { AppLayout } from "@/components/layout/AppLayout";
import { GuestOnly, RequireAuth } from "@/components/layout/guards";
import { ForgotPasswordPage } from "@/pages/ForgotPasswordPage";
import { ExternalPage } from "@/pages/ExternalPage";
import { GeneratePage } from "@/pages/GeneratePage";
import { GenerationReviewPage } from "@/pages/GenerationReviewPage";
import { HealthPage } from "@/pages/HealthPage";
import { HomePage } from "@/pages/HomePage";
import { GamePage } from "@/pages/GamePage";
import { HostPage } from "@/pages/HostPage";
import { JoinPage } from "@/pages/JoinPage";
import { LearnPage } from "@/pages/LearnPage";
import { TestAnalysisPage } from "@/pages/TestAnalysisPage";
import { TestPage } from "@/pages/TestPage";
import { ModeSetupPage } from "@/pages/ModeSetupPage";
import { PlayPage } from "@/pages/PlayPage";
import { PlayPickPage } from "@/pages/PlayPickPage";
import { ExperimentNewPage } from "@/pages/ExperimentNewPage";
import { ExperimentPage } from "@/pages/ExperimentPage";
import { RatingPage } from "@/pages/RatingPage";
import { ResearchPage } from "@/pages/ResearchPage";
import { LoginPage } from "@/pages/LoginPage";
import { NotFoundPage } from "@/pages/NotFoundPage";
import { ProfilePage } from "@/pages/ProfilePage";
import { QuizEditorPage } from "@/pages/QuizEditorPage";
import { QuizPreviewPage } from "@/pages/QuizPreviewPage";
import { QuizzesPage } from "@/pages/QuizzesPage";
import { RegisterPage } from "@/pages/RegisterPage";
import { SecurityPage } from "@/pages/SecurityPage";
import { ResetPasswordPage } from "@/pages/ResetPasswordPage";
import { ScreenPage } from "@/pages/ScreenPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { VerifyEmailPage } from "@/pages/VerifyEmailPage";

// wszystkie adresy aplikacji
const router = createBrowserRouter([
  // widok ekranu na telewizor: bez paska aplikacji
  { path: "/screen/:code", element: <ScreenPage /> },
  {
    element: <AppLayout />,
    children: [
      { path: "/", element: <HomePage /> },
      {
        path: "/login",
        element: (
          <GuestOnly>
            <LoginPage />
          </GuestOnly>
        ),
      },
      {
        path: "/register",
        element: (
          <GuestOnly>
            <RegisterPage />
          </GuestOnly>
        ),
      },
      { path: "/verify-email", element: <VerifyEmailPage /> },
      { path: "/forgot-password", element: <ForgotPasswordPage /> },
      { path: "/reset-password", element: <ResetPasswordPage /> },
      {
        path: "/profile",
        element: (
          <RequireAuth>
            <ProfilePage />
          </RequireAuth>
        ),
      },
      {
        path: "/settings",
        element: (
          <RequireAuth>
            <SettingsPage />
          </RequireAuth>
        ),
      },
      {
        path: "/settings/security",
        element: (
          <RequireAuth>
            <SecurityPage />
          </RequireAuth>
        ),
      },
      {
        path: "/quizzes",
        element: (
          <RequireAuth>
            <QuizzesPage />
          </RequireAuth>
        ),
      },
      {
        path: "/quizzes/:id/edit",
        element: (
          <RequireAuth>
            <QuizEditorPage />
          </RequireAuth>
        ),
      },
      {
        path: "/quizzes/:id/generate",
        element: (
          <RequireAuth>
            <GeneratePage />
          </RequireAuth>
        ),
      },
      {
        path: "/quizzes/:id/external",
        element: (
          <RequireAuth>
            <ExternalPage />
          </RequireAuth>
        ),
      },
      {
        path: "/generation/:jobId",
        element: (
          <RequireAuth>
            <GenerationReviewPage />
          </RequireAuth>
        ),
      },
      { path: "/quizzes/:id/preview", element: <QuizPreviewPage /> },
      { path: "/share/:token", element: <QuizPreviewPage /> },
      {
        path: "/play",
        element: (
          <RequireAuth>
            <PlayPage />
          </RequireAuth>
        ),
      },
      {
        path: "/play/:modeId",
        element: (
          <RequireAuth>
            <PlayPickPage />
          </RequireAuth>
        ),
      },
      {
        path: "/play/:modeId/:quizId",
        element: (
          <RequireAuth>
            <ModeSetupPage />
          </RequireAuth>
        ),
      },
      // gra: dolaczanie i pilot dla gosci, ekran hosta dla zalogowanego autora gry
      { path: "/join", element: <JoinPage /> },
      { path: "/join/:code", element: <JoinPage /> },
      { path: "/game/:code", element: <GamePage /> },
      {
        path: "/host/:code",
        element: (
          <RequireAuth>
            <HostPage />
          </RequireAuth>
        ),
      },
      // test z linku dziala tez dla gosci
      { path: "/test/:token", element: <TestPage /> },
      {
        path: "/tests/:testId",
        element: (
          <RequireAuth>
            <TestAnalysisPage />
          </RequireAuth>
        ),
      },
      {
        path: "/learn/:quizId",
        element: (
          <RequireAuth>
            <LearnPage />
          </RequireAuth>
        ),
      },
      {
        path: "/research",
        element: (
          <RequireAuth>
            <ResearchPage />
          </RequireAuth>
        ),
      },
      {
        path: "/research/new",
        element: (
          <RequireAuth>
            <ExperimentNewPage />
          </RequireAuth>
        ),
      },
      {
        path: "/research/:id",
        element: (
          <RequireAuth>
            <ExperimentPage />
          </RequireAuth>
        ),
      },
      {
        path: "/research/:id/rate",
        element: (
          <RequireAuth>
            <RatingPage />
          </RequireAuth>
        ),
      },
      { path: "/status", element: <HealthPage /> },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
]);

export function App() {
  return (
    <AuthProvider>
      <RouterProvider router={router} />
    </AuthProvider>
  );
}
