"use client";

import { useCallback, useMemo, useState } from "react";

type ValidatorMap<T extends Record<string, string>> = {
  [K in keyof T]?: (value: string, all: T) => string | undefined;
};

/** Inline validation — errors appear only after a field is blurred or form submit. */
export function useBlurValidation<T extends Record<string, string>>(
  values: T,
  validators: ValidatorMap<T>
) {
  const [touched, setTouched] = useState<Partial<Record<keyof T, boolean>>>({});
  const [submitted, setSubmitted] = useState(false);

  const allErrors = useMemo(() => {
    const errors: Partial<Record<keyof T, string>> = {};
    for (const key of Object.keys(validators) as (keyof T)[]) {
      const validate = validators[key];
      if (!validate) continue;
      const err = validate(values[key] ?? "", values);
      if (err) errors[key] = err;
    }
    return errors;
  }, [values, validators]);

  const touch = useCallback((field: keyof T) => {
    setTouched((prev) => ({ ...prev, [field]: true }));
  }, []);

  const touchAll = useCallback(() => {
    const all = Object.keys(validators).reduce(
      (acc, k) => ({ ...acc, [k]: true }),
      {} as Record<keyof T, boolean>
    );
    setTouched(all);
    setSubmitted(true);
  }, [validators]);

  const resetTouched = useCallback(() => {
    setTouched({});
    setSubmitted(false);
  }, []);

  const fieldError = useCallback(
    (field: keyof T) => (touched[field] || submitted ? allErrors[field] : undefined),
    [allErrors, submitted, touched]
  );

  const isValid = Object.keys(allErrors).length === 0;

  return { fieldError, touch, touchAll, resetTouched, isValid, allErrors };
}
