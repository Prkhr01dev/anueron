import { QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { createQueryClient } from "./api/queryClient.ts";
import { App } from "./app/App.tsx";
import { takeInvitation } from "./features/session/invitation.ts";
import "./styles/index.css";

const root = document.getElementById("root");
if (!root) throw new Error("index.html has no #root");

// Before the first render, so the token leaves the address bar at once.
const invitation = takeInvitation();

createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={createQueryClient()}>
      <App invitation={invitation} />
    </QueryClientProvider>
  </StrictMode>,
);
