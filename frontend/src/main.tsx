import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource/be-vietnam-pro/400.css";
import "@fontsource/be-vietnam-pro/500.css";
import "@fontsource/be-vietnam-pro/600.css";
import "@fontsource/be-vietnam-pro/700.css";
import "@fontsource-variable/source-serif-4/opsz.css";
import "./tokens.css";
import "./styles.css";
import { httpApi } from "./api";
import App, { type AppProps } from "./App";

async function start() {
  let props: AppProps = { api: httpApi };
  const state = new URLSearchParams(location.search).get("mau");
  if (import.meta.env.DEV && state) {
    const { sampleApi, sampleStart } = await import("./sample/sampleApi");
    props = { api: sampleApi(state), start: sampleStart(state), sample: true };
  }
  createRoot(document.getElementById("root")!).render(
    <StrictMode>
      <App {...props} />
    </StrictMode>,
  );
}

void start();
