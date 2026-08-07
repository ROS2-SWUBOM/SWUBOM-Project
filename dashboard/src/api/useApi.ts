import { useCallback, useEffect, useState } from "react";

interface ApiState<T> {
  data: T | null;
  error: Error | null;
  loading: boolean;
}

export interface ApiResult<T> extends ApiState<T> {
  refetch: () => void;
}

export function useApi<T>(fetcher: () => Promise<T>): ApiResult<T> {
  const [state, setState] = useState<ApiState<T>>({ data: null, error: null, loading: true });
  const [tick, setTick] = useState(0);

  useEffect(() => {
    let alive = true;
    setState({ data: null, error: null, loading: true });
    fetcher()
      .then((data) => alive && setState({ data, error: null, loading: false }))
      .catch((error) => alive && setState({ data: null, error, loading: false }));
    return () => {
      alive = false;
    };
  }, [fetcher, tick]);

  const refetch = useCallback(() => setTick((t) => t + 1), []);
  return { ...state, refetch };
}
