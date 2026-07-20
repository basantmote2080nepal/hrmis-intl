import { useLegalEntitiesList, type LegalEntityRead } from '@app/contracts';
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';

type EntityContextValue = {
  entities: LegalEntityRead[];
  activeEntity: LegalEntityRead | null;
  entityId: string | null;
  setEntityId: (id: string) => void;
  isLoading: boolean;
};

const STORAGE_KEY = 'meridian.entityId';

const EntityContext = createContext<EntityContextValue | null>(null);

export function EntityProvider({ children }: { children: ReactNode }) {
  const { data, isLoading } = useLegalEntitiesList();
  const entities = useMemo<LegalEntityRead[]>(() => data?.items ?? [], [data]);
  const [entityId, setEntityIdState] = useState<string | null>(
    () => window.localStorage.getItem(STORAGE_KEY),
  );

  // Default to the first entity once loaded (or if the stored id disappeared).
  useEffect(() => {
    const first = entities[0];
    if (first === undefined) return;
    const known = entityId !== null && entities.some((e) => e.id === entityId);
    if (!known) setEntityIdState(first.id);
  }, [entities, entityId]);

  const setEntityId = useCallback((id: string) => {
    setEntityIdState(id);
    window.localStorage.setItem(STORAGE_KEY, id);
  }, []);

  const activeEntity = useMemo(
    () => entities.find((e) => e.id === entityId) ?? null,
    [entities, entityId],
  );

  const value = useMemo<EntityContextValue>(
    () => ({ entities, activeEntity, entityId, setEntityId, isLoading }),
    [entities, activeEntity, entityId, setEntityId, isLoading],
  );

  return <EntityContext.Provider value={value}>{children}</EntityContext.Provider>;
}

export function useEntity(): EntityContextValue {
  const ctx = useContext(EntityContext);
  if (ctx === null) throw new Error('useEntity must be used within EntityProvider');
  return ctx;
}
