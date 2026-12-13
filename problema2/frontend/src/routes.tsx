import { Link, Navigate, Route, Routes, useLocation } from "react-router-dom";

import { Layout } from "./components/Layout";
import { StatusMessage } from "./components/StatusMessage";
import { DEFAULT_ANALYSES_SECTION, periodSearch } from "./lib/routes";
import { AnalysesPage } from "./pages/AnalysesPage/AnalysesPage";
import { ChartsPage } from "./pages/ChartsPage/ChartsPage";
import { CustomersPage } from "./pages/CustomersPage/CustomersPage";
import { MapPage } from "./pages/MapPage/MapPage";

function HomeRedirect() {
  const search = periodSearch(useLocation().search);
  return <Navigate to={{ pathname: "/harta", search }} replace />;
}

function AnalysesRedirect() {
  const { search } = useLocation();
  return <Navigate to={{ pathname: `/analize/${DEFAULT_ANALYSES_SECTION}`, search }} replace />;
}

function NotFound() {
  return (
    <StatusMessage title="Pagina nu există" action={<Link to="/harta">Mergi la hartă</Link>}>
      Adresa nu duce nicăieri. Alege o pagină din antet.
    </StatusMessage>
  );
}

/** Every page and level has its own address, so any view can be shared as a link. */
export function AppRoutes() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<HomeRedirect />} />
        <Route path="harta" element={<MapPage />} />
        <Route path="harta/judet/:county" element={<MapPage />} />
        <Route path="harta/farmacie/:store" element={<MapPage />} />
        <Route path="grafice" element={<ChartsPage />} />
        <Route path="grafice/judet/:county" element={<ChartsPage />} />
        <Route path="grafice/farmacie/:store" element={<ChartsPage />} />
        <Route path="clienti" element={<CustomersPage />} />
        <Route path="clienti/judet/:county" element={<CustomersPage />} />
        <Route path="analize" element={<AnalysesRedirect />} />
        <Route path="analize/:section" element={<AnalysesPage />} />
        <Route path="analize/:section/judet/:county" element={<AnalysesPage />} />
        <Route path="analize/:section/farmacie/:store" element={<AnalysesPage />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
