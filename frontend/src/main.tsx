import { QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { createQueryClient, followOtherTabs } from "./api/queryClient.ts";
import { App } from "./app/App.tsx";
import { takeLinkToken } from "./features/session/linkToken.ts";
import "./styles/index.css";

const root = document.getElementById("root");
if (!root) throw new Error("index.html has no #root");

// Before the first render, so the token leaves the address bar at once.
const link = takeLinkToken();

const client = createQueryClient();
followOtherTabs(client);

createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <App link={link} />
    </QueryClientProvider>
  </StrictMode>,
);
