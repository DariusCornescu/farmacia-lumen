import "@testing-library/jest-dom/vitest";

import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

// Remove rendered components between tests so one test never sees another's output.
afterEach(cleanup);
