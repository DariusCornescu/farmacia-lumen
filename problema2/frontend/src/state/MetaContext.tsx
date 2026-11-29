import { createContext, useContext } from "react";

import type { Meta } from "../api/types";

const MetaContext = createContext<Meta | null>(null);

export const MetaProvider = MetaContext.Provider;

/** Lists of counties, stores, categories and periods, loaded once at startup. */
export function useAppMeta(): Meta {
  const meta = useContext(MetaContext);
  if (!meta) throw new Error("useAppMeta must be used inside MetaProvider");
  return meta;
}
