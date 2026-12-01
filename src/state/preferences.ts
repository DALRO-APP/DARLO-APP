import AsyncStorage from "@react-native-async-storage/async-storage";
import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import {
  recommendationRequestSchema,
  type RecommendationRequest,
} from "../domain/contracts";
import { isAvailablePurpose, STARTS } from "../domain/catalog";
const initial: RecommendationRequest = {
  schema_version: "1.0",
  start: STARTS[0]!.coordinate,
  target_distance_m: 5000,
  purpose: "PACE",
  time_of_day: "day",
  route_type: "loop",
  distance_tolerance_ratio: 0.1,
};
interface Preferences {
  request: RecommendationRequest;
  favorites: string[];
  update: (patch: Partial<RecommendationRequest>) => void;
  toggleFavorite: (id: string) => void;
}
export const usePreferences = create<Preferences>()(
  persist(
    (set) => ({
      request: initial,
      favorites: [],
      update: (patch) =>
        set((state) => ({
          request: recommendationRequestSchema.parse({
            ...state.request,
            ...patch,
            time_of_day:
              (patch.purpose ?? state.request.purpose) === "NIGHT"
                ? "night"
                : (patch.time_of_day ?? state.request.time_of_day),
            purpose: isAvailablePurpose(patch.purpose ?? state.request.purpose)
              ? (patch.purpose ?? state.request.purpose)
              : "PACE",
          }),
        })),
      toggleFavorite: (id) =>
        set((state) => ({
          favorites: state.favorites.includes(id)
            ? state.favorites.filter((item) => item !== id)
            : [...state.favorites, id],
        })),
    }),
    {
      name: "dalro-preferences-v1",
      storage: createJSONStorage(() => AsyncStorage),
      partialize: (s) => ({ request: s.request, favorites: s.favorites }),
      merge: (persisted, current) => {
        const saved = persisted as Partial<Preferences> | undefined;
        const request = recommendationRequestSchema.safeParse({
          ...(saved?.request ?? current.request),
          purpose:
            saved?.request?.purpose && isAvailablePurpose(saved.request.purpose)
              ? saved.request.purpose
              : "PACE",
          time_of_day:
            saved?.request?.purpose === "NIGHT"
              ? "night"
              : (saved?.request?.time_of_day ?? current.request.time_of_day),
        });
        return {
          ...current,
          request: request.success ? request.data : current.request,
          favorites: Array.isArray(saved?.favorites)
            ? saved.favorites.filter(
                (id): id is string => typeof id === "string",
              )
            : current.favorites,
        };
      },
    },
  ),
);
