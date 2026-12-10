import type { DatasetList } from "@/features/data/model/types";
import { createContext, useContext } from "react";

export type DataLabState = {
  catalog: DatasetList | null;
  catalogError: string;
  reloadCatalog: () => void;
  /** The dataset the pages look at, from `?dataset=`; "" when none is chosen. */
  datasetId: string;
  selectDataset: (id: string) => void;
};

export const DataLabContext = createContext<DataLabState | null>(null);

export function useDataLab(): DataLabState {
  const state = useContext(DataLabContext);
  if (!state) throw new Error("useDataLab must be used inside the Data Lab.");
  return state;
}
