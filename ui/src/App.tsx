import { BrowserRouter, Routes, Route } from "react-router";
import { Toaster } from "@/components/ui/sonner";
import { ThemeProvider } from "@/components/theme-provider";

import Dashboard from "@/pages/Dashboard";
import ProjectEditor from "@/pages/ProjectEditor";
import MemoryBrowser from "@/pages/MemoryBrowser";
import EvalDashboard from "@/pages/EvalDashboard";
import Layout from "@/components/Layout";

function App() {
  return (
    <ThemeProvider defaultTheme="dark" storageKey="nexus-theme">
      <BrowserRouter>
        <Layout>
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/project/:projectId" element={<ProjectEditor />} />
            <Route path="/project/:projectId/memory" element={<MemoryBrowser />} />
            <Route path="/project/:projectId/eval" element={<EvalDashboard />} />
          </Routes>
        </Layout>
        <Toaster />
      </BrowserRouter>
    </ThemeProvider>
  );
}

export default App;
