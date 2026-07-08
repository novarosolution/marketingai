/** Lightweight inline validators — return message or undefined. */

export function required(value: string, label = "This field"): string | undefined {
  if (!value.trim()) return `${label} is required`;
  return undefined;
}

export function email(value: string): string | undefined {
  const v = value.trim();
  if (!v) return undefined;
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v)) {
    return "Enter a valid email like name@company.com";
  }
  return undefined;
}

export function phone(value: string): string | undefined {
  const v = value.trim();
  if (!v) return undefined;
  const digits = v.replace(/\D/g, "");
  if (digits.length < 10) return "Phone should be at least 10 digits";
  return undefined;
}

export function contactFormErrors(fields: {
  name: string;
  email: string;
  phone: string;
}): Partial<Record<"name" | "email" | "phone", string>> {
  const errors: Partial<Record<"name" | "email" | "phone", string>> = {};
  const nameErr = required(fields.name, "Name");
  if (nameErr) errors.name = nameErr;
  const emailErr = email(fields.email);
  if (emailErr) errors.email = emailErr;
  const phoneErr = phone(fields.phone);
  if (phoneErr) errors.phone = phoneErr;
  if (!fields.email.trim() && !fields.phone.trim() && !errors.name) {
    errors.email = "Add an email or phone so you can reach this contact";
  }
  return errors;
}

export function dealFormErrors(fields: { title: string; value: string }): Partial<Record<"title" | "value", string>> {
  const errors: Partial<Record<"title" | "value", string>> = {};
  const titleErr = required(fields.title, "Deal title");
  if (titleErr) errors.title = titleErr;
  if (fields.value.trim() && Number.isNaN(Number(fields.value))) {
    errors.value = "Enter a number for deal value";
  }
  return errors;
}

export function onboardingClientErrors(fields: {
  name: string;
  industry: string;
  email: string;
  phone: string;
}): Partial<Record<"name" | "industry" | "email" | "phone", string>> {
  const errors: Partial<Record<"name" | "industry" | "email" | "phone", string>> = {};
  const nameErr = required(fields.name, "Client name");
  if (nameErr) errors.name = nameErr;
  const industryErr = required(fields.industry, "Industry");
  if (industryErr) errors.industry = industryErr;
  const emailErr = email(fields.email);
  if (!fields.email.trim()) {
    errors.email = "Contact email helps with portal invites";
  } else if (emailErr) {
    errors.email = emailErr;
  }
  const phoneErr = phone(fields.phone);
  if (phoneErr) errors.phone = phoneErr;
  return errors;
}

export function portalUserErrors(fields: {
  portalName: string;
  portalEmail: string;
  portalPassword: string;
}): Partial<Record<"portalName" | "portalEmail" | "portalPassword", string>> {
  const errors: Partial<Record<"portalName" | "portalEmail" | "portalPassword", string>> = {};
  const nameErr = required(fields.portalName, "Name");
  if (nameErr) errors.portalName = nameErr;
  const emailErr = email(fields.portalEmail);
  if (!fields.portalEmail.trim()) {
    errors.portalEmail = "Portal email is required";
  } else if (emailErr) {
    errors.portalEmail = emailErr;
  }
  if (fields.portalPassword.length < 8) {
    errors.portalPassword = "Use at least 8 characters";
  }
  return errors;
}

export function urlOptional(value: string): string | undefined {
  const v = value.trim();
  if (!v) return undefined;
  if (!/^https?:\/\/.+/i.test(v) && !v.includes(".")) {
    return "Enter a full URL like https://example.com";
  }
  return undefined;
}
