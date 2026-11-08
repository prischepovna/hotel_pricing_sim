import { Link, Navigate, Route, Routes } from 'react-router-dom';
import { AppLayout } from './components/AppLayout';
import { HomeRedirect, ProtectedRoute } from './components/ProtectedRoute';
import { LoginPage } from './pages/LoginPage';
import { ProfilePage } from './pages/ProfilePage';
import { DatasetsPage } from './pages/analyst/DatasetsPage';
import { JobsPage } from './pages/analyst/JobsPage';
import { ModelsPage } from './pages/analyst/ModelsPage';
import { HotelSetupPage } from './pages/student/HotelSetupPage';
import { ReportPage } from './pages/student/ReportPage';
import { StudentScenariosPage } from './pages/student/ScenariosPage';
import { SessionPage } from './pages/student/SessionPage';
import { AuditPage } from './pages/teacher/AuditPage';
import { GroupsPage } from './pages/teacher/GroupsPage';
import { LeaderboardPage } from './pages/teacher/LeaderboardPage';
import { ReferencePage } from './pages/teacher/ReferencePage';
import { ScenarioEditorPage } from './pages/teacher/ScenarioEditorPage';
import { TeacherScenariosPage } from './pages/teacher/ScenariosPage';
import { StudentSessionPage } from './pages/teacher/StudentSessionPage';
import { UsersPage } from './pages/teacher/UsersPage';

function NotFound() {
  return (
    <div className="state state-empty">
      <h1>Страница не найдена</h1>
      <Link to="/" className="btn btn-primary">
        На главную
      </Link>
    </div>
  );
}

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<ProtectedRoute />}>
        <Route element={<AppLayout />}>
          <Route path="/profile" element={<ProfilePage />} />
          <Route element={<ProtectedRoute roles={['student']} />}>
            <Route path="/student/scenarios" element={<StudentScenariosPage />} />
            <Route path="/student/sessions/:sessionId/setup" element={<HotelSetupPage />} />
            <Route path="/student/sessions/:sessionId" element={<SessionPage />} />
            <Route path="/student/sessions/:sessionId/report" element={<ReportPage />} />
            <Route path="/student" element={<Navigate to="/student/scenarios" replace />} />
          </Route>
          <Route element={<ProtectedRoute roles={['teacher']} />}>
            <Route path="/teacher/users" element={<UsersPage />} />
            <Route path="/teacher/groups" element={<GroupsPage />} />
            <Route path="/teacher/reference" element={<ReferencePage />} />
            <Route path="/teacher/scenarios" element={<TeacherScenariosPage />} />
            <Route path="/teacher/scenarios/new" element={<ScenarioEditorPage />} />
            <Route path="/teacher/scenarios/:scenarioId" element={<ScenarioEditorPage />} />
            <Route path="/teacher/scenarios/:scenarioId/leaderboard" element={<LeaderboardPage />} />
            <Route path="/teacher/sessions/:sessionId" element={<StudentSessionPage />} />
            <Route path="/teacher/audit" element={<AuditPage />} />
            <Route path="/teacher" element={<Navigate to="/teacher/users" replace />} />
          </Route>
          <Route element={<ProtectedRoute roles={['analyst']} />}>
            <Route path="/analyst/datasets" element={<DatasetsPage />} />
            <Route path="/analyst/models" element={<ModelsPage />} />
            <Route path="/analyst/jobs" element={<JobsPage />} />
            <Route path="/analyst" element={<Navigate to="/analyst/datasets" replace />} />
          </Route>
          <Route path="*" element={<NotFound />} />
        </Route>
      </Route>
      <Route path="/" element={<HomeRedirect />} />
    </Routes>
  );
}
