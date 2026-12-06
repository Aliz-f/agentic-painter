import MockApp from "./MockApp";
import RestApp from "./RestApp";

// Explicit opt-in preview. Real mode never falls back to fixtures on request failure.
export default function App() {
  return import.meta.env.VITE_STUDIO_MODE === "mock" ? <MockApp/> : <RestApp/>;
}
