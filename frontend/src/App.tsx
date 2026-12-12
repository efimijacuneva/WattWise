import { Route, Routes } from "react-router-dom";

import AppLayout from "./layouts/AppLayout";
import AssistantPage from "./pages/AssistantPage";
import DashboardPage from "./pages/DashboardPage";
import ForecastPage from "./pages/ForecastPage";
import NotFoundPage from "./pages/NotFoundPage";
import PriceAnalysisPage from "./pages/PriceAnalysisPage";
import SourcesPage from "./pages/SourcesPage";

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<DashboardPage />} />
        <Route path="prices" element={<PriceAnalysisPage />} />
        <Route path="forecast" element={<ForecastPage />} />
        <Route path="assistant" element={<AssistantPage />} />
        <Route path="sources" element={<SourcesPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
