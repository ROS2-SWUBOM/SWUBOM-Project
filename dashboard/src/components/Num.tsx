import { useCountUp } from "../hooks/useCountUp";

interface Props {
  value: number;
  decimals?: number;
  duration?: number;
  /* optional formatter applied to the animated value (e.g. toLocaleString) */
  format?: (v: number) => string;
  prefix?: string;
  suffix?: string;
}

/* Count-up number — every prominent figure on a page animates in from 0. */
export function Num({ value, decimals = 0, duration = 900, format, prefix = "", suffix = "" }: Props) {
  const v = useCountUp(value, duration, decimals);
  const text = format ? format(v) : v.toFixed(decimals);
  return <>{prefix}{text}{suffix}</>;
}
